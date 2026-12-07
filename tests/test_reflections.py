"""Reflection source, migration and lifecycle contracts. No Oracle execution."""
from pathlib import Path
import json
import re
import unittest
from scripts import build_database_installers as migrations

ROOT=Path(__file__).resolve().parents[1]
API=(ROOT/'sql/extensions/27_reflection_api.sql').read_text(encoding='utf-8')
DELETE=(ROOT/'sql/extensions/19_context_delete.sql').read_text(encoding='utf-8')
DISPATCH=(ROOT/'sql/extensions/05_apex_api.sql').read_text(encoding='utf-8')

class ReflectionContracts(unittest.TestCase):
    def test_reflection_family_is_separate_and_append_only(self):
        self.assertEqual(len(re.findall(r'INSERT INTO kcv_reflection_versions',API,re.I)),1)
        self.assertNotRegex(API,r'(?i)(UPDATE|DELETE FROM) kcv_reflection_versions')
        self.assertNotRegex(API,r'(?i)(INSERT INTO|UPDATE|DELETE FROM) kcv_(chat_turns|personal_operations|scenario_observations|scenario_revisions|context_requests)')
        self.assertNotRegex(API,r'(?i)(RUN_TEAM|DBMS_CLOUD_AI|EXECUTE IMMEDIATE|kcv_scenario\.ask)')
    def test_locked_owner_and_full_anchor_checks_precede_token_replay(self):
        save=API.split(' FUNCTION save_reflection(',2)[2]
        self.assertLess(save.index('lock_conversation'),save.index('lock_context'))
        self.assertLess(save.index('lock_context'),save.index('WHERE session_id=p_session AND request_token=p_request_token'))
        self.assertIn("t.session_id=s.session_id",API)
        self.assertIn("t.role='assistant'",API)
        self.assertIn('r.context_id=c.context_id',API)
        self.assertIn('kcv_access.assert_session(p_session,p_write)',API)
        self.assertIn('first_row.answer_revision_id<>p_revision',API)
        self.assertIn("NVL(first_row.execution_id,'-')<>NVL(p_execution,'-')",API)
        self.assertIn('IF run_rev<>p_revision THEN unavailable',API)
    def test_exact_retry_and_cas_have_no_retry_cache(self):
        save=API.split(' FUNCTION save_reflection(',2)[2]
        self.assertIn('r.answer_turn_id=p_answer_turn AND r.expected_version=p_expected_version AND DBMS_LOB.COMPARE(r.body,p_body)=0',save)
        self.assertLess(save.index('IF found THEN require'),save.index('require(head=p_expected_version'))
        self.assertIn('result:=saved(r,head,TRUE)',save)
        self.assertIn('COMMIT; -- Also release',save)
        self.assertIn('EXCEPTION WHEN OTHERS THEN ROLLBACK;kcv_personal_journey.unlock_context(cl);kcv_personal_journey.unlock_context(lk);RAISE;',save)
        self.assertIn('DBMS_LOB.GETLENGTH(p_body)<=4000',save)
        self.assertIn("REGEXP_LIKE(p_body,'[^[:space:]]')",save)
        self.assertNotIn('TRIM(p_body)',save)
    def test_history_is_scoped_bounded_and_uses_lookahead(self):
        history=API.split(' FUNCTION history(',2)[2].split(' FUNCTION save_reflection(')[0]
        self.assertIn('lock_conversation(p_session,FALSE)',history)
        self.assertIn('answer_turn_id=p_answer_turn AND version_no=p_before_version',history)
        self.assertIn('FETCH FIRST 21 ROWS ONLY',history)
        self.assertIn("IF n>20 THEN j.put('next_before_version',oldest);EXIT;END IF",history)
        self.assertIn('EXCEPTION WHEN OTHERS THEN kcv_personal_journey.unlock_context(lk);RAISE;',history)
    def test_deletion_inventory_and_purge_cover_all_versions_and_metadata(self):
        row=DELETE.split("UNION ALL SELECT 'F:'",1)[1].split('UNION ALL',1)[0]
        for field in ['version_id','session_id','answer_turn_id','answer_revision_id','execution_id','version_no','expected_version','request_token','recorded_at','HASH(body,4)']:
            self.assertIn(field,row)
        self.assertNotIn('MAX(version_no)',row)
        self.assertIn("j.put('reflection_versions',n)",DELETE)
        purge=DELETE.split('PROCEDURE remove_rows(',1)[1]
        for parent in ['kcv_response_runs','kcv_chat_turns','kcv_scenario_revisions','kcv_chat_sessions']:
            self.assertLess(purge.index('DELETE FROM kcv_reflection_versions'),purge.index('DELETE FROM '+parent))
        page=(ROOT/'apex/application/pages/p00015-delete-context.apx').read_text(encoding='utf-8')
        self.assertIn("'Reflection versions', JSON_VALUE(doc,'$.reflection_versions'",page)
    def test_dispatch_early_return_and_validated_numeric_inputs(self):
        branch=DISPATCH.split("IF action IN ('reflections','save_reflection') THEN",1)[1].split("IF action='trace'",1)[0]
        self.assertIn('integer_input(apex_application.g_x03)',branch)
        self.assertIn('integer_input(apex_application.g_x04,TRUE)',branch)
        self.assertIn("emit(result.to_clob());RETURN;",branch)
        self.assertNotIn('evidence_packet',branch)
        self.assertIn('n>9007199254740991',DISPATCH)
    def test_allocated_manifest_and_full_table_contract(self):
        manifest=migrations.validate_manifest(ROOT)
        self.assertEqual(len(manifest['migrations']),132)
        self.assertEqual(manifest['migrations'][123]['id'],'2.2.0-release-ready')
        self.assertEqual(manifest['migrations'][-1]['id'],'2.3.0-reflection-ready')
        suffix=manifest['migrations'][124:]
        self.assertEqual([m['source_unit'] for m in suffix[:5]],[0,0,1,1,1])
        self.assertEqual(suffix[3]['supersedes'],['2.0.0-c3-r5-007-kcv_context_delete-package-body'])
        self.assertEqual(suffix[4]['supersedes'],['2.0.0-c3-r3-003-kcv_apex-package-body'])
        for previous,item in zip(manifest['migrations'][123:],suffix):self.assertEqual(item['depends_on'],[previous['id']])
        verifier=migrations.read(ROOT/suffix[0]['verification'])
        for name in ['KCV_REFLECTION_VERSIONS','ANSWER_REVISION_ID','EXPECTED_VERSION','REQUEST_TOKEN','KCV_RESPONSE_RUNS','SYSTIMESTAMP']:
            self.assertIn(name,verifier)
    def test_readiness_contains_both_reflection_package_units_and_final_body(self):
        manifest=json.loads((ROOT/'db/manifest.json').read_text())
        backend=migrations.read(ROOT/manifest['migrations'][129]['verification'])
        final=migrations.read(ROOT/manifest['migrations'][131]['verification'])
        for kind in ['PACKAGE','PACKAGE BODY']:
            self.assertIn("check_digest('KCV_REFLECTIONS','"+kind+"'",backend)
        self.assertNotIn("check_digest('KCV_DEPLOY_CONTRACT','PACKAGE BODY'",backend)
        self.assertIn("check_digest('KCV_DEPLOY_CONTRACT','PACKAGE BODY'",final)

if __name__=='__main__':unittest.main()
