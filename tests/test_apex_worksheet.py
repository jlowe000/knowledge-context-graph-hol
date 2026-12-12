"""SQL-first packaging boundaries; these are not native execution acceptance."""
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from scripts import build_apex_worksheet as worksheet
from scripts import build_database_installers as migrations


HISTORICAL_V21_SOURCE = 'ab8439c617583bc80c7e256bc1dd100aa60b2627'


def historical_v21_fixture(target):
    """Materialize only pinned public 2.1 inputs; never inspect untracked work."""
    source = Path(__file__).resolve().parents[1]
    try:
        raw = subprocess.run(['git', '-C', str(source), 'archive', HISTORICAL_V21_SOURCE, '--',
                              'VERSION', 'db', 'sql', 'apex/application',
                              'apex/kcv-explorer.sql', 'apex/export-validation.json'],
                             check=True, capture_output=True).stdout
    except subprocess.CalledProcessError as error:
        raise RuntimeError('Historical 2.1 regression requires local Git source object '
                           + HISTORICAL_V21_SOURCE + ' and its public input paths. '
                           'Use a source checkout containing that history; no fetch was performed.') from error
    target = target.resolve()
    if target.exists():
        raise ValueError('Use a new historical fixture directory')
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        members = archive.getmembers()
        # Validate every member before writing anything. No extractall, links,
        # devices or Git/untracked data can enter the invocation-owned fixture.
        for member in members:
            path = Path(member.name)
            if (not (member.isdir() or member.isfile()) or path.is_absolute()
                    or '..' in path.parts or not (target/path).resolve().is_relative_to(target)):
                raise ValueError('Unsafe historical fixture archive member')
        for member in members:
            path = target/member.name
            if member.isdir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())
    return target


