"""Offline release-contract checks; no native/package installation acceptance."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import build_release as release
from scripts import build_apex_worksheet as worksheet
from scripts import build_database_installers as migrations
from scripts.release_profiles import release_profile
from tests import test_release_apex_led as historical_tests


ROOT = Path(__file__).resolve().parents[1]


class VersionContractTests(unittest.TestCase):
    def test_exact_supported_capabilities_origins_and_evidence_paths(self):
        for version, apex, origin, acceptance in (
                ('2.0.0', False, None, 'release-v2-paths-validation.json'),
                ('2.1.0', True, '2.0.0', 'release-v2.1-paths-validation.json'),
                ('2.2.0', True, '2.1.0', 'release-v2.2-paths-validation.json'),
                ('2.3.0', True, '2.2.0', 'release-v2.3-paths-validation.json')):
            with self.subTest(version=version):
                profile = release_profile(version)
                self.assertEqual(profile.apex_led, apex)
                self.assertEqual(profile.upgrade_from, origin)
                self.assertIn('sql_first', profile.capabilities)
                self.assertEqual(release.validation_path(version), 'db/verification/'+acceptance)
                self.assertEqual(release.apex_led_version(version), apex)
                if apex:
                    self.assertEqual(set(profile.required_routes),
                                     {'apex_led_clean', 'apex_led_upgrade', 'sql_first_clean', 'sql_first_upgrade'})
        self.assertIn('docs/migrate-to-v2.2.md', release.selected_documents(release_profile('2.2.0')))
        self.assertNotIn('docs/migrate-to-v2.1.md', release.selected_documents(release_profile('2.2.0')))
        with self.assertRaisesRegex(ValueError, 'does not support APEX-led'):
            release.reviewed_apexlang_package(ROOT, '2.0.0', None, None, None)

    def test_unknown_missing_and_malformed_versions_fail_before_snapshot_or_staging(self):
        for version in (None, '', '1.0.0', '2.1.1', '2.2', '02.2.0', '2.2.0-dev', '2.3.1', '3.0.0'):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                if version is not None:
                    (root/'VERSION').write_text(version, encoding='utf-8')
                output = root/'candidate'
                with patch.object(release, 'ROOT', root), patch.object(release, 'source_snapshot') as snapshot:
                    with self.assertRaisesRegex(ValueError, 'Supported exact versions: 2.0.0, 2.1.0, 2.2.0, 2.3.0'):
                        release.build(output)
                    snapshot.assert_not_called()
                self.assertFalse(output.exists())
                with self.assertRaisesRegex(ValueError, 'Unsupported release version'):
                    release.distribution_metadata(root, {}, version)

    def test_current_target_chain_and_reviewed_evidence_are_consistent(self):
        manifest = migrations.validate_manifest(ROOT)
        self.assertEqual((ROOT/'VERSION').read_text().strip(), '2.3.0')
        self.assertEqual(manifest['target_product_version'], '2.3.0')
        self.assertEqual(len(manifest['migrations']), 132)
        self.assertEqual([item['id'] for item in manifest['migrations'][-3:]], [
            '2.3.0-reflection-006-backend-ready',
            '2.3.0-reflection-007-kcv_deploy_contract-package-body', '2.3.0-reflection-ready'])
        self.assertEqual(manifest['migrations'][-1]['version'], '2.3.0')
        body = (ROOT/'sql/generated/kcv_deploy_contract.body.sql').read_text()
        self.assertIn("FUNCTION target_version RETURN VARCHAR2 IS BEGIN RETURN '2.3.0'", body)
        self.assertIn("FUNCTION target_checkpoint RETURN VARCHAR2 IS BEGIN RETURN '2.3.0-reflection-ready'", body)
        record = json.loads((ROOT/release.validation_path('2.3.0')).read_text())
        self.assertEqual(record['product_version'], '2.3.0')
        self.assertIn(record['status'], ('pending', 'passed'))
        self.assertFalse(record['publication_approved'])
        self.assertNotIn('publication_authorization', record)
        with self.assertRaisesRegex(ValueError, 'learner documentation'):
            release.require_distribution_documentation(ROOT, release_profile('2.3.0'))
        for name in release_profile('2.3.0').required_routes:
            route = record['routes'][name]
            self.assertIn(route['status'], ('pending', 'passed'))
            if route['status'] == 'passed':
                self.assertEqual(route['pending_checks'], [])
                self.assertTrue(route['artifacts'])
            else:
                self.assertTrue(route['pending_checks'])
            if name.endswith('upgrade'):
                self.assertEqual(route['from_product_version'], '2.2.0')
        if record['status'] == 'passed':
            self.assertEqual(record['pending_checks'], [])
            self.assertTrue(record['accepted_runtime_files'])
            self.assertTrue(all(route['status'] == 'passed' for route in record['routes'].values()))
        else:
            self.assertTrue(record['pending_checks'])
        with self.assertRaisesRegex(ValueError, 'four-route acceptance'):
            release.distribution_metadata(ROOT, {'dirty': False, 'branch': 'dev', 'commit': 'a'*40}, '2.3.0', True)

    def test_historical_tracked_export_cannot_satisfy_current_explicit_inputs(self):
        with self.assertRaisesRegex(ValueError, 'does not match the current source/export/version'):
            worksheet.verify_upgrade_export(ROOT)

    def test_stale_native_receipt_is_rejected_in_an_explicit_synthetic_fixture(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'apex').mkdir()
            (root/'VERSION').write_text('2.2.0\n')
            sql = '-- Synthetic export fixture\n'
            (root/'apex/kcv-explorer.sql').write_text(sql)
            receipt = {'application_source_sha256': 'a'*64,
                       'export_sql_sha256': hashlib.sha256(sql.encode()).hexdigest(),
                       'product_version': '2.1.0', 'engine_import_export_verified': True,
                       'engine': {'supporting_objects_exported': False}}
            (root/'apex/export-validation.json').write_text(json.dumps(receipt))
            with patch.object(worksheet, 'application_source_hash', return_value='a'*64):
                with self.assertRaisesRegex(ValueError, 'does not match the current source/export/version'):
                    worksheet.verify_upgrade_export(root)


class ReleaseDocumentRenderingTests(unittest.TestCase):
    def test_five_reviewed_punctuation_substitutions_are_path_specific_and_idempotent(self):
        for path in ('labs/provision-database/provision-database.md',
                     'labs/understand-collection/understand-collection.md'):
            original = ('- **Author** \u2014 Jason Lowe, standalone adaptation\n'
                        '- **Last Updated** \u2014 November 2026\n')
            expected = ('- **Author**: Jason Lowe, standalone adaptation\n'
                        '- **Last Updated**: November 2026\n')
            with self.subTest(path=path):
                actual = release.render_document(path, original)
                self.assertEqual(actual, expected)
                self.assertEqual(release.render_document(path, actual), actual)
        path = 'docs/release-dataset.md'
        expected = '## Public research expansion: 23 November 2026\n'
        actual = release.render_document(path, '## Public research expansion \u2014 23 November 2026\n')
        self.assertEqual(actual, expected)
        self.assertEqual(release.render_document(path, actual), actual)

    def test_punctuation_in_unrelated_paths_and_unselected_text_is_preserved(self):
        original = ('- **Author** \u2014 Jason Lowe, standalone adaptation\n'
                    '- **Last Updated** \u2014 November 2026\n'
                    '## Public research expansion \u2014 23 November 2026\n')
        for path in ('README.md', 'labs/another/another.md', 'docs/another.md'):
            with self.subTest(path=path):
                self.assertEqual(release.render_document(path, original), original)
        unrelated = ('- **Author** \u2014 Another author\n'
                     '- **Last Updated** \u2014 December 2026\n'
                     '## Public research expansion \u2014 24 November 2026\n')
        for path in ('labs/provision-database/provision-database.md',
                     'labs/understand-collection/understand-collection.md', 'docs/release-dataset.md'):
            with self.subTest(path=path):
                self.assertEqual(release.render_document(path, unrelated), unrelated)

    def test_existing_copy_wrapper_normalization_and_refusal_remain(self):
        self.assertEqual(release.render_document('docs/release-dataset.md', '<copy>\r\nText\r\n</copy>\r\n'), 'Text\n')
        with self.assertRaisesRegex(ValueError, 'inline LiveLabs copy wrapper'):
            release.render_document('docs/release-dataset.md', 'Text <copy>inline</copy>\n')


class LearnerDocumentationGateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.profile = release_profile('2.2.0')
        (self.root/'VERSION').write_text('2.2.0\n')
        self.record = json.loads((ROOT/self.profile.acceptance_path).read_text())
        self.save()

    def save(self):
        path = self.root/self.profile.acceptance_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(self.record), encoding='utf-8')

    def reviewed_fixture(self):
        templates = {}
        for relative in release.selected_documents(self.profile):
            name = 'release-docs/'+relative
            path = self.root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            raw = ('Synthetic documentation review fixture for '+name+'\n').encode()
            path.write_bytes(raw)
            templates[name] = hashlib.sha256(raw).hexdigest()
        self.record['learner_documentation'].update(status='passed', pending_checks=[], template_files=templates)
        self.save()

    def test_pending_documentation_rejects_even_with_native_inputs_before_source_scan(self):
        self.reviewed_fixture()
        self.record['learner_documentation'].update(status='pending', pending_checks=['Synthetic review pending'])
        self.save()
        with patch.object(release, 'ROOT', self.root), patch.object(release, 'source_snapshot') as snapshot:
            with patch.object(release, 'reviewed_apexlang_package') as native:
                with self.assertRaisesRegex(ValueError, 'learner documentation is not reviewed/ready'):
                    release.build(self.root/'candidate', apexlang_archive='fixture', apexlang_receipt='fixture',
                                  apexlang_canonical='fixture')
                snapshot.assert_not_called()
                native.assert_not_called()
        self.assertFalse((self.root/'candidate').exists())

    def test_reviewed_exact_template_map_proceeds_to_native_inputs_without_claiming_acceptance(self):
        self.reviewed_fixture()
        release.require_distribution_documentation(self.root, self.profile)
        with patch.object(release, 'ROOT', self.root), patch.object(release, 'source_snapshot', return_value={'dirty': True}):
            with self.assertRaisesRegex(ValueError, '--apexlang-zip'):
                release.build(self.root/'candidate')
        self.assertFalse((self.root/'candidate').exists())
        self.assertFalse(self.record['publication_approved'])

    def test_wrong_target_pending_claim_or_changed_template_cannot_reuse_review(self):
        self.reviewed_fixture()
        original = copy.deepcopy(self.record)
        for field, value in (('product_version', '2.1.0'), ('status', 'pending'),
                             ('pending_checks', ['review routes'])):
            with self.subTest(field=field):
                self.record = copy.deepcopy(original)
                self.record['learner_documentation'][field] = value
                self.save()
                with self.assertRaisesRegex(ValueError, 'not reviewed/ready'):
                    release.require_distribution_documentation(self.root, self.profile)
        self.record = original
        self.save()
        guide = self.root/'release-docs/docs/migrate-to-v2.2.md'
        guide.write_text('changed after review')
        with self.assertRaisesRegex(ValueError, 'Missing or changed template'):
            release.require_distribution_documentation(self.root, self.profile)
        guide.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or changed template'):
            release.require_distribution_documentation(self.root, self.profile)
        self.record['learner_documentation']['template_files'].pop('release-docs/docs/migrate-to-v2.2.md')
        self.save()
        with self.assertRaisesRegex(ValueError, 'template inventory differs'):
            release.require_distribution_documentation(self.root, self.profile)

    def test_contract_selection_rejects_version_or_document_changes_before_native_checks(self):
        self.reviewed_fixture()
        for changed in ('VERSION', 'release-docs/README.md'):
            with self.subTest(changed=changed):
                original = (self.root/changed).read_bytes()
                def changed_snapshot(_):
                    (self.root/changed).write_bytes(b'2.0.0\n' if changed == 'VERSION' else b'changed\n')
                    return {'dirty': True}
                with patch.object(release, 'ROOT', self.root), patch.object(release, 'source_snapshot', side_effect=changed_snapshot):
                    with self.assertRaisesRegex(ValueError, 'version changed|Missing or changed template'):
                        release.build(self.root/'candidate')
                (self.root/changed).write_bytes(original)


class SuccessorAcceptanceTests(unittest.TestCase):
    def setUp(self):
        # Reuse the small historical synthetic transport fixture, never its
        # recorded real acceptance. This preserves both submission form checks.
        fixture = historical_tests.V21PublicationTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root, self.stage = fixture.root, fixture.stage
        self.record, self.snapshot = fixture.record, fixture.snapshot
        self.version = '2.2.0'
        self.record['product_version'] = self.version
        for relative in (release.V21_ACCEPTANCE, release.validation_path(self.version)):
            path = self.stage/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"fixture_only":true}')
        self.record['accepted_runtime_files'] = release.runtime_inventory(self.stage, self.version)
        for route, entry in self.record['routes'].items():
            entry['artifacts'] = dict(self.record['accepted_runtime_files'])
            if route.startswith('sql_first_'):
                entry['application_installation']['transport_acceptance']['execution_client'] = 'Database Actions'
            if route.endswith('upgrade'):
                entry['from_product_version'] = '2.1.0'
        self.save()

    def save(self):
        (self.root/release.validation_path(self.version)).write_text(json.dumps(self.record), encoding='utf-8')

    def test_synthetic_successor_requires_its_own_origins_and_exact_historical_inventory(self):
        metadata = release.distribution_metadata(self.root, self.snapshot, self.version, True)
        self.assertEqual(metadata['release_label'], self.version)
        compared = release.compare_route_acceptance(self.root, self.stage, self.version)
        self.assertEqual(compared['acceptance_record'], release.validation_path(self.version))
        self.assertIn(release.V21_ACCEPTANCE, self.record['accepted_runtime_files'])
        self.assertNotIn(release.validation_path(self.version), self.record['accepted_runtime_files'])
        # Current acceptance is excluded solely to avoid its own hash cycle.
        (self.stage/release.validation_path(self.version)).write_text('{"changed_active_receipt":true}')
        release.compare_route_acceptance(self.root, self.stage, self.version)
        (self.stage/release.V21_ACCEPTANCE).write_text('{"changed_history":true}')
        with self.assertRaisesRegex(ValueError, 'runtime differs'):
            release.compare_route_acceptance(self.root, self.stage, self.version)

    def test_old_approval_wrong_origin_missing_route_and_dirty_source_fail(self):
        original = copy.deepcopy(self.record)
        changes = [('product_version', '2.1.0'), ('publication_approved', False), ('pending_checks', ['runtime'])]
        for field, value in changes:
            with self.subTest(field=field):
                self.record = copy.deepcopy(original)
                self.record[field] = value
                self.save()
                with self.assertRaisesRegex(ValueError, 'four-route acceptance'):
                    release.distribution_metadata(self.root, self.snapshot, self.version, True)
        for route in release_profile(self.version).required_routes:
            with self.subTest(route=route):
                self.record = copy.deepcopy(original)
                self.record['routes'].pop(route)
                self.save()
                with self.assertRaisesRegex(ValueError, 'four-route acceptance'):
                    release.distribution_metadata(self.root, self.snapshot, self.version, True)
        for origin in ('2.0.0', '2.2.0', None):
            self.record = copy.deepcopy(original)
            self.record['routes']['apex_led_upgrade']['from_product_version'] = origin
            self.save()
            with self.subTest(origin=origin), self.assertRaisesRegex(ValueError, 'origin 2.1.0'):
                release.distribution_metadata(self.root, self.snapshot, self.version, True)
        self.record = original
        self.save()
        with self.assertRaisesRegex(ValueError, 'clean committed source'):
            release.distribution_metadata(self.root, {'dirty': True}, self.version, True)
        with self.assertRaisesRegex(ValueError, 'committed dev source'):
            release.distribution_metadata(self.root, {**self.snapshot, 'branch': 'feature/fixture'}, self.version, True)

    def test_record_target_and_route_artifact_tampering_are_rejected(self):
        self.record['product_version'] = '2.1.0'
        self.save()
        with self.assertRaisesRegex(ValueError, 'wrong version or format'):
            release.compare_route_acceptance(self.root, self.stage, self.version)
        self.record['product_version'] = self.version
        self.record['routes']['apex_led_upgrade']['artifacts'][release.APEX_LED_ARCHIVE] = '0'*64
        self.save()
        with self.assertRaisesRegex(ValueError, 'does not identify its recorded artifacts'):
            release.compare_route_acceptance(self.root, self.stage, self.version)

    def test_new_transport_evidence_requires_a_known_client(self):
        transport = self.record['routes']['sql_first_clean']['application_installation']['transport_acceptance']
        for client in (None, '', 'Unknown', ['SQLcl']):
            with self.subTest(client=client):
                transport['execution_client'] = client
                self.save()
                with self.assertRaisesRegex(ValueError, 'supported execution client'):
                    release.compare_route_acceptance(self.root, self.stage, self.version)
        del transport['execution_client']
        self.save()
        with self.assertRaisesRegex(ValueError, 'supported execution client'):
            release.compare_route_acceptance(self.root, self.stage, self.version)

    def test_sqlcl_requires_full_script_with_scoped_derivation_for_both_routes(self):
        for route in ('sql_first_clean', 'sql_first_upgrade'):
            transport = self.fixture.set_transport(route, script=True, substituted=True)
            transport['execution_client'] = 'SQLcl'
        self.save()
        self.assertEqual(release.compare_route_acceptance(self.root, self.stage, self.version)['comparison'], 'passed')
        original = copy.deepcopy(self.record)
        for route in ('sql_first_clean', 'sql_first_upgrade'):
            for field, value in (('execution_mode', 'Run Statement'), ('derivation', {'kind': 'unchanged'})):
                with self.subTest(route=route, field=field):
                    self.record = copy.deepcopy(original)
                    self.record['routes'][route]['application_installation']['transport_acceptance'][field] = value
                    self.save()
                    with self.assertRaisesRegex(ValueError, 'SQLcl full-script substitution evidence'):
                        release.compare_route_acceptance(self.root, self.stage, self.version)
    def test_historical_apexlang_receipt_cannot_be_reused_for_new_target(self):
        fixture = historical_tests.ReviewedApexlangTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        with self.assertRaisesRegex(ValueError, 'receipt does not match'):
            release.reviewed_apexlang_package(fixture.root, self.version, fixture.archive,
                                              fixture.receipt_path, fixture.canonical)


if __name__ == '__main__':
    unittest.main()
