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

    def padded_native_export(self, size):
        padding = size - len(RAW) - len(b'-- \n')
        self.assertGreaterEqual(padding, 0)
        return RAW + b'-- ' + b'x' * padding + b'\n'

    def test_native_export_above_previous_16mib_limit_retains_exact_derivation(self):
        raw = self.padded_native_export(16 * 1024 * 1024 + 1)
        derived, report = curate.curate(raw)
        self.assertEqual(curate.verify(derived, report), report)
        self.assertEqual(report['raw_sql_sha256'], hashlib.sha256(raw).hexdigest())
        self.assertEqual(derived[derived.index(b'-- xxx'):], raw[raw.index(b'-- xxx'):])
        self.assertTrue(derived.startswith(curate.PREFLIGHT))

    def test_exact_32mib_derived_boundary_and_one_byte_overflow(self):
        self.assertEqual(curate.MAX_BYTES, 32 * 1024 * 1024)
        overhead = len(curate.curate(RAW)[0]) - len(RAW)
        raw = self.padded_native_export(curate.MAX_BYTES - overhead)
        derived, report = curate.curate(raw)
        self.assertEqual(len(derived), curate.MAX_BYTES)
        self.assertEqual(curate.verify(derived, report), report)
        oversized = derived + b' '
        with patch.object(curate, 'scope', side_effect=AssertionError('Size must refuse before parsing')) as scope:
            with self.assertRaisesRegex(ValueError, 'size or encoding'):
                curate.verify(oversized, {**report, 'derived_sql_sha256': hashlib.sha256(oversized).hexdigest()})
            scope.assert_not_called()

    def test_oversized_native_export_refuses_before_parsing_or_cli_output(self):
        raw = self.padded_native_export(curate.MAX_BYTES + 1)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, output, report = root/'raw.sql', root/'derived.sql', root/'receipt.json'
            source.write_bytes(raw)
            with patch.object(curate, 'scope', side_effect=AssertionError('Size must refuse before parsing')) as scope:
                with patch('sys.argv', ['curate', '--raw', str(source), '--output', str(output), '--receipt', str(report)]):
                    with self.assertRaisesRegex(ValueError, 'size or encoding'):
                        curate.main()
                scope.assert_not_called()
            self.assertEqual(source.stat().st_size, curate.MAX_BYTES + 1)
            self.assertFalse(output.exists())
            self.assertFalse(report.exists())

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



