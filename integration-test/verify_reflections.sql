-- PREPARED NATIVE TEST, not evidence of execution.
-- Run only as the explicitly authorised disposable test-schema owner after
-- installing 2.3.0, with its existing RDF network and learning admission ready.
-- Caller must create VARCHAR2 bind kcv_reflection_test_opt_in and set it to
-- DISPOSABLE_SYNTHETIC_FIXTURE. This file does not select a connection/target.
-- Creates only uniquely named synthetic relational fixtures; no model request,
-- graph creation, application import, credential or grant operation is made.
-- Saves commit. Failure cleanup is restricted to these generated identities.
-- Separate authenticated APEX and two-session race tests are still required.
DECLARE
 cid VARCHAR2(32):='C'||SUBSTR(RAWTOHEX(SYS_GUID()),1,31);
 other_cid VARCHAR2(32):='C'||SUBSTR(RAWTOHEX(SYS_GUID()),1,31);
 sid VARCHAR2(40):='S'||RAWTOHEX(SYS_GUID());other_sid VARCHAR2(40):='S'||RAWTOHEX(SYS_GUID());
 rev VARCHAR2(40):='R'||RAWTOHEX(SYS_GUID());other_rev VARCHAR2(40):='R'||RAWTOHEX(SYS_GUID());
 eid VARCHAR2(40):='E'||RAWTOHEX(SYS_GUID());tok VARCHAR2(40):=RAWTOHEX(SYS_GUID());
 -- Provider IDs have native UUID shape; the absent-ID guard precedes fixture writes.
 provider_id VARCHAR2(36):=REGEXP_REPLACE(RAWTOHEX(SYS_GUID()),'^(.{8})(.{4})(.{4})(.{4})(.{12})$','\1-\2-\3-\4-\5');
 other_provider_id VARCHAR2(36):=REGEXP_REPLACE(RAWTOHEX(SYS_GUID()),'^(.{8})(.{4})(.{4})(.{4})(.{12})$','\1-\2-\3-\4-\5');
 fixture_started BOOLEAN:=FALSE;answer_id NUMBER;user_id NUMBER;legacy_id NUMBER;foreign_id NUMBER;n NUMBER;
 scope_id VARCHAR2(128);subject_id VARCHAR2(128);reply CLOB;before_digest VARCHAR2(64);
 j JSON_OBJECT_T;first_save JSON_OBJECT_T;pv JSON_OBJECT_T;rows_json JSON_ARRAY_T;
 words CLOB:=TO_CLOB('  Synthetic interpretation <script>inert()</script>')||CHR(10)||'Earlier wording stays.';
 PROCEDURE ok(p_ok BOOLEAN,p_message VARCHAR2) IS BEGIN
  IF p_ok IS NULL OR NOT p_ok THEN RAISE_APPLICATION_ERROR(-20990,p_message);END IF;
 END;
 PROCEDURE make_context(c VARCHAR2,s VARCHAR2,r VARCHAR2,p_provider VARCHAR2) IS BEGIN
  INSERT INTO kcv_personal_contexts(context_id,owner_scope,owner_subject,title,draft_json)
   VALUES(c,scope_id,subject_id,'Synthetic reflection fixture','{}');
  INSERT INTO kcv_scenario_revisions(revision_id,context_id,base_graph,overlay_graph,context_json)
   VALUES(r,c,'SYNTHETIC_REFLECTION_BASE','KCV_O_'||SUBSTR(RAWTOHEX(SYS_GUID()),1,16),'{}');
  INSERT INTO kcv_chat_sessions(session_id,owner_name,conversation_id,context_id,revision_id,personal_context_id)
   VALUES(s,SYS_CONTEXT('USERENV','SESSION_USER'),p_provider,c,r,c);
  INSERT INTO kcv_context_attachments(session_id,owner_scope,owner_subject,apex_session_id)
   VALUES(s,scope_id,subject_id,'DB');
 END;
 PROCEDURE cleanup(c VARCHAR2) IS BEGIN
  -- Only this invocation's two unguessable fixture context IDs are allowed.
  IF c<>cid AND c<>other_cid THEN RAISE_APPLICATION_ERROR(-20990,'Unexpected cleanup identity');END IF;
  DELETE FROM kcv_reflection_versions WHERE session_id IN(SELECT session_id FROM kcv_chat_sessions WHERE personal_context_id=c);
  DELETE FROM kcv_response_runs WHERE session_id IN(SELECT session_id FROM kcv_chat_sessions WHERE personal_context_id=c);
  DELETE FROM kcv_chat_turns WHERE session_id IN(SELECT session_id FROM kcv_chat_sessions WHERE personal_context_id=c);
  DELETE FROM kcv_context_attachments WHERE session_id IN(SELECT session_id FROM kcv_chat_sessions WHERE personal_context_id=c);
  DELETE FROM kcv_chat_sessions WHERE personal_context_id=c;
  DELETE FROM kcv_scenario_revisions WHERE context_id=c;
  DELETE FROM kcv_personal_contexts WHERE context_id=c;
  DELETE FROM kcv_context_delete_resources WHERE context_id=c;
  DELETE FROM kcv_context_deletions WHERE context_id=c;
 END;
 PROCEDURE rejected(mode_name VARCHAR2,expected_code NUMBER) IS BEGIN
  BEGIN
   CASE mode_name
    WHEN 'token text' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,0,'Changed text',tok);
    WHEN 'token version' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,1,words,tok);
    WHEN 'token answer' THEN reply:=kcv_reflections.save_reflection(sid,legacy_id,0,words,tok);
    WHEN 'stale' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,0,words,RAWTOHEX(SYS_GUID()));
    WHEN 'foreign answer' THEN reply:=kcv_reflections.history(sid,foreign_id);
    WHEN 'user turn' THEN reply:=kcv_reflections.history(sid,user_id);
    WHEN 'foreign cursor' THEN reply:=kcv_reflections.history(sid,legacy_id,1);
    WHEN 'blank' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,1,CHR(10)||' ',RAWTOHEX(SYS_GUID()));
    WHEN 'large' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,1,TO_CLOB(RPAD('x',4001,'x')),RAWTOHEX(SYS_GUID()));
    WHEN 'read denied' THEN reply:=kcv_reflections.history(sid,answer_id);
    WHEN 'replay denied' THEN reply:=kcv_reflections.save_reflection(sid,answer_id,0,words,tok);
    ELSE RAISE_APPLICATION_ERROR(-20990,'Unknown synthetic test');
   END CASE;
   RAISE_APPLICATION_ERROR(-20990,'Unexpected success: '||mode_name);
  EXCEPTION WHEN OTHERS THEN IF SQLCODE<>expected_code THEN RAISE;END IF;END;
 END;
