l_expected:=TO_CLOB('');
 l_expected:=l_expected||TO_CLOB('PACKAGE BODY kcv_reflections AS
 PROCEDURE require(p_ok BOOLEAN,p_message VARCHAR2,p_code NUMBER DEFAULT -20244) IS BEGIN
  IF p_ok IS NULL OR NOT p_ok THEN RAISE_APPLICATION_ERROR(p_code,p_message);END IF;
 END;
 PROCEDURE unavailable IS BEGIN RAISE_APPLICATION_ERROR(-20241,''CONTEXT_UNAVAILABLE: Saved conversation or answer is unavailable'');END;
 PROCEDURE anchor(p_session VARCHAR2,p_answer_turn NUMBER,p_write BOOLEAN,
   p_context OUT VARCHAR2,p_revision OUT VARCHAR2,p_execution OUT VARCHAR2,p_read_only OUT BOOLEAN) IS
  life VARCHAR2(16);run_rev VARCHAR2(40);first_row kcv_reflection_versions%ROWTYPE;
 BEGIN
  kcv_access.assert_session(p_session,p_write);
  require(p_answer_turn>0 AND p_an');
 l_expected:=l_expected||TO_CLOB('swer_turn=TRUNC(p_answer_turn),''VALIDATION_ERROR: Supply a saved answer identity'');
  SELECT s.personal_context_id,t.revision_id,c.lifecycle INTO p_context,p_revision,life
   FROM kcv_chat_sessions s JOIN kcv_chat_turns t ON t.session_id=s.session_id
   JOIN kcv_personal_contexts c ON c.context_id=s.personal_context_id
   JOIN kcv_scenario_revisions r ON r.revision_id=t.revision_id AND r.context_id=c.context_id
   WHERE s.session_id=p_session AND t.turn_id=p_answer_turn AND t.role=''assistant'';
  kcv_access.assert_context(p_context);p_read_only:=life=''ARCHIVED'';
  IF p_write THEN require(NOT p_read_only,''CONTEXT_ARCHIVED: Restore this context before editing'',-20243);END IF;
  BEGIN SELECT exe');
 l_expected:=l_expected||TO_CLOB('cution_id,revision_id INTO p_execution,run_rev FROM kcv_response_runs
   WHERE session_id=p_session AND assistant_turn_id=p_answer_turn;
   IF run_rev<>p_revision THEN unavailable;END IF;
  EXCEPTION WHEN NO_DATA_FOUND THEN p_execution:=NULL;END;
  BEGIN SELECT * INTO first_row FROM kcv_reflection_versions
   WHERE session_id=p_session AND answer_turn_id=p_answer_turn AND version_no=1;
   IF first_row.answer_revision_id<>p_revision OR NVL(first_row.execution_id,''-'')<>NVL(p_execution,''-'') THEN unavailable;END IF;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;END;
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN unavailable;
 END;
 FUNCTION saved(p_row kcv_reflection_versions%ROWTYPE,p_current N');
 l_expected:=l_expected||TO_CLOB('UMBER,p_replayed BOOLEAN) RETURN CLOB IS j JSON_OBJECT_T:=JSON_OBJECT_T();BEGIN
  j.put(''session_id'',p_row.session_id);j.put(''answer_turn_id'',p_row.answer_turn_id);j.put(''version_id'',p_row.version_id);
  j.put(''version'',p_row.version_no);j.put(''recorded_at'',TO_CHAR(p_row.recorded_at,''YYYY-MM-DD"T"HH24:MI:SS.FF3TZH:TZM''));
  j.put(''replayed'',p_replayed);j.put(''current_version'',p_current);RETURN j.to_clob();
 END;
 FUNCTION history(p_session VARCHAR2,p_answer_turn NUMBER,p_before_version NUMBER DEFAULT NULL) RETURN CLOB IS
  lk PLS_INTEGER;ctx VARCHAR2(40);rev VARCHAR2(40);eid VARCHAR2(40);ro BOOLEAN;n NUMBER;head NUMBER;oldest NUMBER;
  j JSON_OBJECT_T:=JSON_OBJECT_T();v JSON_OBJECT_T;rows_js');
 l_expected:=l_expected||TO_CLOB('on JSON_ARRAY_T:=JSON_ARRAY_T();result CLOB;
 BEGIN
  lk:=kcv_personal_journey.lock_conversation(p_session,FALSE);
  anchor(p_session,p_answer_turn,FALSE,ctx,rev,eid,ro);
  IF p_before_version IS NOT NULL THEN
   require(p_before_version>0 AND p_before_version=TRUNC(p_before_version),''VALIDATION_ERROR: Supply a valid history cursor'');
   SELECT COUNT(*) INTO n FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn AND version_no=p_before_version;
   IF n<>1 THEN unavailable;END IF;
  END IF;
  SELECT NVL(MAX(version_no),0) INTO head FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn;
  j.put(''session_id'',p_session);j.put');
 l_expected:=l_expected||TO_CLOB('(''answer_turn_id'',p_answer_turn);j.put(''answer_revision_id'',rev);
  IF eid IS NULL THEN j.put_null(''execution_id'');j.put(''evidence_availability'',''LEGACY'');
  ELSE j.put(''execution_id'',eid);j.put(''evidence_availability'',''RECORDED'');END IF;
  j.put(''read_only'',ro);j.put(''current_version'',head);j.put_null(''next_before_version'');n:=0;
  FOR r IN(SELECT * FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn
    AND (p_before_version IS NULL OR version_no<p_before_version) ORDER BY version_no DESC FETCH FIRST 21 ROWS ONLY) LOOP
   n:=n+1;IF n>20 THEN j.put(''next_before_version'',oldest);EXIT;END IF;
   v:=JSON_OBJECT_T();v.put(''version_id'',r.version_id);v.put(''ve');
 l_expected:=l_expected||TO_CLOB('rsion'',r.version_no);v.put(''body'',r.body);
   v.put(''recorded_at'',TO_CHAR(r.recorded_at,''YYYY-MM-DD"T"HH24:MI:SS.FF3TZH:TZM''));v.put(''request_token'',r.request_token);
   rows_json.append(v);oldest:=r.version_no;
  END LOOP;
  j.put(''versions'',rows_json);result:=j.to_clob();kcv_personal_journey.unlock_context(lk);RETURN result;
 EXCEPTION WHEN OTHERS THEN kcv_personal_journey.unlock_context(lk);RAISE;
 END;
 FUNCTION save_reflection(p_session VARCHAR2,p_answer_turn NUMBER,p_expected_version NUMBER,p_body CLOB,p_request_token VARCHAR2) RETURN CLOB IS
  lk PLS_INTEGER;cl PLS_INTEGER;ctx VARCHAR2(40);rev VARCHAR2(40);eid VARCHAR2(40);ro BOOLEAN;head NUMBER;new_id NUMBER;
  r kcv_reflection_versi');
 l_expected:=l_expected||TO_CLOB('ons%ROWTYPE;found BOOLEAN:=FALSE;result CLOB;
 BEGIN
  lk:=kcv_personal_journey.lock_conversation(p_session,TRUE);
  anchor(p_session,p_answer_turn,TRUE,ctx,rev,eid,ro);
  cl:=kcv_personal_journey.lock_context(ctx);
  anchor(p_session,p_answer_turn,TRUE,ctx,rev,eid,ro);
  require(p_expected_version>=0 AND p_expected_version=TRUNC(p_expected_version),''VALIDATION_ERROR: Supply a non-negative version'');
  require(REGEXP_LIKE(p_request_token,''^[A-Za-z0-9_-]{16,40}$'',''c''),''VALIDATION_ERROR: Supply a valid request token'');
  require(p_body IS NOT NULL AND DBMS_LOB.GETLENGTH(p_body)<=4000 AND REGEXP_LIKE(p_body,''[^[:space:]]''),
   ''VALIDATION_ERROR: Write a reflection of 1 to 4000 characters, inclu');
 l_expected:=l_expected||TO_CLOB('ding a non-whitespace character'');
  BEGIN SELECT * INTO r FROM kcv_reflection_versions WHERE session_id=p_session AND request_token=p_request_token;found:=TRUE;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;END;
  IF found THEN require(r.answer_turn_id=p_answer_turn AND r.expected_version=p_expected_version AND DBMS_LOB.COMPARE(r.body,p_body)=0,
   ''REQUEST_TOKEN_REUSED: This request token belongs to a different save'',-20245);END IF;
  SELECT NVL(MAX(version_no),0) INTO head FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn;
  IF found THEN result:=saved(r,head,TRUE);
  ELSE
   require(head=p_expected_version,''STALE_VERSION: A newer reflection is saved; loa');
 l_expected:=l_expected||TO_CLOB('d it before editing'',-20242);
   INSERT INTO kcv_reflection_versions(session_id,answer_turn_id,answer_revision_id,execution_id,version_no,expected_version,body,request_token)
    VALUES(p_session,p_answer_turn,rev,eid,head+1,p_expected_version,p_body,p_request_token) RETURNING version_id INTO new_id;
   SELECT * INTO r FROM kcv_reflection_versions WHERE version_id=new_id;
   result:=saved(r,head+1,FALSE);
  END IF;
  COMMIT; -- Also release the transaction-scoped maintenance admission on replay.
  kcv_personal_journey.unlock_context(cl);kcv_personal_journey.unlock_context(lk);RETURN result;
 EXCEPTION WHEN OTHERS THEN ROLLBACK;kcv_personal_journey.unlock_context(cl);kcv_personal_journey.unlo');
 l_expected:=l_expected||TO_CLOB('ck_context(lk);RAISE;
 END;
END;
');
 check_program('KCV_REFLECTIONS','PACKAGE BODY',l_expected);
