"""Offline setup boundaries and capture invariants; no real credentials/network."""
from copy import deepcopy
import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "integration-test/selenium_runner"))
import contracts
import setup_journal as setup
import setup_host
from setup_fixture import FakeApex, ACCOUNTS

spec = importlib.util.spec_from_file_location("setup_launcher", REPO / "scripts/run_selenium.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
TOKEN = "c" * 32
TARGET = {"app_url": "https://example.invalid/my-contexts", "expected_app_id": "123"}
SENTINEL = "PRIVATE_SETUP_SENTINEL"


def capture_example():
    capture = setup.new_capture(TOKEN)
    ledger = setup.Ledger(capture)
    contexts = {"service": "C1", "options": "C2", "foreign": "C3"}
    sessions = {"populated": "S1", "empty": "S2", "other_owned": "S3", "foreign": "S4"}
    next_id = 100
    for role, action in setup.OPERATION_SEQUENCE:
        operation = ledger.begin(role, action)
        context_key = {"populated": "service", "empty": "service", "other_owned": "options", "foreign": "foreign"}[role]
        if action in {"create", "activate"}:
            ids = [contexts[context_key]]
            capture["contexts"][context_key] = ids[0]
        elif action == "start":
            ids = [sessions[role]]
            capture["conversations"][role] = ids[0]
        else:
            ids = [next_id + i for i in range(2 if action == "ask" else 1)]
            next_id += len(ids)
        ledger.confirm(operation, ids)
    capture["state"] = "complete"
    planned = setup.titles(TOKEN)
    fixtures = {}
    for role in setup.ROLES:
        key = {"populated": "service", "empty": "service", "other_owned": "options", "foreign": "foreign"}[role]
        fixtures[role] = {"context_title": planned[key], "conversation_id": sessions[role]}
        asks = [op for op in capture["operations"] if op["role"] == role and op["action"] == "ask"]
        if asks:
            fixtures[role]["answer_id"] = asks[-1]["ids"][-1]
    fixtures["populated"].update(turn_count=22, note_count=21, answer_revision="R1", answer_marker="Saved synthetic answer", note_marker="Synthetic regression note")
    return capture, fixtures


def envelope(capture, fixtures, failed=False):
    results = [{"case": key, "status": "passed", "code": "OK"} for key in sorted(launcher.EXPECTED_CASES["setup-journal"])]
    if failed:
        results = [{"case": "runner", "status": "failed", "code": "SETUP_MUTATION_UNKNOWN"}]
    return json.dumps({"receipt": {"mode": "setup-journal", "results": results,
                                 "versions": {"selenium": "4.0", "chromium": "1.0", "chromedriver": "1.0"}},
                       "capture": capture, "fixtures": fixtures})


class CaptureTests(unittest.TestCase):
    def test_recipe_fixed_bounded_and_titles_derive_from_scenario(self):
        data = setup.recipe()
        self.assertEqual(len(data["questions"]), 11)
        self.assertEqual(data["note_count"], 21)
        self.assertIn("Booking", setup.titles(TOKEN)["service"])
        self.assertIn(TOKEN, setup.titles(TOKEN)["foreign"])
        self.assertEqual(len(set(setup.titles(TOKEN).values())), 3)

    def test_complete_capture_binds_every_map_and_role_to_operations(self):
        capture, fixtures = capture_example()
        setup.validate_capture(capture, TOKEN, complete=True)
        contracts.validate_config({"target": TARGET, "fixtures": fixtures})
        self.assertEqual(len(capture["operations"]), 44)
        for change in (
            lambda c: c["conversations"].update(populated="S999"),
            lambda c: c["contexts"].update(service="C999"),
            lambda c: c["operations"][1].update(ids=["C999"]),
            lambda c: c["operations"][3].update(role="foreign"),
            lambda c: c["operations"].reverse(),
            lambda c: c["operations"][3].update(ids=[102, 101]),
            lambda c: c.update(run_token="d" * 32),
            lambda c: c.update(private=SENTINEL),
            lambda c: c.update(state="not_started"),
        ):
            changed = deepcopy(capture)
            change(changed)
            with self.assertRaisesRegex(contracts.SafeError, "SETUP_CAPTURE_INVALID"):
                setup.validate_capture(changed, TOKEN, complete=True)

    def test_only_canonical_partial_prefix_or_final_unknown_allowed(self):
        capture = setup.new_capture(TOKEN)
        setup.validate_capture(capture, TOKEN)
        ledger = setup.Ledger(capture)
        operation = ledger.begin("populated", "create")
        setup.validate_capture(capture, TOKEN)
        capture["contexts"]["service"] = "C1"
        ledger.confirm(operation, ["C1"])
        setup.validate_capture(capture, TOKEN)
        ledger.begin("populated", "activate")
        setup.validate_capture(capture, TOKEN)
        ledger.begin("populated", "start")
        with self.assertRaises(contracts.SafeError):
            setup.validate_capture(capture, TOKEN)

    def test_json_and_fenced_answer_markers_use_visible_leaf(self):
        text = "A saved useful booking-service explanation."
        for body in (json.dumps({"answer": text}), "```json\n" + json.dumps({"answer": {"summary": text}}) + "\n```", text):
            self.assertEqual(setup.marker(body), text)
        self.assertEqual(setup.marker(json.dumps({"citations": [SENTINEL], "graph_paths": [SENTINEL], "answer": text})), text)
        for body in (json.dumps({"answer": "Saved  synthetic\n booking explanation"}),
                     json.dumps(["Saved  synthetic booking explanation"])):
            self.assertEqual(setup.marker(body), "Saved synthetic booking explanation")
        with self.assertRaises(contracts.SafeError):
            setup.marker(json.dumps("A scalar string is not a supported rendered answer shape"))

    def test_asset_origin_requires_no_userinfo_exact_port(self):
        canonical = setup.asset_origin("https://example.invalid/files/explorer.js")
        self.assertEqual(canonical, setup.asset_origin("https://EXAMPLE.invalid:443/files/explorer.js"))
        self.assertNotEqual(canonical, setup.asset_origin("https://example.invalid:0/files/explorer.js"))
        for url in ("https://@example.invalid/files/explorer.js", "https://example.invalid/files/explorer.js?session=x", "https://example.invalid/files/explorer.js#fragment"):
            with self.assertRaises(contracts.SafeError):
                setup.asset_origin(url)

    def test_native_identity_checks_frame_origin_and_current_principal(self):
        class Driver:
            principal = "SYNTHETIC-A"
            frame_matches = True
            def execute_script(self, script, *_args):
                if "location.origin" in script:
                    return self.frame_matches
                return "123" if "APP_ID" in script else self.principal
        class Runtime:
            same_origin = staticmethod(lambda *_args: None)
        driver = Driver()
        app = setup.NativeApp(driver, TARGET, Runtime)
        app.expected_user = "synthetic-a"
        app.identity()
        driver.principal = "synthetic-b"
        with self.assertRaisesRegex(contracts.SafeError, "SETUP_IDENTITY_MISMATCH"):
            app.identity()
        driver.principal = "synthetic-a"
        driver.frame_matches = False
        with self.assertRaisesRegex(contracts.SafeError, "SETUP_IDENTITY_MISMATCH"):
            app.identity()

    def test_target_and_stream_are_strict_and_private(self):
        encoded = json.dumps(setup.setup_input(TARGET, TOKEN)).encode()
        self.assertEqual(setup.load_setup_stream(io.BytesIO(encoded))["run_token"], TOKEN)
        for raw in (encoded[:-1] + b',"private":"x"}', encoded.replace(b'"run_token":', b'"run_token":"x","run_token":'), b"x" * (setup.MAX_SETUP_BYTES + 1)):
            with self.assertRaises(contracts.SafeError):
                setup.load_setup_stream(io.BytesIO(raw))
        bad = {**TARGET, "password": SENTINEL}
        with self.assertRaisesRegex(contracts.SafeError, "SETUP_TARGET_INVALID"):
            setup.validate_target(bad)

    def test_create_requires_retained_login_and_stops_before_write_on_navigation_failure(self):
        class Driver:
            def get(self, _url):
                raise AssertionError("Create must use the authenticated navigation object")
        class Runtime:
            same_origin = staticmethod(lambda *_args: None)
        app = setup.NativeApp(Driver(), TARGET, Runtime)
        ledger = setup.Ledger(setup.new_capture(TOKEN))
        with self.assertRaisesRegex(contracts.SafeError, "LOGIN_FAILED"):
            app.create({}, "Synthetic context", "populated", ledger, "service")
        class Library:
            def open(self, driver, target):
                raise contracts.SafeError("LOGIN_FAILED")
        app.library = Library()
        with self.assertRaisesRegex(contracts.SafeError, "LOGIN_FAILED"):
            app.create({}, "Synthetic context", "populated", ledger, "service")
        self.assertEqual(ledger.capture["state"], "not_started")
        self.assertEqual(ledger.capture["operations"], [])

    def test_row_pages_reject_repeats_and_noninteger_ids(self):
        for rows in ([{"turn_id": True}], [{"turn_id": 1}, {"turn_id": 1}], None, {}, [{"turn_id": 1}] * 21):
            with self.assertRaises(contracts.SafeError):
                setup.row_ids(rows, "turn_id")
        class Repeated:
            def call(self, *_args):
                return {"turns": [{"turn_id": i} for i in range(1, 21)]}
        with self.assertRaisesRegex(contracts.SafeError, "SETUP_RECORD_MISMATCH"):
            setup.read_pages(Repeated(), "S1", "history", "turn_id")

    def test_saved_api_mismatch_stops_capture(self):
        backend = FakeApex()
        backend.contexts["C1"] = {"owner": "user_a", "revision": "R1", "fields": {"title": "Title", "question": "q", "objective": "o"}}
        backend.sessions["S1"] = {"owner": "user_a", "context": "C1", "turns": [], "notes": []}
        class Adapter:
            def call(self, action, sid, text="", mode="", next_step="", token=""):
                result = backend.callback("user_a", {"x01": action, "x02": sid, "x03": str(text), "x04": mode, "x05": next_step, "x06": token})
                if action == "history":
                    result["turns"] = []
                return result
        with self.assertRaisesRegex(contracts.SafeError, "SETUP_RECORD_MISMATCH"):
            setup.populate(Adapter(), "S1", "C1", "R1", "Title", "other_owned", ["Synthetic question"], [], setup.Ledger(setup.new_capture(TOKEN)))
        self.assertEqual(backend.ask_count, 1)

    def test_empty_state_requires_explicit_lists_before_any_ask(self):
        # Isolate the native start boundary with a minimal driver, never bypass its
        # actual state checks or write-order logic.
        class Driver:
            current_url = "https://example.invalid/overview"
            def get(self, _url):
                pass
        class Runtime:
            same_origin = staticmethod(lambda *_a: None)
            wait = staticmethod(lambda *_a: True)
        for missing in (None, False, "", {}, [1]):
            app = setup.NativeApp(Driver(), TARGET, Runtime)
            app.overviews["C1"] = "https://example.invalid/overview"
            app.identity = lambda: None
            app.button = lambda *_a: None
            app.value = lambda name: "C1" if name == "P13_CONTEXT_ID" else "S1"
            app.call = lambda *_a: {"state": {"scenario_session": "S1", "personal_context_id": "C1", "context_revision": "R1", "latest_revision": "R1", "operation_pending": False, "model_reset_pending": False, "read_only": False}, "personal": {"title": "Title"}, "turns": missing, "observations": []}
            with self.assertRaisesRegex(contracts.SafeError, "SETUP_BASELINE_NOT_EMPTY"):
                app.start("C1", "R1", "Title", "populated", setup.Ledger(setup.new_capture(TOKEN)))


class OutputTests(unittest.TestCase):
    def make_output(self, directory):
        target = directory / "target.json"
        target.write_text(json.dumps(TARGET), encoding="utf-8")
        output = setup_host.SetupOutput(directory / "fixtures.json", target, None, REPO)
        output.run_token = TOKEN
        return output

    def test_success_atomically_publishes_valid_fixture_and_private_sidecars(self):
        with tempfile.TemporaryDirectory() as temp:
            output = self.make_output(Path(temp))
            output.reserve()
            capture, fixtures = capture_example()
            result = output.consume(envelope(capture, fixtures), 0, TARGET, launcher.parse_receipt)
            self.assertEqual(json.loads(output.path.read_text()), fixtures)
            self.assertEqual(result["setup"]["manifest_sha256"], hashlib.sha256(output.path.read_bytes()).hexdigest())
            self.assertNotIn("S1", json.dumps(result))
            self.assertNotIn("Booking", json.dumps(result))
            self.assertEqual(json.loads(output.sidecar.read_text())["state"], "unknown")
            self.assertEqual(json.loads(output.result.read_text())["capture"]["state"], "complete")

    def test_output_and_sidecar_collisions_rejected_before_setup(self):
        for suffix in ("", ".setup.json", ".capture.json"):
            with tempfile.TemporaryDirectory() as temp:
                directory = Path(temp)
                target = directory / "target.json"
                target.write_text("{}")
                original = directory / ("fixtures.json" + suffix)
                original.write_text(SENTINEL)
                with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_EXISTS"):
                    setup_host.SetupOutput(directory / "fixtures.json", target, None, REPO)
                self.assertEqual(original.read_text(), SENTINEL)

    def test_publication_race_never_overwrites_winner(self):
        with tempfile.TemporaryDirectory() as temp:
            output = self.make_output(Path(temp))
            output.reserve()
            output.path.write_text(SENTINEL)
            with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_EXISTS"):
                output.consume(envelope(*capture_example()), 0, TARGET, launcher.parse_receipt)
            self.assertEqual(output.path.read_text(), SENTINEL)
            self.assertTrue(output.result.exists())
            self.assertFalse(list(Path(temp).glob(".kce-setup-*")))

    def test_partial_capture_preserved_without_ready_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            output = self.make_output(Path(temp))
            output.reserve()
            capture = setup.new_capture(TOKEN)
            setup.Ledger(capture).begin("populated", "create")
            result = output.consume(envelope(capture, None, failed=True), 1, TARGET, launcher.parse_receipt)
            self.assertEqual(result["setup"]["state"], "unknown")
            self.assertFalse(output.path.exists())
            self.assertTrue(output.result.exists())

    def test_malicious_capture_never_published_or_echoed(self):
        capture, fixtures = capture_example()
        mutations = [lambda d: d.update(private=SENTINEL), lambda d: d["capture"].update(private=SENTINEL),
                     lambda d: d["fixtures"]["empty"].update(conversation_id="WRONG"),
                     lambda d: d["receipt"]["results"].append({"case": SENTINEL, "status": "passed", "code": "OK"}),
                     lambda d: d.update(fixtures=None)]
        for mutate in mutations:
            with tempfile.TemporaryDirectory() as temp:
                output = self.make_output(Path(temp))
                output.reserve()
                data = json.loads(envelope(capture, fixtures))
                mutate(data)
                with self.assertRaises(contracts.SafeError) as caught:
                    output.consume(json.dumps(data), 0, TARGET, launcher.parse_receipt)
                self.assertNotIn(SENTINEL, str(caught.exception))
                self.assertFalse(output.path.exists())

    def test_input_alias_and_checkouts_forbidden(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "target.json"
            target.write_text("{}")
            with self.assertRaisesRegex(contracts.SafeError, "OUTPUT_OVERWRITES_CONFIG"):
                setup_host.SetupOutput(target, target, None, REPO)
        with self.assertRaisesRegex(contracts.SafeError, "OUTPUT_INSIDE_CHECKOUT"):
            setup_host.safe_path(REPO / "fixtures.json", REPO)
        with self.assertRaisesRegex(contracts.SafeError, "OUTPUT_INSIDE_CHECKOUT"):
            setup_host.safe_path(REPO.parent / "knowledge-context-graph-hol-release" / "fixtures.json", REPO)

    def test_link_destination_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "target"
            target.write_text(SENTINEL)
            link = Path(temp) / "link"
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("Host does not permit symlink creation")
            with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_LINK"):
                setup_host.safe_path(link, REPO)

    def test_parent_replaced_by_new_directory_rejected_before_publication(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            selected, moved = root / "selected", root / "moved"
            selected.mkdir()
            output = self.make_output(selected)
            output.reserve()
            selected.rename(moved)
            selected.mkdir()
            with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_PARENT_CHANGED"):
                output.consume(envelope(*capture_example()), 0, TARGET, launcher.parse_receipt)
            self.assertFalse((selected / "fixtures.json").exists())
            self.assertFalse((selected / "fixtures.json.capture.json").exists())
            self.assertTrue((moved / "fixtures.json.setup.json").exists())

    @unittest.skipUnless(sys.platform == "win32", "Windows junction-specific guard")
    def test_windows_junction_guard_without_newer_path_method(self):
        import _winapi
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            original, link = root / "original", root / "link"
            original.mkdir()
            _winapi.CreateJunction(str(original), str(link))
            try:
                # Simulate the missing Python 3.12+ convenience method while using
                # an actual NTFS junction and the older supported lstat metadata.
                with patch.object(Path, "is_junction", None, create=True):
                    self.assertIsNone(getattr(link, "is_junction", None))
                    self.assertEqual(setup_host.safe_path(original / "fixtures.json", REPO), original / "fixtures.json")
                    with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_LINK"):
                        setup_host.safe_path(link / "fixtures.json", REPO)
                    target = root / "target.json"
                    target.write_text("{}")
                    with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_LINK"):
                        setup_host.SetupOutput(link / "fixtures.json", target, None, REPO)
            finally:
                self.assertTrue(link.is_junction())
                self.assertEqual(link.absolute().parent, root.resolve())
                os.rmdir(link)  # Remove only this owned junction, not its target.

    @unittest.skipUnless(sys.platform == "win32", "Windows junction-specific guard")
    def test_parent_replaced_by_windows_junction_rejected(self):
        import _winapi
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            selected, moved, redirected = (root / n for n in ("selected", "moved", "redirected"))
            selected.mkdir()
            redirected.mkdir()
            output = self.make_output(selected)
            output.reserve()
            selected.rename(moved)
            _winapi.CreateJunction(str(redirected), str(selected))
            try:
                with self.assertRaisesRegex(contracts.SafeError, "SETUP_OUTPUT_LINK"):
                    output.consume(envelope(*capture_example()), 0, TARGET, launcher.parse_receipt)
                self.assertFalse((redirected / "fixtures.json").exists())
                self.assertFalse((redirected / "fixtures.json.capture.json").exists())
                self.assertTrue((moved / "fixtures.json.setup.json").exists())
            finally:
                # Only remove this owned junction entry, never its target.
                self.assertTrue(selected.is_junction())
                self.assertEqual(selected.absolute().parent, root.resolve())
                os.rmdir(selected)

    def test_setup_arguments_keep_private_inputs_out_of_argv(self):
        args = launcher.container_arguments("setup-journal", "unique")
        self.assertIn("--network=private", args)
        self.assertIn("--timeout=3600", args)
        self.assertIn("-i", args)
        self.assertEqual(sum(x == "--secret" for x in args), 2)
        self.assertFalse(any("--volume" in x or "--env" in x for x in args))
        for mode in ("self-test", "validate-secrets"):
            self.assertIn("--network=none", launcher.container_arguments(mode, "unique"))

    def test_setup_missing_output_and_existing_output_never_call_podman(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            target = directory / "target.json"
            target.write_text(json.dumps(TARGET))
            with patch.object(launcher, "command") as called, contextlib.redirect_stdout(io.StringIO()) as output:
                code = launcher.main(["setup-journal", "--target-config", str(target)])
            self.assertEqual(code, 1)
            called.assert_not_called()
            self.assertIn("FIXTURES_OUTPUT_REQUIRED", output.getvalue())

    def test_interrupted_container_keeps_unknown_reservation_without_private_stdout(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            output = self.make_output(directory)
            with patch.object(launcher, "input_hashes", return_value={}), patch.object(launcher, "image_identity", return_value="a" * 64), \
                 patch.object(launcher, "check_secret_drivers"), patch.object(launcher, "command", side_effect=contracts.SafeError("PODMAN_COMMAND_FAILED")):
                with self.assertRaisesRegex(contracts.SafeError, "PODMAN_COMMAND_FAILED"):
                    launcher.run_container(["podman"], "setup-journal", TARGET, output)
            self.assertTrue(output.sidecar.exists())
            self.assertFalse(output.path.exists())
            self.assertFalse(output.result.exists())
            self.assertEqual(json.loads(output.sidecar.read_text())["state"], "unknown")

    def test_read_only_modes_reject_setup_capture_envelope(self):
        capture, fixtures = capture_example()
        with self.assertRaisesRegex(contracts.SafeError, "RUNNER_OUTPUT_INVALID"):
            launcher.parse_receipt(envelope(capture, fixtures), "live-journal", 0)


if __name__ == "__main__":
    unittest.main()