class RuntimeSqlTests(unittest.TestCase):
    def setUp(self):
        from tests.test_release_apex_led import ReviewedApexlangTests
        self.package = ReviewedApexlangTests()
        self.package.setUp()
        self.addCleanup(self.package.doCleanups)
        self.driver = self.package.static_upgrade_fixture()
        self.inputs = {'canonical': self.package.canonical,
                       'runtime_assets': self.package.asset.parent,
                       'apexlang_zip': self.package.archive}
        self.runtime = curate.asset_section('explorer.js', 'application/javascript',
                                           self.package.asset.read_bytes(), '41', 'utf-8')
        self.driver_section = curate.asset_section(self.driver['file_name'], self.driver['mime_type'],
            (self.package.canonical/self.driver['path']).read_bytes(), '42')
        self.raw = RAW + self.runtime + self.driver_section

    def test_exact_omission_keeps_complete_zip_runtime_assets_and_other_bytes(self):
        original_zip = self.package.archive.read_bytes()
        actual, report = curate.curate(self.raw, **self.inputs)
        expected, _ = curate.curate(RAW + self.runtime)
        self.assertEqual(actual, expected)
        self.assertEqual(curate.verify(actual, report, **self.inputs), report)
        self.assertEqual(report['transform'], 'apex-sql-first-runtime/v1.0.0')
        self.assertEqual(report['raw_sql_sha256'], curate.digest(self.raw))
        self.assertEqual(report['omitted_asset']['section_sha256'], curate.digest(self.driver_section))
        self.assertEqual(report['omitted_asset']['section_bytes'], len(self.driver_section))
        self.assertEqual(set(report['retained_runtime_assets']), {'explorer.js'})
        self.assertEqual(original_zip, self.package.archive.read_bytes())
        self.assertEqual(self.package.check()['archive_bytes'], original_zip)

    def test_fixed_multiblock_grammar_and_boundary_refusals(self):
        content = b'x' * 150001
        section = curate.asset_section('large.txt', 'text/plain', content, '51')
        self.assertEqual(curate.native_assets(section)['large.txt']['content'], content)
        for changed in (section.replace(b'null;\n', b'', 1),
                        section.replace(b'end;\n/\nbegin\n', b'end;\nbegin\n', 1),
                        section.replace(b'null;\n', b'null;\nnull;\n', 1)):
            with self.subTest(kind=curate.digest(changed)), self.assertRaises(ValueError):
                curate.native_assets(changed)

    def test_sequence_hex_reset_and_unknown_statement_refusals(self):
        variants = [self.driver_section.replace(b'table(1)', b'table(2)', 1),
                    self.driver_section.replace(b" := '", b" := 'F", 1),
                    self.driver_section.replace(b" := '", b" := 'GG", 1),
                    self.driver_section.replace(curate.RESET, b''),
                    self.driver_section.replace(curate.RESET, curate.RESET * 2),
                    self.driver_section.replace(b'begin\n', b'begin\nexecute immediate missing;\n', 1),
                    self.driver_section.replace(b'\nend;\n/\n', b'\nunknown.call;\nend;\n/\n')]
        for section in variants:
            with self.subTest(kind=curate.digest(section)), self.assertRaises(ValueError):
                curate.curate(RAW + self.runtime + section, **self.inputs)

    def test_missing_duplicate_name_mime_content_and_external_reference_refusals(self):
        variants = [RAW + self.runtime,
                    self.raw + self.driver_section,
                    self.raw.replace(self.driver['file_name'].encode(), b'wrong.bin'),
                    self.raw.replace(b"'application/octet-stream'", b"'text/plain'"),
                    self.raw.replace(b"table(1) := '424547494E", b"table(1) := '434547494E"),
                    RAW + ('-- reference '+self.driver['file_name']+'\n').encode() + self.runtime + self.driver_section,
                    RAW + b'-- foreign component reference wwv_flow_imp.id(42)\n' + self.runtime + self.driver_section,
                    self.raw.replace(b'wwv_flow_imp.id(41)', b'wwv_flow_imp.id(42)')]
        for value in variants:
            with self.subTest(kind=curate.digest(value)), self.assertRaises(ValueError):
                curate.curate(value, **self.inputs)

    def test_rehashed_receipt_cannot_change_omission_or_retain_driver(self):
        actual, report = curate.curate(self.raw, **self.inputs)
        for key, value in [('section_sha256', '0'*64), ('section_bytes', 1),
                           ('component_id', '43'), ('mime_type', 'text/plain')]:
            changed = {**report, 'omitted_asset': {**report['omitted_asset'], key: value}}
            with self.subTest(key=key), self.assertRaises(ValueError):
                curate.verify(actual, changed, **self.inputs)
        for field in ('canonical_manifest_sha256', 'apexlang_zip_sha256'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                curate.verify(actual, {**report, field:'0'*64}, **self.inputs)
        with self.assertRaises(ValueError):
            curate.verify(actual, {**report, 'unknown':True}, **self.inputs)
        changed = actual + self.driver_section
        with self.assertRaises(ValueError):
            curate.verify(changed, {**report, 'derived_sql_sha256':curate.digest(changed)}, **self.inputs)

    def test_actual_canonical_zip_and_runtime_inputs_are_required(self):
        actual, report = curate.curate(self.raw, **self.inputs)
        for missing in self.inputs:
            partial = dict(self.inputs);partial.pop(missing)
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                curate.verify(actual, report, **partial)
        for path in (self.package.canonical/self.driver['path'], self.package.archive, self.package.asset):
            original = path.read_bytes()
            path.write_bytes(original + b'changed')
            try:
                with self.subTest(path=path.name), self.assertRaises((ValueError, __import__('zipfile').BadZipFile)):
                    curate.verify(actual, report, **self.inputs)
            finally:
                path.write_bytes(original)

    def test_runtime_assets_cannot_be_removed_changed_or_added(self):
        actual, report = curate.curate(self.raw, **self.inputs)
        for raw in (actual.replace(self.runtime, b''),
                    actual.replace(b"'explorer.js'", b"'other.js'"),
                    actual + curate.asset_section('extra.js','text/plain',b'no','55')):
            with self.subTest(kind=curate.digest(raw)), self.assertRaises(ValueError):
                curate.verify(raw, {**report, 'derived_sql_sha256':curate.digest(raw)}, **self.inputs)

    def test_legacy_context_cannot_authorize_current_driver_profile(self):
        legacy, old = curate.curate(RAW + self.runtime)
        self.assertEqual(curate.verify(legacy, old), old)
        with self.assertRaises(ValueError):curate.curate(self.raw)
        with self.assertRaises(ValueError):curate.verify(legacy, old, **self.inputs)
        bad, old = curate._context_curate(self.raw)
        with self.assertRaises(ValueError):curate.verify(bad, old)
        actual, report = curate.curate(self.raw, **self.inputs)
        with self.assertRaises(ValueError):curate.verify(actual, report)

    def test_cli_partial_inputs_fail_before_any_output(self):
        source = self.package.root/'raw.sql';source.write_bytes(self.raw)
        output = self.package.root/'result.sql';receipt = self.package.root/'result.json'
        with patch('sys.argv', ['curate','--raw',str(source),'--output',str(output),
                               '--receipt',str(receipt),'--canonical',str(self.package.canonical)]):
            with self.assertRaises(ValueError):curate.main()
        self.assertFalse(output.exists());self.assertFalse(receipt.exists())

    def test_cli_new_contract_emits_actual_inputs_and_preserves_raw(self):
        source = self.package.root/'raw.sql';source.write_bytes(self.raw)
        output = self.package.root/'result.sql';receipt = self.package.root/'result.json'
        args=['curate','--raw',str(source),'--output',str(output),'--receipt',str(receipt)]
        for key, value in self.inputs.items():args += ['--'+key.replace('_','-'),str(value)]
        import io
        capture = io.StringIO()
        with patch('sys.argv', args), patch('sys.stdout', capture):curate.main()
        self.assertEqual(json.loads(capture.getvalue())['transform'],curate.RUNTIME_TRANSFORM)
        self.assertEqual(source.read_bytes(),self.raw)
        self.assertEqual(curate.verify(output.read_bytes(),json.loads(receipt.read_bytes()),**self.inputs)['transform'],curate.RUNTIME_TRANSFORM)


if __name__ == '__main__': unittest.main()
