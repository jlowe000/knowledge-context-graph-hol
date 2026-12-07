"""Verify transport identity and bounded packaging, not native execution."""
import base64
import gzip
import hashlib
import re
from pathlib import Path
import unittest

from scripts import build_database_installers as migrations
from scripts import build_release_sql
from scripts import sql_transport
from tests.test_apex_supporting import decoded_driver_steps


ROOT = Path(__file__).resolve().parents[1]


class WorksheetTransportTests(unittest.TestCase):
    def test_every_actual_route_step_roundtrips_without_order_or_receipt_changes(self):
        manifest = migrations.validate_manifest(ROOT)
        for route in ('fresh', 'upgrade'):
            with self.subTest(route=route):
                steps = build_release_sql.installation_steps(ROOT, manifest, route)
                raw = [sql.strip().encode('utf-8') for _, sql in steps]
                output = migrations.worksheet_bundle([sql for _, sql in steps], '', compressed=True)
                decoded = decoded_driver_steps(output)
                self.assertEqual(decoded[0], sql_transport.TRANSPORT_READINESS_SQL.encode())
                self.assertEqual(decoded[1:], raw)
                self.assertEqual(decoded[-1], migrations.verification_block(
                    ROOT, manifest['migrations']).strip().encode())
                self.assertEqual(len(re.findall(r'^ EXECUTE IMMEDIATE l_step;$', output, re.M)), len(steps))
                self.assertNotIn('CREATE OR REPLACE', output)
                self.assertTrue(output.endswith(' RAISE;\nEND;\n/\n'))
                legacy = migrations.worksheet_bundle([sql for _, sql in steps], '')
                self.assertLess(len(output.encode()), len(legacy.encode()) // 2)

    def test_unicode_quotes_and_large_step_are_lossless_and_deterministic(self):
        sql = "BEGIN DBMS_OUTPUT.PUT_LINE('O''Reilly & \u65e5\u672c\u8a9e \U0001f642'); END;\n" * 5000
        first = migrations.worksheet_bundle([sql], '-- fixture', compressed=True)
        self.assertEqual(first, migrations.worksheet_bundle([sql], '-- fixture', compressed=True))
        self.assertEqual(decoded_driver_steps(first)[1], sql.strip().encode('utf-8'))
        self.assertNotIn('&', first)
        chunks = re.findall(r"l_encoded:=l_encoded\|\|TO_CLOB\('([^']+)'\)", first)
        self.assertTrue(chunks)
        self.assertTrue(all(len(chunk) <= 700 for chunk in chunks))

    def test_size_and_corruption_are_detected_before_altered_payload_acceptance(self):
        for sql in ('', 'x' * (sql_transport.TRANSPORT_MAX_SQL_BYTES + 1)):
            with self.assertRaisesRegex(ValueError, 'bounded transport size'):
                sql_transport.transport_payload(sql)
        output = migrations.worksheet_bundle(['BEGIN NULL; END;'], '', compressed=True)
        original = decoded_driver_steps(output)
        self.assertEqual(len(original), 2)
        corrupted = re.sub(r"(decode_sql\(l_encoded,')[0-9a-f]", r'\g<1>z', output, count=1)
        self.assertNotEqual(len(decoded_driver_steps(corrupted)), len(original))
        mismatch = re.sub(r"(decode_sql\(l_encoded,')[0-9a-f]{64}", r'\g<1>' + '0' * 64,
                          output, count=1)
        with self.assertRaisesRegex(AssertionError, 'pinned checksums differ'):
            decoded_driver_steps(mismatch)
        metadata, encoded = sql_transport.transport_payload('BEGIN NULL; END;')
        zipped = base64.b64decode(encoded, validate=True)
        with self.assertRaises((EOFError, gzip.BadGzipFile)):
            gzip.decompress(zipped[:-4])
        self.assertEqual(metadata['sql_sha256'], hashlib.sha256(b'BEGIN NULL; END;').hexdigest())

    def test_cleanup_preserves_the_original_failure_and_no_next_statement_is_swallowed(self):
        output = migrations.worksheet_bundle([
            "BEGIN RAISE_APPLICATION_ERROR(-20001,'fixture failure'); END;",
            "BEGIN DBMS_OUTPUT.PUT_LINE('must not execute'); END;"], '', compressed=True)
        final_handler = output[output.rindex('EXCEPTION WHEN OTHERS THEN'):]
        # The final exception handler contains only bounded cleanup and rethrow.
        self.assertTrue(final_handler.endswith('NULL;END;\n RAISE;\nEND;\n/\n'))
        self.assertIn('BEGIN free_transport_clob(l_step);EXCEPTION WHEN OTHERS THEN NULL;END;', output)
        self.assertIn('BEGIN free_transport_clob(l_encoded);EXCEPTION WHEN OTHERS THEN NULL;END;', output)
        decoded = decoded_driver_steps(output)
        self.assertIn(b'RAISE_APPLICATION_ERROR', decoded[1])
        self.assertIn(b'must not execute', decoded[2])
        # Actual failure-stop behavior remains a required native test.

    def test_legacy_default_transport_is_unchanged(self):
        self.assertEqual(migrations.worksheet_bundle(['BEGIN NULL; END;'], '-- fixture'),
                         "-- fixture\nDECLARE l_step CLOB;\nBEGIN\n l_step:=TO_CLOB('');\n"
                         " l_step:=l_step||TO_CLOB('BEGIN NULL; END;');\n"
                         ' EXECUTE IMMEDIATE l_step;\nEND;\n/\n')


if __name__ == '__main__':
    unittest.main()
