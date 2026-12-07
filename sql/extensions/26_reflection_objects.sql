-- Optional personal interpretations. Accepted versions are append-only through the API.
DECLARE n NUMBER;
BEGIN
 SELECT COUNT(*) INTO n FROM user_tables WHERE table_name='KCV_REFLECTION_VERSIONS';
 IF n=0 THEN EXECUTE IMMEDIATE q'~CREATE TABLE kcv_reflection_versions (
  version_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  session_id VARCHAR2(40) NOT NULL REFERENCES kcv_chat_sessions,
  answer_turn_id NUMBER NOT NULL REFERENCES kcv_chat_turns,
  answer_revision_id VARCHAR2(40) NOT NULL REFERENCES kcv_scenario_revisions,
  execution_id VARCHAR2(40) REFERENCES kcv_response_runs,
  version_no NUMBER NOT NULL,
  expected_version NUMBER NOT NULL,
  body CLOB NOT NULL,
  request_token VARCHAR2(40) NOT NULL,
  recorded_at TIMESTAMP WITH TIME ZONE DEFAULT SYSTIMESTAMP NOT NULL,
  CONSTRAINT kcv_reflection_version_uq UNIQUE(session_id,answer_turn_id,version_no),
  CONSTRAINT kcv_reflection_token_uq UNIQUE(session_id,request_token),
  CONSTRAINT kcv_reflection_version_ck CHECK(version_no=expected_version+1 AND expected_version>=0 AND expected_version=TRUNC(expected_version))
 )~'; END IF;
END;
/
