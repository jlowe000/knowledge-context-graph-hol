l_expected:=TO_CLOB('');
 l_expected:=l_expected||TO_CLOB('PACKAGE kcv_reflections AUTHID DEFINER AS
 FUNCTION history(p_session VARCHAR2,p_answer_turn NUMBER,p_before_version NUMBER DEFAULT NULL) RETURN CLOB;
 FUNCTION save_reflection(p_session VARCHAR2,p_answer_turn NUMBER,p_expected_version NUMBER,p_body CLOB,p_request_token VARCHAR2) RETURN CLOB;
END;
');
 check_program('KCV_REFLECTIONS','PACKAGE',l_expected);