BEGIN
 ok(:kcv_reflection_test_opt_in='DISPOSABLE_SYNTHETIC_FIXTURE','Explicit isolated fixture opt-in is required');
 ok(SYS_CONTEXT('USERENV','SESSION_USER')=SYS_CONTEXT('USERENV','CURRENT_SCHEMA')
  AND SYS_CONTEXT('USERENV','SESSION_USER') NOT IN('ADMIN','SYS','SYSTEM')
  AND SYS_CONTEXT('APEX$SESSION','APP_ID') IS NULL,'Use the authorised isolated DB owner, not an APEX/gateway session');
 scope_id:=kcv_access.owner_scope;subject_id:=kcv_access.owner_subject;
 SELECT COUNT(*) INTO n FROM user_cloud_ai_conversations WHERE conversation_id IN(provider_id,other_provider_id);
 ok(n=0 AND provider_id<>other_provider_id,'Synthetic provider IDs must be distinct and absent');
 fixture_started:=TRUE;
 make_context(cid,sid,rev,provider_id);make_context(other_cid,other_sid,other_rev,other_provider_id);
 INSERT INTO kcv_chat_turns(session_id,revision_id,role,body) VALUES(sid,rev,'user','Synthetic question') RETURNING turn_id INTO user_id;
 INSERT INTO kcv_chat_turns(session_id,revision_id,role,body) VALUES(sid,rev,'assistant','Synthetic answer unchanged') RETURNING turn_id INTO answer_id;
 INSERT INTO kcv_chat_turns(session_id,revision_id,role,body) VALUES(sid,rev,'assistant','Synthetic legacy answer') RETURNING turn_id INTO legacy_id;
 INSERT INTO kcv_chat_turns(session_id,revision_id,role,body) VALUES(other_sid,other_rev,'assistant','Synthetic other conversation') RETURNING turn_id INTO foreign_id;
 INSERT INTO kcv_response_runs(execution_id,session_id,revision_id,conversation_id,user_turn_id,assistant_turn_id,request_mode,question,context_json,sources_json,history_json,status)
  VALUES(eid,sid,rev,provider_id,user_id,answer_id,'question','Synthetic question','{}','[]','[]','COMPLETED');COMMIT;
 j:=JSON_OBJECT_T.parse(kcv_reflections.history(sid,answer_id));ok(j.get_number('current_version')=0,'Empty head');
 ok(j.get_string('execution_id')=eid AND j.get_string('answer_revision_id')=rev,'Exact anchor');
 j:=JSON_OBJECT_T.parse(kcv_reflections.history(sid,legacy_id));ok(j.get_string('evidence_availability')='LEGACY','Legacy evidence must stay unavailable');
 first_save:=JSON_OBJECT_T.parse(kcv_reflections.save_reflection(sid,answer_id,0,words,tok));
 j:=JSON_OBJECT_T.parse(kcv_reflections.save_reflection(sid,answer_id,0,words,tok));
 ok(j.get_boolean('replayed') AND j.get_number('version_id')=first_save.get_number('version_id'),'Exact retry identity');
 rejected('token text',-20245);rejected('token version',-20245);rejected('token answer',-20245);rejected('stale',-20242);
 rejected('foreign answer',-20241);rejected('user turn',-20241);rejected('foreign cursor',-20241);rejected('blank',-20244);rejected('large',-20244);
 pv:=JSON_OBJECT_T.parse(kcv_context_delete.preview(cid));before_digest:=pv.get_string('preview_digest');
 reply:=kcv_reflections.save_reflection(sid,answer_id,1,'A later synthetic interpretation',RAWTOHEX(SYS_GUID()));
 j:=JSON_OBJECT_T.parse(kcv_context_delete.preview(cid));ok(j.get_string('preview_digest')<>before_digest,'New version must invalidate deletion preview');
 before_digest:=j.get_string('preview_digest');
 j:=JSON_OBJECT_T.parse(kcv_reflections.save_reflection(sid,answer_id,0,words,tok));
 ok(j.get_number('version')=1 AND j.get_number('current_version')=2,'Old replay must not become head');
 j:=JSON_OBJECT_T.parse(kcv_context_delete.preview(cid));ok(j.get_string('preview_digest')=before_digest,'Replay must not change deletion inventory');
 BEGIN reply:=kcv_context_delete.delete_context(cid,pv.get_number('expected_version'),pv.get_string('expected_head'),pv.get_string('preview_digest'),RAWTOHEX(SYS_GUID()));RAISE_APPLICATION_ERROR(-20990,'Stale deletion preview accepted');
 EXCEPTION WHEN OTHERS THEN IF SQLCODE<>-20242 THEN RAISE;END IF;END;
 FOR v IN 3..21 LOOP reply:=kcv_reflections.save_reflection(sid,answer_id,v-1,'Synthetic interpretation '||v,RAWTOHEX(SYS_GUID()));END LOOP;
 j:=JSON_OBJECT_T.parse(kcv_reflections.history(sid,answer_id));rows_json:=j.get_array('versions');
 ok(rows_json.get_size=20 AND j.get_number('next_before_version')=2,'History first page bound/cursor');
 j:=JSON_OBJECT_T.parse(kcv_reflections.history(sid,answer_id,2));rows_json:=j.get_array('versions');
 ok(rows_json.get_size=1,'History earlier page size');j:=TREAT(rows_json.get(0) AS JSON_OBJECT_T);ok(j.get_number('version')=1,'History earlier version');
 SELECT COUNT(*) INTO n FROM kcv_reflection_versions WHERE session_id=sid AND version_no=1 AND DBMS_LOB.COMPARE(body,words)=0;ok(n=1,'Original wording retained exactly');
 UPDATE kcv_personal_contexts SET lifecycle='ARCHIVED',prior_lifecycle='DRAFT' WHERE context_id=cid;COMMIT;
 j:=JSON_OBJECT_T.parse(kcv_reflections.history(sid,answer_id));ok(j.get_boolean('read_only'),'Archived read');rejected('replay denied',-20243);
 UPDATE kcv_personal_contexts SET lifecycle='DRAFT',prior_lifecycle=NULL WHERE context_id=cid;COMMIT;
 reply:=kcv_reflections.save_reflection(sid,answer_id,21,'After restore',RAWTOHEX(SYS_GUID()));
 UPDATE kcv_personal_contexts SET owner_subject='SYNTHETIC_OTHER_ACCOUNT' WHERE context_id=cid;COMMIT;
 rejected('read denied',-20241);rejected('replay denied',-20241);
 UPDATE kcv_personal_contexts SET owner_subject=subject_id WHERE context_id=cid;COMMIT;
 INSERT INTO kcv_context_deletions(context_id,owner_scope,owner_subject,request_token,expected_version,preview_digest,counts_json)
  VALUES(cid,scope_id,subject_id,RAWTOHEX(SYS_GUID()),1,RPAD('0',64,'0'),'{}');COMMIT;
 rejected('read denied',-20248);rejected('replay denied',-20248);
 DELETE FROM kcv_context_deletions WHERE context_id=cid;COMMIT;
 SELECT COUNT(*) INTO n FROM kcv_chat_turns WHERE turn_id=answer_id AND DBMS_LOB.COMPARE(body,TO_CLOB('Synthetic answer unchanged'))=0;ok(n=1,'Original answer changed');
 SELECT COUNT(*) INTO n FROM kcv_scenario_observations WHERE session_id=sid;ok(n=0,'Reflection created an observation');
 pv:=JSON_OBJECT_T.parse(kcv_context_delete.preview(cid));ok(pv.get_object('counts').get_number('reflection_versions')=22,'Inventory omits old versions');
 j:=JSON_OBJECT_T.parse(kcv_context_delete.delete_context(cid,pv.get_number('expected_version'),pv.get_string('expected_head'),pv.get_string('preview_digest'),RAWTOHEX(SYS_GUID())));
 ok(j.get_string('status')='DELETED','Confirmed deletion did not finish');
 SELECT COUNT(*) INTO n FROM kcv_reflection_versions WHERE session_id=sid;ok(n=0,'Reflection bodies/tokens/anchors remain');
 SELECT COUNT(*) INTO n FROM kcv_chat_turns WHERE turn_id=foreign_id;ok(n=1,'Other context changed');
 cleanup(cid);cleanup(other_cid);COMMIT;
 DBMS_OUTPUT.PUT_LINE('Reflection native synthetic checks passed; authenticated APEX and concurrent races remain separate');
EXCEPTION WHEN OTHERS THEN
 ROLLBACK;IF fixture_started THEN cleanup(cid);cleanup(other_cid);COMMIT;END IF;RAISE;
END;
/