class WorksheetContractTests(unittest.TestCase):
    def test_historical_fixture_reports_missing_history_without_fetch_or_output(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'historical-source'
            with patch.object(subprocess,'run',side_effect=subprocess.CalledProcessError(128,'git archive')) as git:
                with self.assertRaisesRegex(RuntimeError,'requires local Git source object.*no fetch was performed'):
                    historical_v21_fixture(target)
            self.assertEqual(git.call_count,1)
            self.assertEqual(git.call_args.args[0][3],'archive')
            self.assertFalse(target.exists())

    @staticmethod
    def external_binds(sql):
        # Native export component source can contain hundreds of quoted binds;
        # only colon names outside ordinary SQL literals/comments are external.
        code=re.sub(r"'(?:''|[^'])*'|--[^\n]*|/\*[\s\S]*?\*/",' ',sql)
        return set(re.findall(r'(?<!:):([A-Za-z][A-Za-z0-9_]*)',code))

    def fixture(self, root, version='2.1.0'):
        (root/'apex/application').mkdir(parents=True)
        (root/'apex/application/application.apx').write_text('app fixture ()\n')
        (root/'apex/kcv-explorer.sql').write_text("begin\n null; -- native export fixture\nend;\n/\n")
        (root/'VERSION').write_text(version+'\n')
        (root/'db').mkdir()
        items=[]
        for migration_version, name in [('2.0.0','old'),(version,'current')]:
            payload='BEGIN NULL;END;\n'
            verification=f" require(1=1,'{name} physical contract');\n"
            (root/f'db/{name}.sql').write_text(payload)
            (root/f'db/{name}-verify.sql').write_text(verification)
            item={'id':migration_version+'-'+name+'-ready','version':migration_version,'group':'feature',
                  'depends_on':[items[-1]['id']] if items else [],
                  'payload':f'db/{name}.sql','payload_sha256':migrations.sha(payload),
                  'verification':f'db/{name}-verify.sql','verification_sha256':migrations.sha(verification)}
            if items:item['supersedes']=[items[-1]['id']]
            items.append(item)
        (root/'db/manifest.json').write_text(json.dumps({
            'format_version':1,'target_product_version':version,'migrations':items}))
        (root/'apex/export-validation.json').write_text(json.dumps({
            'product_version':version,'engine_import_export_verified':True,
            'engine':{'supporting_objects_exported':False},
            'application_source_sha256':worksheet.application_source_hash(root),
            'export_sql_sha256':hashlib.sha256((root/'apex/kcv-explorer.sql').read_text().encode()).hexdigest()}))
        return items

    def test_current_contract_precedes_import_and_preserves_historical_receipts(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);items=self.fixture(root)
            with patch.object(worksheet,'ROOT',root):
                sql=worksheet.build(mode='upgrade',runtime_targets=True).read_text()
            for item in items:
                digest=migrations.sha(item['payload_sha256']+':'+item['verification_sha256'])
                self.assertIn(digest,sql)
                self.assertIn("migration_id='"+item['id']+"'",sql)
            self.assertIn("product_version='2.1.0'",sql)
            self.assertIn("phase='COMPLETE' AND completed_at IS NOT NULL AND error_code IS NULL",sql)
            self.assertIn('current physical contract',sql)
            self.assertNotIn('old physical contract',sql)
            self.assertLess(sql.index('KCV schema verification passed'),sql.index('APEX_APPLICATION_INSTALL.SET_WORKSPACE'))
            self.assertLess(sql.index('SESSION_USER'),sql.index('SELECT COUNT(*) INTO l_checkpoint_count'))
            self.assertNotIn('2.0.0-c3-r7-ready',sql)
            self.assertNotIn('IF l_count<>16',sql)
            self.assertNotIn('GENERATE_APPLICATION_ID',sql)

    def test_changed_payload_or_postcondition_is_rejected_before_output(self):
        for part in ('current.sql','current-verify.sql'):
            with self.subTest(part=part),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);self.fixture(root)
                (root/'db'/part).write_text('changed\n')
                output=root/'out.sql'
                with patch.object(worksheet,'ROOT',root):
                    with self.assertRaisesRegex(ValueError,'Immutable migration hash mismatch'):
                        worksheet.build(output=output)
                self.assertFalse(output.exists())

    def test_sql_first_refuses_missing_or_included_supporting_object_acceptance(self):
        for value in (None,True,'false'):
            with self.subTest(value=value),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);self.fixture(root)
                path=root/'apex/export-validation.json';receipt=json.loads(path.read_text())
                receipt['engine']={} if value is None else {'supporting_objects_exported':value}
                path.write_text(json.dumps(receipt))
                with self.assertRaisesRegex(ValueError,'explicitly exclude Supporting Objects'):
                    worksheet.verify_upgrade_export(root)

    def test_mismatched_final_checkpoint_version_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.fixture(root)
            path=root/'db/manifest.json';manifest=json.loads(path.read_text())
            manifest['migrations'][-1]['version']='2.0.0'
            path.write_text(json.dumps(manifest))
            with patch.object(worksheet,'ROOT',root):
                with self.assertRaisesRegex(ValueError,'checkpoint must match'):
                    worksheet.build()

    def test_missing_canonical_history_cannot_fall_back_to_package_count(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);self.fixture(root)
            (root/'db/manifest.json').unlink()
            with patch.object(worksheet,'ROOT',root):
                with self.assertRaises(FileNotFoundError):worksheet.build()

    def test_old_release_and_build_targets_preserve_owner_and_binding_boundaries(self):
        for schema,workspace in [('KCV_LAB','KCV_KNOWLEDGE'),('KCV_V2_999','KCV_V2_999')]:
            with self.subTest(schema=schema),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);self.fixture(root)
                with patch.object(worksheet,'ROOT',root):
                    sql=worksheet.build(schema=schema,workspace=workspace,mode='upgrade').read_text()
                self.assertIn("SYS_CONTEXT('USERENV','SESSION_USER')<>'"+schema+"'",sql)
                self.assertIn("USER IN ('ADMIN','SYS','SYSTEM')",sql)
                self.assertIn("workspace='"+workspace+"'",sql)
                self.assertIn("owner='"+schema+"'",sql)
                self.assertIn('03_bind_deployment_owner.sql separately',sql)
                self.assertNotIn('INSERT INTO kcv_deploy_state',sql)
                self.assertNotIn('ALTER SESSION',sql)
                self.assertLess(sql.index('SET_AUTO_INSTALL_SUP_OBJ(FALSE)'),sql.index('null; -- native export fixture'))

    def test_current_real_manifest_supplies_all_receipts_and_final_version(self):
        root=Path(__file__).resolve().parents[1]
        manifest=migrations.validate_manifest(root)
        sql=worksheet.schema_verification(root,(root/'VERSION').read_text().strip())
        self.assertIn(manifest['migrations'][-1]['id'],sql)
        for item in manifest['migrations']:
            self.assertIn('Missing or incompatible completion receipt: '+item['id'],sql)
        self.assertIn('Retired',sql)

    def test_script_delivery_has_no_external_binds_and_keeps_matching_synthetic_contract_and_export(self):
        # Match the current target explicitly. Quoted page-item references must
        # survive transport without becoming installer inputs; this is not an
        # accepted native export or a reason to relabel the old 2.1 receipt.
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)
            root=output/'source';self.fixture(root,'2.2.0')
            export=root/'apex/kcv-explorer.sql'
            export.write_text("begin\n fixture_component(':P1_QUESTION & :P2_CONTEXT');\nend;\n/\n")
            receipt=root/'apex/export-validation.json'
            record=json.loads(receipt.read_text())
            record['export_sql_sha256']=hashlib.sha256(export.read_text().encode()).hexdigest()
            receipt.write_text(json.dumps(record))
            for mode in ('new','upgrade'):
                with self.subTest(mode=mode),patch.object(worksheet,'ROOT',root):
                    bound=worksheet.build(mode=mode,runtime_targets=True,
                        output=output/(mode+'-bound.sql')).read_text()
                    scripted=worksheet.build(mode=mode,worksheet_script_inputs=True,
                        output=output/(mode+'-script.sql')).read_text()
                    expected={'KCV_SCHEMA','KCV_WORKSPACE','KCV_APP_ALIAS'}
                    if mode=='upgrade':expected.add('KCV_APPLICATION_ID')
                    self.assertEqual(self.external_binds(bound),expected)
                    self.assertEqual(self.external_binds(scripted),set())
                    gate_start='DECLARE l_checkpoint_count NUMBER;'
                    gate_end=' APEX_APPLICATION_INSTALL.SET_WORKSPACE(l_workspace);'
                    self.assertEqual(bound[bound.index(gate_start):bound.index(gate_end)],
                                     scripted[scripted.index(gate_start):scripted.index(gate_end)])
                    native_start=' APEX_APPLICATION_INSTALL.SET_AUTO_INSTALL_SUP_OBJ(FALSE);'
                    self.assertEqual(bound[bound.index(native_start):],scripted[scripted.index(native_start):])
                    self.assertIn("product_version='2.2.0'",scripted)
                    self.assertIn(":P1_QUESTION ' || CHR(38) || ' :P2_CONTEXT",scripted)
                    self.assertIn('Run Script (F5)',scripted)
                    self.assertNotIn('bind prompts.',scripted)
                    self.assertTrue(scripted.endswith('END;\n/\n'))

    def test_script_placeholders_fail_closed_before_installation_and_keep_target_guards(self):
        for mode in ('new','upgrade'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as folder:
                root=Path(folder);self.fixture(root)
                with patch.object(worksheet,'ROOT',root):
                    sql=worksheet.build(mode=mode,worksheet_script_inputs=True).read_text()
                for name in ('schema','workspace','alias'):
                    self.assertIn(f'l_{name} VARCHAR2(128):=NULL;',sql)
                    self.assertNotIn(f'TRIM(:KCV_{name.upper()})',sql)
                null_gate=sql.index('IF l_schema IS NULL OR l_workspace IS NULL OR l_alias IS NULL THEN')
                format_gate=sql.index("IF NOT REGEXP_LIKE(l_schema,'^KCV_[A-Z0-9_]{1,26}$','c')")
                owner_gate=sql.index("SYS_CONTEXT('USERENV','SESSION_USER')<>l_schema")
                verification=sql.index('DECLARE l_checkpoint_count NUMBER;')
                install=sql.index('APEX_APPLICATION_INSTALL.SET_WORKSPACE(l_workspace)')
                self.assertLess(null_gate,format_gate)
                self.assertLess(format_gate,owner_gate)
                self.assertLess(owner_gate,verification)
                self.assertLess(verification,install)
                self.assertIn("USER IN ('ADMIN','SYS','SYSTEM')",sql)
                self.assertNotIn('ALTER SESSION',sql)
                self.assertNotIn('INSERT INTO kcv_deploy_state',sql)
                self.assertNotIn('MERGE INTO kcv_settings',sql)
                if mode=='new':
                    self.assertIn('WHERE workspace=l_workspace AND UPPER(alias)=l_alias',sql)
                    self.assertLess(sql.index('Application alias already exists'),sql.index('GENERATE_APPLICATION_ID'))
                    self.assertNotIn('l_existing_app_id',sql)
                else:
                    self.assertIn('l_existing_app_id NUMBER:=NULL;',sql)
                    self.assertIn('l_app_id:=l_existing_app_id;',sql)
                    self.assertIn('l_app_id IS NULL OR l_app_id<=0 OR l_app_id<>TRUNC(l_app_id)',sql)
                    self.assertIn('WHERE application_id=l_app_id AND workspace=l_workspace',sql)
                    self.assertIn('AND owner=l_schema AND UPPER(alias)=l_alias',sql)
                    self.assertLess(sql.index('Application, workspace, alias and parsing schema must match'),
                                    sql.index('SET_APPLICATION_ID(l_app_id)'))
                    self.assertNotIn('GENERATE_APPLICATION_ID',sql)

    def test_script_mode_rejects_ambiguous_or_silently_ignored_target_inputs(self):
        for args in ({'runtime_targets':True},{'schema':'KCV_V2_999'},
                     {'workspace':'KCV_V2_999'},{'alias':'KCV-CUSTOM'}):
            with self.subTest(args=args),tempfile.TemporaryDirectory() as folder:
                output=Path(folder)/'must-not-exist.sql'
                with self.assertRaisesRegex(ValueError,'Choose either|NULL placeholders'):
                    worksheet.build(worksheet_script_inputs=True,output=output,**args)
                self.assertFalse(output.exists())

    def test_existing_bind_mode_output_remains_identical_to_reviewed_package(self):
        # These hashes belong to the pinned historical 2.1 source and receipt,
        # not whichever unreleased version is currently being prepared.
        expected={
            'new':'2fe0210090adc426261519ba84c1a40135a54d21262bd2c0fa554bfdfcf6aa13',
            'upgrade':'08980ad557fe336aeeaecc1ea1cdf2a72b724727f73436a65377c07b3dcdc57e'}
        with tempfile.TemporaryDirectory() as folder:
            root=historical_v21_fixture(Path(folder)/'historical-source')
            self.assertEqual((root/'VERSION').read_text().strip(),'2.1.0')
            self.assertEqual(len(migrations.validate_manifest(root)['migrations']),121)
            for mode,digest in expected.items():
                with self.subTest(mode=mode),patch.object(worksheet,'ROOT',root):
                    output=worksheet.build(mode=mode,runtime_targets=True,
                        output=Path(folder)/(mode+'.sql'))
                    self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(),digest)



