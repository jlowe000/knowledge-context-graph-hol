-- Generated from immutable local SQL; do not edit this wrapper.
DECLARE
 l_sql CLOB; l_hash VARCHAR2(64); l_phase VARCHAR2(16); l_started BOOLEAN:=FALSE;
 l_lock VARCHAR2(128); l_lock_result PLS_INTEGER; l_error NUMBER;

 l_n NUMBER; l_source CLOB; l_expected CLOB; l_actual CLOB;
 PROCEDURE require(p_ok BOOLEAN,p_message VARCHAR2) IS BEGIN
  IF p_ok IS NULL OR NOT p_ok THEN RAISE_APPLICATION_ERROR(-20301,p_message); END IF;
 END;
 FUNCTION compact(p_text VARCHAR2) RETURN VARCHAR2 IS
  r VARCHAR2(32767):=''; c VARCHAR2(1); quoted BOOLEAN:=FALSE; i PLS_INTEGER:=1;
 BEGIN
  WHILE i<=LENGTH(p_text) LOOP
   c:=SUBSTR(p_text,i,1);
   IF c=CHR(39) THEN
    r:=r||c;
    IF quoted AND SUBSTR(p_text,i+1,1)=CHR(39) THEN r:=r||CHR(39);i:=i+1;
    ELSE quoted:=NOT quoted; END IF;
   ELSIF quoted THEN r:=r||c;
   ELSIF c NOT IN (' ',CHR(9),CHR(10),CHR(13),'"') THEN r:=r||UPPER(c);
   END IF;
   i:=i+1;
  END LOOP;
  RETURN r;
 END;
 PROCEDURE check_program(p_name VARCHAR2,p_type VARCHAR2,p_expected CLOB) IS
  actual CLOB:=TO_CLOB(''); n NUMBER;
 BEGIN
  SELECT COUNT(*) INTO n FROM user_objects WHERE object_name=p_name AND object_type=p_type AND status='VALID';
  require(n=1,'Missing or invalid program: '||p_name||' '||p_type);
  SELECT COUNT(*) INTO n FROM user_errors WHERE name=p_name AND type=p_type AND attribute='ERROR';
  require(n=0,'Compilation errors: '||p_name||' '||p_type);
  FOR r IN (SELECT text FROM user_source WHERE name=p_name AND type=p_type ORDER BY line) LOOP
   IF TRIM(RTRIM(r.text,CHR(13)||CHR(10))) IS NOT NULL AND SUBSTR(LTRIM(r.text),1,2)<>'--' THEN
    actual:=actual||RTRIM(r.text,CHR(13)||CHR(10)||' ')||CHR(10);
   END IF;
  END LOOP;
  require(DBMS_LOB.COMPARE(actual,p_expected)=0,'Installed source differs: '||p_name||' '||p_type);
 END;
 PROCEDURE check_table(p_contract CLOB) IS
  t JSON_OBJECT_T:=JSON_OBJECT_T.parse(p_contract); cols JSON_ARRAY_T; cs JSON_ARRAY_T;
  c JSON_OBJECT_T; name VARCHAR2(128); n NUMBER; actual_type VARCHAR2(128); actual_nullable VARCHAR2(1);
  len NUMBER; prec NUMBER; sc NUMBER; ident VARCHAR2(3); char_semantics VARCHAR2(1); def LONG; d VARCHAR2(32767);
  found BOOLEAN; colnames VARCHAR2(4000); refcols VARCHAR2(4000); reftable VARCHAR2(128); cn VARCHAR2(128);
  wanted_temp VARCHAR2(1); wanted_column VARCHAR2(128); wanted_constraint VARCHAR2(1); meaningful_constraints NUMBER:=0;
 BEGIN
  name:=t.get_string('name');cols:=t.get_array('columns');cs:=t.get_array('constraints');
  wanted_temp:=t.get_string('temporary');
  SELECT COUNT(*) INTO n FROM user_tables WHERE table_name=name
   AND temporary=wanted_temp;
  require(n=1,'Missing or incompatible table: '||name);
  SELECT COUNT(*) INTO n FROM user_tab_columns WHERE table_name=name;
  require(n=cols.get_size,'Column count differs: '||name);
  FOR i IN 0..cols.get_size-1 LOOP
   c:=TREAT(cols.get(i) AS JSON_OBJECT_T);
   wanted_column:=c.get_string('name');
   BEGIN SELECT data_type,nullable,char_length,data_precision,data_scale,identity_column,char_used,data_default
    INTO actual_type,actual_nullable,len,prec,sc,ident,char_semantics,def FROM user_tab_columns
    WHERE table_name=name AND column_name=wanted_column;
   EXCEPTION WHEN NO_DATA_FOUND THEN RAISE_APPLICATION_ERROR(-20301,'Missing column: '||name||'.'||c.get_string('name')); END;
   require(actual_type=c.get_string('type'),'Column type differs: '||name||'.'||c.get_string('name'));
   require(actual_nullable=c.get_string('nullable'),'Column nullability differs: '||name||'.'||c.get_string('name'));
   IF c.has('length') THEN
    require(len=c.get_number('length'),'Column length differs: '||name||'.'||c.get_string('name'));
    require(char_semantics=c.get_string('char_used'),'Column character semantics differ: '||name||'.'||c.get_string('name'));
   END IF;
   IF c.get_string('type')='NUMBER' THEN
    require(NVL(prec,-1)=NVL(c.get_number('precision'),-1) AND NVL(sc,-99)=NVL(c.get_number('scale'),-99),'Number precision differs: '||name||'.'||c.get_string('name'));
   END IF;
   require(ident=c.get_string('identity'),'Column identity differs: '||name||'.'||c.get_string('name'));
   IF ident='NO' THEN d:=def;require(NVL(compact(d),'#NULL#')=NVL(compact(c.get_string('default')),'#NULL#'),'Column default differs: '||name||'.'||c.get_string('name'));END IF;
  END LOOP;
  FOR i IN 0..cs.get_size-1 LOOP
   c:=TREAT(cs.get(i) AS JSON_OBJECT_T);found:=FALSE;wanted_constraint:=c.get_string('type');
   FOR r IN (SELECT constraint_name,constraint_type,search_condition_vc,r_constraint_name
      FROM user_constraints WHERE table_name=name AND status='ENABLED' AND validated='VALIDATED'
      AND deferrable='NOT DEFERRABLE' AND (constraint_type<>'R' OR (delete_rule='NO ACTION' AND r_owner=SYS_CONTEXT('USERENV','CURRENT_USER')))
      AND constraint_type=wanted_constraint) LOOP
    SELECT LISTAGG(column_name,',') WITHIN GROUP(ORDER BY position) INTO colnames
     FROM user_cons_columns WHERE constraint_name=r.constraint_name;
    IF r.constraint_type='C' THEN
     IF compact(r.search_condition_vc)=compact(c.get_string('expression')) THEN found:=TRUE;END IF;
    ELSIF colnames=c.get_string('columns') THEN
     IF r.constraint_type='R' THEN
      SELECT table_name INTO reftable FROM user_constraints WHERE constraint_name=r.r_constraint_name;
      SELECT LISTAGG(column_name,',') WITHIN GROUP(ORDER BY position) INTO refcols
       FROM user_cons_columns WHERE constraint_name=r.r_constraint_name;
      IF reftable=c.get_string('reference_table') AND refcols=c.get_string('reference_columns') THEN found:=TRUE;END IF;
     ELSE found:=TRUE;END IF;
    END IF;
   END LOOP;
   require(found,'Missing or incompatible constraint: '||name||' '||c.to_string());
  END LOOP;
  FOR r IN (SELECT constraint_type,search_condition_vc FROM user_constraints WHERE table_name=name) LOOP
   IF r.constraint_type<>'C' OR NOT REGEXP_LIKE(compact(r.search_condition_vc),'^[A-Z][A-Z0-9_$]*ISNOTNULL$') THEN
    meaningful_constraints:=meaningful_constraints+1;
   END IF;
  END LOOP;
  require(meaningful_constraints=cs.get_size,'Unexpected constraints: '||name);
 END;

