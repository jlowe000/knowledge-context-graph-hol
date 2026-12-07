"""Portable native-SQL derivatives: metadata boundaries, not runtime acceptance."""
from pathlib import Path
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
from scripts import curate_apex_sql as curate
from scripts import build_apex_worksheet as worksheet

RAW = b"""prompt --application/set_environment
set define off verify off feedback off
whenever sqlerror exit sql.sqlcode rollback
begin
wwv_flow_imp.import_begin (
 p_version_yyyy_mm_dd=>'2026.03.30'
,p_release=>'26.1.6'
,p_default_workspace_id=>123456789
,p_default_application_id=>156
,p_default_id_offset=>0
,p_default_owner=>'KCV_TEST_OWNER'
);
end;
/
--   Application:     156
--   Exported By:     TEST_EXPORTER
begin
wwv_imp_workspace.create_flow(
 p_id=>wwv_flow.g_flow_id
,p_owner=>nvl(wwv_flow_application_install.get_schema,'KCV_TEST_OWNER')
,p_name=>nvl(wwv_flow_application_install.get_application_name,'Synthetic')
,p_alias=>nvl(wwv_flow_application_install.get_application_alias,'KCV-TEST-ALIAS')
,p_flow_version=>'2.3.0'
);
end;
/
begin
wwv_flow_imp_page.create_page(
 p_id=>1
,p_alias=>'PAGE-ALIAS'
);
wwv_flow_imp.g_varchar2_table(156) := 'ABCDEF';
wwv_flow_imp.import_end;
end;
/
"""