class RuntimeWorksheetTests(unittest.TestCase):
    def setUp(self):
        from tests.test_apex_sql_portability import RuntimeSqlTests
        from scripts import curate_apex_sql
        self.case=RuntimeSqlTests();self.case.setUp();self.addCleanup(self.case.doCleanups)
        self.root=self.case.package.root
        (self.root/'VERSION').write_text('2.3.0\n')
        raw,derivation=curate_apex_sql.curate(self.case.raw,**self.case.inputs)
        self.sql=self.root/'native.sql';self.sql.write_bytes(raw)
        self.receipt=self.root/'native.json'
        self.record={'product_version':'2.3.0','engine_import_export_verified':True,
            'engine':{'supporting_objects_exported':False},
            'application_source_sha256':worksheet.application_source_hash(self.root),
            'export_sql_sha256':hashlib.sha256(raw).hexdigest(),'artifact_derivation':derivation}
        self.receipt.write_text(json.dumps(self.record))
        self.arguments={'source_root':self.root,'native_sql':self.sql,'native_receipt':self.receipt,
            'canonical':self.case.package.canonical,'apexlang_zip':self.case.package.archive}

    def test_all_four_forms_validate_actual_runtime_inputs_without_control_flow_change(self):
        from scripts import curate_apex_sql
        from tests.test_apex_sql_portability import RAW
        original=dict(self.record)
        oldraw,old=curate_apex_sql.curate(RAW+self.case.runtime)
        self.assertEqual(oldraw,self.sql.read_bytes())
        for mode in ('new','upgrade'):
            for script in (False,True):
                output=self.root/f'{mode}-{script}.sql'
                common={'output':output,'mode':mode,'runtime_targets':not script,'worksheet_script_inputs':script}
                with patch.object(worksheet,'schema_verification',return_value=''):
                    actual=worksheet.build(**self.arguments,**common).read_bytes()
                    self.receipt.write_text(json.dumps({**original,'artifact_derivation':old}))
                    legacy={k:v for k,v in self.arguments.items() if k not in ('canonical','apexlang_zip')}
                    expected=worksheet.build(**legacy,**common).read_bytes()
                self.receipt.write_text(json.dumps(original))
                self.assertEqual(actual,expected)
                self.assertNotIn(self.case.driver['file_name'].encode(),actual)
                self.assertIn(b'create_app_static_file',actual)
                self.assertIn(b'SET_AUTO_INSTALL_SUP_OBJ(FALSE)',actual)

    def test_missing_or_changed_inputs_refuse_before_wrapper_output(self):
        output=self.root/'refused.sql'
        for omitted in ('canonical','apexlang_zip'):
            args=dict(self.arguments);args.pop(omitted)
            with self.subTest(omitted=omitted),self.assertRaises(ValueError):
                worksheet.build(**args,output=output)
            self.assertFalse(output.exists())
        for path in (self.case.package.canonical/self.case.driver['path'],self.case.package.archive,self.case.package.asset):
            original=path.read_bytes();path.write_bytes(original+b'changed')
            try:
                with self.subTest(path=path.name),self.assertRaises(ValueError):worksheet.build(**self.arguments,output=output)
                self.assertFalse(output.exists())
            finally:path.write_bytes(original)

if __name__=='__main__':unittest.main()