BEGIN
 require(SYS_CONTEXT('USERENV','CURRENT_SCHEMA')=SYS_CONTEXT('USERENV','SESSION_USER')
  AND SYS_CONTEXT('USERENV','SESSION_USER') NOT IN ('ADMIN','SYS','SYSTEM'),'Connect as the intended project schema owner');
 DBMS_LOCK.ALLOCATE_UNIQUE('KCV_SCHEMA_'||SYS_CONTEXT('USERENV','CURRENT_SCHEMA'),l_lock);
 l_lock_result:=DBMS_LOCK.REQUEST(l_lock,DBMS_LOCK.X_MODE,0,FALSE);
 require(l_lock_result=0,'Another schema migration is active');
 SELECT COUNT(*) INTO l_n FROM kcv_schema_migrations WHERE migration_id='2.3.0-reflection-002-kcv_reflections-package' AND payload_sha256='c087fd18905861511a9439e8324fc7f548c666c56386b0184763472647cb9f2d' AND phase='COMPLETE';
 require(l_n=1,'Required prior migration is incomplete: 2.3.0-reflection-002-kcv_reflections-package');

 BEGIN SELECT payload_sha256,phase INTO l_hash,l_phase FROM kcv_schema_migrations WHERE migration_id='2.3.0-reflection-003-kcv_reflections-package-body';
 EXCEPTION WHEN NO_DATA_FOUND THEN l_phase:=NULL; END;
 IF l_phase IS NOT NULL THEN
  require(l_hash='13fbdd21ed69e88517ef6d55e3823d4d4548c85f34d03f678c3673eeeb18b6f7','Migration payload/verification changed: 2.3.0-reflection-003-kcv_reflections-package-body');
  require(l_phase='COMPLETE','Incomplete migration requires verified recovery: 2.3.0-reflection-003-kcv_reflections-package-body');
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
 ELSE
  INSERT INTO kcv_schema_migrations(migration_id,payload_sha256,product_version,phase)
   VALUES('2.3.0-reflection-003-kcv_reflections-package-body','13fbdd21ed69e88517ef6d55e3823d4d4548c85f34d03f678c3673eeeb18b6f7','2.3.0','RUNNING');
  COMMIT;l_started:=TRUE;
 l_sql:=TO_CLOB('');
 l_sql:=l_sql||TO_CLOB('CREATE OR REPLACE PACKAGE BODY kcv_reflections AS
 PROCEDURE require(p_ok BOOLEAN,p_message VARCHAR2,p_code NUMBER DEFAULT -20244) IS BEGIN
  IF p_ok IS NULL OR NOT p_ok THEN RAISE_APPLICATION_ERROR(p_code,p_message);END IF;
 END;
 PROCEDURE unavailable IS BEGIN RAISE_APPLICATION_ERROR(-20241,''CONTEXT_UNAVAILABLE: Saved conversation or answer is unavailable'');END;
 PROCEDURE anchor(p_session VARCHAR2,p_answer_turn NUMBER,p_write BOOLEAN,
   p_context OUT VARCHAR2,p_revision OUT VARCHAR2,p_execution OUT VARCHAR2,p_read_only OUT BOOLEAN) IS
  life VARCHAR2(16);run_rev VARCHAR2(40);first_row kcv_reflection_versions%ROWTYPE;
 BEGIN
  kcv_access.assert_session(p_session,p_write);
  require(p_answ');
 l_sql:=l_sql||TO_CLOB('er_turn>0 AND p_answer_turn=TRUNC(p_answer_turn),''VALIDATION_ERROR: Supply a saved answer identity'');
  SELECT s.personal_context_id,t.revision_id,c.lifecycle INTO p_context,p_revision,life
   FROM kcv_chat_sessions s JOIN kcv_chat_turns t ON t.session_id=s.session_id
   JOIN kcv_personal_contexts c ON c.context_id=s.personal_context_id
   JOIN kcv_scenario_revisions r ON r.revision_id=t.revision_id AND r.context_id=c.context_id
   WHERE s.session_id=p_session AND t.turn_id=p_answer_turn AND t.role=''assistant'';
  kcv_access.assert_context(p_context);p_read_only:=life=''ARCHIVED'';
  IF p_write THEN require(NOT p_read_only,''CONTEXT_ARCHIVED: Restore this context before editing'',-20243);END IF;
');
 l_sql:=l_sql||TO_CLOB('  BEGIN SELECT execution_id,revision_id INTO p_execution,run_rev FROM kcv_response_runs
   WHERE session_id=p_session AND assistant_turn_id=p_answer_turn;
   IF run_rev<>p_revision THEN unavailable;END IF;
  EXCEPTION WHEN NO_DATA_FOUND THEN p_execution:=NULL;END;
  BEGIN SELECT * INTO first_row FROM kcv_reflection_versions
   WHERE session_id=p_session AND answer_turn_id=p_answer_turn AND version_no=1;
   IF first_row.answer_revision_id<>p_revision OR NVL(first_row.execution_id,''-'')<>NVL(p_execution,''-'') THEN unavailable;END IF;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;END;
 EXCEPTION WHEN NO_DATA_FOUND OR TOO_MANY_ROWS THEN unavailable;
 END;
 FUNCTION saved(p_row kcv_reflection_versions%R');
 l_sql:=l_sql||TO_CLOB('OWTYPE,p_current NUMBER,p_replayed BOOLEAN) RETURN CLOB IS j JSON_OBJECT_T:=JSON_OBJECT_T();BEGIN
  j.put(''session_id'',p_row.session_id);j.put(''answer_turn_id'',p_row.answer_turn_id);j.put(''version_id'',p_row.version_id);
  j.put(''version'',p_row.version_no);j.put(''recorded_at'',TO_CHAR(p_row.recorded_at,''YYYY-MM-DD"T"HH24:MI:SS.FF3TZH:TZM''));
  j.put(''replayed'',p_replayed);j.put(''current_version'',p_current);RETURN j.to_clob();
 END;
 FUNCTION history(p_session VARCHAR2,p_answer_turn NUMBER,p_before_version NUMBER DEFAULT NULL) RETURN CLOB IS
  lk PLS_INTEGER;ctx VARCHAR2(40);rev VARCHAR2(40);eid VARCHAR2(40);ro BOOLEAN;n NUMBER;head NUMBER;oldest NUMBER;
  j JSON_OBJECT_T:=JSON_OBJECT_T();v JSO');
 l_sql:=l_sql||TO_CLOB('N_OBJECT_T;rows_json JSON_ARRAY_T:=JSON_ARRAY_T();result CLOB;
 BEGIN
  lk:=kcv_personal_journey.lock_conversation(p_session,FALSE);
  anchor(p_session,p_answer_turn,FALSE,ctx,rev,eid,ro);
  IF p_before_version IS NOT NULL THEN
   require(p_before_version>0 AND p_before_version=TRUNC(p_before_version),''VALIDATION_ERROR: Supply a valid history cursor'');
   SELECT COUNT(*) INTO n FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn AND version_no=p_before_version;
   IF n<>1 THEN unavailable;END IF;
  END IF;
  SELECT NVL(MAX(version_no),0) INTO head FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn;
  j.put(''session_id');
 l_sql:=l_sql||TO_CLOB(''',p_session);j.put(''answer_turn_id'',p_answer_turn);j.put(''answer_revision_id'',rev);
  IF eid IS NULL THEN j.put_null(''execution_id'');j.put(''evidence_availability'',''LEGACY'');
  ELSE j.put(''execution_id'',eid);j.put(''evidence_availability'',''RECORDED'');END IF;
  j.put(''read_only'',ro);j.put(''current_version'',head);j.put_null(''next_before_version'');n:=0;
  FOR r IN(SELECT * FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn
    AND (p_before_version IS NULL OR version_no<p_before_version) ORDER BY version_no DESC FETCH FIRST 21 ROWS ONLY) LOOP
   n:=n+1;IF n>20 THEN j.put(''next_before_version'',oldest);EXIT;END IF;
   v:=JSON_OBJECT_T();v.put(''version_id'',r.ver');
 l_sql:=l_sql||TO_CLOB('sion_id);v.put(''version'',r.version_no);v.put(''body'',r.body);
   v.put(''recorded_at'',TO_CHAR(r.recorded_at,''YYYY-MM-DD"T"HH24:MI:SS.FF3TZH:TZM''));v.put(''request_token'',r.request_token);
   rows_json.append(v);oldest:=r.version_no;
  END LOOP;
  j.put(''versions'',rows_json);result:=j.to_clob();kcv_personal_journey.unlock_context(lk);RETURN result;
 EXCEPTION WHEN OTHERS THEN kcv_personal_journey.unlock_context(lk);RAISE;
 END;
 FUNCTION save_reflection(p_session VARCHAR2,p_answer_turn NUMBER,p_expected_version NUMBER,p_body CLOB,p_request_token VARCHAR2) RETURN CLOB IS
  lk PLS_INTEGER;cl PLS_INTEGER;ctx VARCHAR2(40);rev VARCHAR2(40);eid VARCHAR2(40);ro BOOLEAN;head NUMBER;new_id NUMBER;
  r kc');
 l_sql:=l_sql||TO_CLOB('v_reflection_versions%ROWTYPE;found BOOLEAN:=FALSE;result CLOB;
 BEGIN
  lk:=kcv_personal_journey.lock_conversation(p_session,TRUE);
  anchor(p_session,p_answer_turn,TRUE,ctx,rev,eid,ro);
  cl:=kcv_personal_journey.lock_context(ctx);
  anchor(p_session,p_answer_turn,TRUE,ctx,rev,eid,ro);
  require(p_expected_version>=0 AND p_expected_version=TRUNC(p_expected_version),''VALIDATION_ERROR: Supply a non-negative version'');
  require(REGEXP_LIKE(p_request_token,''^[A-Za-z0-9_-]{16,40}$'',''c''),''VALIDATION_ERROR: Supply a valid request token'');
  require(p_body IS NOT NULL AND DBMS_LOB.GETLENGTH(p_body)<=4000 AND REGEXP_LIKE(p_body,''[^[:space:]]''),
   ''VALIDATION_ERROR: Write a reflection of 1 to 4000');
 l_sql:=l_sql||TO_CLOB(' characters, including a non-whitespace character'');
  BEGIN SELECT * INTO r FROM kcv_reflection_versions WHERE session_id=p_session AND request_token=p_request_token;found:=TRUE;
  EXCEPTION WHEN NO_DATA_FOUND THEN NULL;END;
  IF found THEN require(r.answer_turn_id=p_answer_turn AND r.expected_version=p_expected_version AND DBMS_LOB.COMPARE(r.body,p_body)=0,
   ''REQUEST_TOKEN_REUSED: This request token belongs to a different save'',-20245);END IF;
  SELECT NVL(MAX(version_no),0) INTO head FROM kcv_reflection_versions WHERE session_id=p_session AND answer_turn_id=p_answer_turn;
  IF found THEN result:=saved(r,head,TRUE);
  ELSE
   require(head=p_expected_version,''STALE_VERSION: A newer reflec');
 l_sql:=l_sql||TO_CLOB('tion is saved; load it before editing'',-20242);
   INSERT INTO kcv_reflection_versions(session_id,answer_turn_id,answer_revision_id,execution_id,version_no,expected_version,body,request_token)
    VALUES(p_session,p_answer_turn,rev,eid,head+1,p_expected_version,p_body,p_request_token) RETURNING version_id INTO new_id;
   SELECT * INTO r FROM kcv_reflection_versions WHERE version_id=new_id;
   result:=saved(r,head+1,FALSE);
  END IF;
  COMMIT; -- Also release the transaction-scoped maintenance admission on replay.
  kcv_personal_journey.unlock_context(cl);kcv_personal_journey.unlock_context(lk);RETURN result;
 EXCEPTION WHEN OTHERS THEN ROLLBACK;kcv_personal_journey.unlock_context(cl);kcv_per');
 l_sql:=l_sql||TO_CLOB('sonal_journey.unlock_context(lk);RAISE;
 END;
END;');
  EXECUTE IMMEDIATE l_sql;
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
  UPDATE kcv_schema_migrations SET phase='COMPLETE',completed_at=SYSTIMESTAMP,error_code=NULL WHERE migration_id='2.3.0-reflection-003-kcv_reflections-package-body';
  COMMIT;
 END IF;
 l_lock_result:=DBMS_LOCK.RELEASE(l_lock);
EXCEPTION WHEN OTHERS THEN
 l_error:=SQLCODE;ROLLBACK;
 IF l_started THEN UPDATE kcv_schema_migrations SET phase='FAILED',error_code=l_error WHERE migration_id='2.3.0-reflection-003-kcv_reflections-package-body';COMMIT;END IF;
 IF l_lock IS NOT NULL AND l_lock_result=0 THEN l_lock_result:=DBMS_LOCK.RELEASE(l_lock);END IF;
 RAISE;
END;