class PortableSqlTests(unittest.TestCase):
    def test_exact_metadata_edits_preserve_all_other_native_bytes(self):
        raw = RAW
        actual, receipt = curate.curate(raw)
        expected = raw.replace(b',p_default_workspace_id=>123456789', b',p_default_workspace_id=>APEX_APPLICATION_INSTALL.GET_WORKSPACE_ID')
        expected = expected.replace(b",p_default_owner=>'KCV_TEST_OWNER'", b',p_default_owner=>APEX_APPLICATION_INSTALL.GET_SCHEMA')
        expected = expected.replace(b",p_owner=>nvl(wwv_flow_application_install.get_schema,'KCV_TEST_OWNER')", b',p_owner=>APEX_APPLICATION_INSTALL.GET_SCHEMA')
        expected = expected.replace(b",p_alias=>nvl(wwv_flow_application_install.get_application_alias,'KCV-TEST-ALIAS')", b',p_alias=>APEX_APPLICATION_INSTALL.GET_APPLICATION_ALIAS')
        newline = b'\n'
        expected = expected.replace(b'--   Exported By:     TEST_EXPORTER' + newline, b'')
        self.assertEqual(actual, curate.PREFLIGHT + expected)
        self.assertEqual(receipt['raw_sql_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(receipt['derived_sql_sha256'], hashlib.sha256(actual).hexdigest())
        for private in (b'KCV_TEST_OWNER', b'KCV-TEST-ALIAS', b'TEST_EXPORTER', b'123456789'):
            self.assertNotIn(private, actual)
            self.assertNotIn(private.decode(), json.dumps(receipt))
        self.assertIn(b'g_varchar2_table(156)', actual)
        self.assertIn(b"p_alias=>'PAGE-ALIAS'", actual)
        self.assertEqual(curate.curate(raw), (actual, receipt))

    def test_unknown_duplicate_moved_or_conflicting_metadata_is_refused(self):
        cases = [RAW.replace(b"'KCV_TEST_OWNER')", b"'KCV_OTHER')"),
                 RAW.replace(b',p_default_workspace_id=>123456789', b',p_default_workspace_id=>null'),
                 RAW.replace(b'wwv_imp_workspace.create_flow(', b'unknown.create_flow('),
                 RAW + b"-- extra KCV_TEST_OWNER\n", RAW + b"-- extra KCV-TEST-ALIAS\n",
                 RAW + b'--   Exported By:     SECOND\n', RAW.replace(b'--   Exported By:     TEST_EXPORTER\n', b''),
                 RAW + b",p_default_owner=>'KCV_TEST_OWNER'\n", RAW + b'\0',
                 RAW.replace(b'\n', b'\r\n', 1), RAW.replace(b'\n', b'\r\n')]
        for raw in cases:
            with self.subTest(raw_hash=hashlib.sha256(raw).hexdigest()):
                with self.assertRaises(ValueError): curate.curate(raw)
        with self.assertRaises(ValueError): curate.curate(curate.curate(RAW)[0])

    def test_receipt_and_guard_tampering_is_refused_even_with_updated_hash(self):
        raw, report = curate.curate(RAW)
        for changed in (raw.replace(b'\n', b'\r\n'), raw[len(curate.PREFLIGHT):], raw.replace(b'GET_WORKSPACE_ID', b'GET_APPLICATION_ID', 1),
                        raw.replace(b',p_default_owner=>APEX_APPLICATION_INSTALL.GET_SCHEMA', b",p_default_owner=>'KCV_OTHER'")):
            evidence = {**report, 'derived_sql_sha256': hashlib.sha256(changed).hexdigest()}
            with self.assertRaises(ValueError): curate.verify(changed, evidence)
        for evidence in (None, {}, {**report, 'raw_sql_sha256': 'unknown'}, {**report, 'transform': 'future'},
                         {**report, 'field_categories': []}, {**report, 'derived_sql_sha256': '0' * 64}):
            with self.assertRaises(ValueError): curate.verify(raw, evidence)

    def test_explicit_context_guard_precedes_any_native_import(self):
        raw, _ = curate.curate(RAW)
        guard = raw[:raw.index(b'wwv_flow_imp.import_begin')]
        for getter in (b'GET_APPLICATION_ID', b'GET_WORKSPACE_ID', b'GET_SCHEMA', b'GET_APPLICATION_ALIAS'):
            self.assertIn(getter + b' IS NULL', guard)
        self.assertIn(b'whenever sqlerror exit sql.sqlcode rollback', guard)
        self.assertIn(b'RAISE_APPLICATION_ERROR(-20167', guard)
        self.assertIn(b"'^KCV_[A-Z0-9_]{1,26}$'", guard)

    def fixture(self, root):
        (root/'apex/application').mkdir(parents=True)
        (root/'apex/application/application.apx').write_text('app fixture ()\n')
        (root/'VERSION').write_text('2.3.0\n')
        derived, report = curate.curate(RAW)
        sql = root/'apex/kcv-explorer.sql'; sql.write_bytes(derived)
        record = {'product_version': '2.3.0', 'engine_import_export_verified': True,
                  'application_source_sha256': worksheet.application_source_hash(root),
                  'export_sql_sha256': hashlib.sha256(sql.read_text().encode()).hexdigest(),
                  'engine': {'supporting_objects_exported': False}, 'artifact_derivation': report}
        receipt = root/'apex/export-validation.json'; receipt.write_text(json.dumps(record))
        return sql, receipt, record

    def test_v23_verifier_requires_exact_derivation_and_historical_route_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); sql, receipt, record = self.fixture(root)
            self.assertEqual(worksheet.verify_upgrade_export(root), record)
            del record['artifact_derivation']; receipt.write_text(json.dumps(record))
            with self.assertRaises(ValueError): worksheet.verify_upgrade_export(root)
            (root/'VERSION').write_text('2.2.0\n'); record['product_version'] = '2.2.0'
            receipt.write_text(json.dumps(record))
            self.assertEqual(worksheet.verify_upgrade_export(root), record)

    def test_generated_wrappers_set_context_before_derivative_guard(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); self.fixture(root)
            for mode in ('new', 'upgrade'):
                with patch.object(worksheet, 'schema_verification', return_value=''):
                    output = worksheet.build(source_root=root, mode=mode, runtime_targets=True,
                                             output=root/(mode+'.sql')).read_text()
                guard = output.index('RAISE_APPLICATION_ERROR(-20167')
                for setter in ('SET_WORKSPACE', 'SET_SCHEMA', 'SET_APPLICATION_ALIAS',
                               'GENERATE_APPLICATION_ID' if mode == 'new' else 'SET_APPLICATION_ID'):
                    self.assertLess(output.index('APEX_APPLICATION_INSTALL.' + setter), guard)
                self.assertLess(guard, output.index('wwv_flow_imp.import_begin'))
                self.assertNotIn('KCV_TEST_OWNER', output)

    def test_cli_refuses_existing_outputs_without_changing_input(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); raw = root/'raw.sql'; raw.write_bytes(RAW)
            output = root/'derived.sql'; output.write_bytes(b'keep')
            report = root/'receipt.json'
            with patch('sys.argv', ['curate', '--raw', str(raw), '--output', str(output), '--receipt', str(report)]):
                with self.assertRaises(ValueError): curate.main()
            self.assertEqual(raw.read_bytes(), RAW); self.assertEqual(output.read_bytes(), b'keep')
            self.assertFalse(report.exists())


if __name__ == '__main__': unittest.main()
