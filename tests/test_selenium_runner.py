"""Offline boundary tests. No Podman engine, real secrets or network required."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "integration-test/selenium_runner"))
import contracts
import runner

spec = importlib.util.spec_from_file_location("selenium_launcher", REPO / "scripts/run_selenium.py")
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)

SENTINEL = "PRIVATE_SENTINEL_83d01"


def valid_secrets():
    return {
        "user_a": {"username": "synthetic-a", "password": "  päss phrase Ω  "},
        "user_b": {"username": "synthetic-b", "password": "synthetic-only"},
    }


def valid_config():
    return {
        "target": {"app_url": "https://example.invalid/ords/r/test/journal/my-contexts", "expected_app_id": "123"},
        "fixtures": {
            "populated": {"context_title": "Synthetic populated", "conversation_id": "A1", "turn_count": 40,
                          "note_count": 21, "answer_id": 40, "answer_revision": "REV-OLD", "answer_marker": "Saved synthetic answer", "note_marker": "Synthetic note"},
            "empty": {"context_title": "Synthetic empty", "conversation_id": "A2"},
            "other_owned": {"context_title": "Synthetic other", "conversation_id": "A3", "answer_id": 60},
            "foreign": {"context_title": "Synthetic foreign", "conversation_id": "B1", "answer_id": 80},
        },
    }


class SecretContractTests(unittest.TestCase):
    def test_valid_credentials_preserve_unicode_and_spaces(self):
        data = valid_secrets()
        self.assertEqual(contracts.validate(data)["user_a"]["password"], "  päss phrase Ω  ")

    def test_load_only_two_json_files_with_exact_fixed_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            data = valid_secrets()
            for role, name in contracts.SECRET_NAMES.items():
                (directory / name).write_text(json.dumps(data[role]), encoding="utf-8")
            for name in ("kce_apex_target", "kce_apex_journal_fixtures"):
                (directory / name).write_text(SENTINEL, encoding="utf-8")
            self.assertEqual(contracts.load_secrets(directory), data)

    def test_bad_json_and_sizes_and_missing_file_do_not_disclose(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "synthetic"
            for payload in (b"", b"{\"password\":\"" + SENTINEL.encode(), b"{\"a\":1,\"a\":2}", b"\xff", b"x" * 65537):
                path.write_bytes(payload)
                with self.assertRaises(contracts.SafeError) as raised:
                    contracts.load_json(path)
                self.assertNotIn(SENTINEL, str(raised.exception))
            with self.assertRaisesRegex(contracts.SafeError, "SECRET_UNREADABLE"):
                contracts.load_json(Path(temporary) / "absent")

    def test_unknown_fields_and_wrong_types_fail(self):
        mutations = [
            lambda d: d.update(unexpected=SENTINEL),
            lambda d: d["user_a"].update(token=SENTINEL),
            lambda d: d["user_a"].update(password="secret\nline"),
            lambda d: d.update(target=valid_config()["target"]),
        ]
        for mutate in mutations:
            data = valid_secrets()
            mutate(data)
            with self.assertRaises(contracts.SafeError) as raised:
                contracts.validate(data)
            self.assertNotIn(SENTINEL, str(raised.exception))

    def test_targets_reject_session_values_credentials_and_non_https(self):
        for url in ("http://example.invalid/my-contexts", "https://@example.invalid/my-contexts",
                    "https://u:p@example.invalid/my-contexts", "https://example.invalid/my-contexts?session=" + SENTINEL,
                    "https://example.invalid/my-contexts#" + SENTINEL, "https://example.invalid:8443/my-contexts",
                    " https://example.invalid/my-contexts", "https://example.invalid/other"):
            data = valid_config()
            data["target"]["app_url"] = url
            with self.assertRaises(contracts.SafeError) as raised:
                contracts.validate_config(data)
            self.assertNotIn(SENTINEL, str(raised.exception))

    def test_account_identity_must_be_distinct(self):
        data = valid_secrets()
        data["user_b"]["username"] = data["user_a"]["username"].upper()
        with self.assertRaises(contracts.SafeError):
            contracts.validate(data)

    def test_fixture_identity_must_be_distinct(self):
        for mutate in (
            lambda d: d["fixtures"]["foreign"].update(conversation_id="A1"),
            lambda d: d["fixtures"]["foreign"].update(answer_id=40),
        ):
            data = valid_config()
            mutate(data)
            with self.assertRaises(contracts.SafeError):
                contracts.validate_config(data)


class ConfigContractTests(unittest.TestCase):
    def test_roundtrip_unicode_config_is_separate_from_credentials(self):
        data = valid_config()
        data["fixtures"]["populated"]["answer_marker"] = "Synthetic Ω \\\" marker"
        raw = contracts.encode_config(data).encode("utf-8")
        self.assertEqual(contracts.load_config_stream(io.BytesIO(raw)), data)
        self.assertNotIn(b"password", raw)
        with self.assertRaises(contracts.SafeError):
            contracts.validate_config({**data, **valid_secrets()})

    def test_null_draft_reports_all_missing_leaves_in_stable_order(self):
        issues = contracts.config_issues({"target": None, "fixtures": None})
        self.assertEqual(len(issues), 18)
        self.assertEqual(issues, sorted(issues, key=lambda item: item["field"]))
        self.assertEqual({item["code"] for item in issues}, {"CONFIG_MISSING"})
        self.assertIn({"field": "fixtures.populated.note_count", "code": "CONFIG_MISSING"}, issues)

    def test_unknown_keys_invalid_values_and_missing_are_distinct_without_echo(self):
        data = valid_config()
        data["target"][SENTINEL] = SENTINEL
        data["fixtures"]["populated"]["turn_count"] = True
        data["fixtures"]["populated"]["note_count"] = None
        issues = contracts.config_issues(data)
        self.assertEqual({item["code"] for item in issues}, {"CONFIG_UNKNOWN_FIELD", "CONFIG_INVALID", "CONFIG_MISSING"})
        self.assertNotIn(SENTINEL, json.dumps(issues))

    def test_nested_wrong_types_ids_counts_and_text_are_rejected(self):
        mutations = (
            lambda d: d["target"].update(expected_app_id=123),
            lambda d: d["fixtures"]["populated"].update(turn_count=20),
            lambda d: d["fixtures"]["populated"].update(note_count=201),
            lambda d: d["fixtures"]["populated"].update(answer_id=False),
            lambda d: d["fixtures"]["populated"].update(answer_marker="\ud800"),
            lambda d: d["fixtures"]["foreign"].update(conversation_id=[]),
            lambda d: d["fixtures"].update(other_owned=SENTINEL),
            lambda d: d.update(target=[]),
        )
        for mutate in mutations:
            data = valid_config()
            mutate(data)
            with self.assertRaisesRegex(contracts.SafeError, "CONFIG_SCHEMA_INVALID"):
                contracts.validate_config(data)

    def test_file_failures_are_safe_and_aggregated_at_document_level(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / SENTINEL
            for raw, code in ((b'{"x":1,"x":2}', "CONFIG_DUPLICATE_FIELD"),
                              (b'{"x":NaN}', "CONFIG_JSON_INVALID"),
                              (b'{"x":Infinity}', "CONFIG_JSON_INVALID"),
                              (b'{"x":', "CONFIG_JSON_INVALID"),
                              (b"\xff", "CONFIG_JSON_INVALID"),
                              (b"x" * 65537, "CONFIG_SIZE_INVALID")):
                path.write_bytes(raw)
                _, issues = contracts.load_config_files(path, Path(temporary) / "absent")
                self.assertEqual(issues, [{"field": "fixtures", "code": "CONFIG_UNREADABLE"}, {"field": "target", "code": code}])
                self.assertNotIn(SENTINEL, json.dumps(issues))

    def test_stream_size_limit_and_namespace_are_enforced(self):
        for raw in (b"x" * (contracts.MAX_ENVELOPE_BYTES + 1), b'{"target":{},"fixtures":{},"user_a":{}}'):
            with self.assertRaises(contracts.SafeError):
                contracts.load_config_stream(io.BytesIO(raw))


class LauncherTests(unittest.TestCase):
    def completed(self, stdout="", stderr="", returncode=0):
        return subprocess.CompletedProcess([], returncode, stdout, stderr)

    def test_describe_is_offline_and_lists_each_consumed_field(self):
        output = io.StringIO()
        with patch.object(launcher, "command", side_effect=AssertionError("engine must not be used")), contextlib.redirect_stdout(output):
            self.assertEqual(launcher.main(["describe-secrets"]), 0)
        manifest = json.loads(output.getvalue())
        self.assertEqual(manifest["contract_version"], 3)
        self.assertEqual(manifest["driver"], "file")
        self.assertEqual({s["name"] for s in manifest["secrets"]}, set(contracts.SECRET_NAMES.values()))
        data = valid_secrets()
        for entry in manifest["secrets"]:
            self.assertEqual(set(entry["required"]), set(data[entry["role"]]))

    def test_describe_config_is_offline_and_matches_schema(self):
        output = io.StringIO()
        with patch.object(launcher, "command", side_effect=AssertionError("no engine")), contextlib.redirect_stdout(output):
            self.assertEqual(launcher.main(["describe-config"]), 0)
        contract = json.loads(output.getvalue())
        for entry in contract["files"]:
            self.assertEqual(set(entry["required"]), set(valid_config()[entry["role"]]))

    def test_offline_config_validation_and_invalid_live_never_invoke_podman(self):
        with tempfile.TemporaryDirectory() as temporary:
            target, fixtures = Path(temporary) / "target.json", Path(temporary) / "fixtures.json"
            for mode in ("validate-config", "live-journal"):
                data = valid_config()
                data["target"]["app_url"] = None
                data["fixtures"]["populated"]["note_count"] = None
                data["fixtures"]["foreign"][SENTINEL] = SENTINEL
                target.write_text(json.dumps(data["target"]), encoding="utf-8")
                fixtures.write_text(json.dumps(data["fixtures"]), encoding="utf-8")
                output = io.StringIO()
                with patch.object(launcher, "command", side_effect=AssertionError("no engine")), contextlib.redirect_stdout(output):
                    self.assertEqual(launcher.main([mode, "--target-config", str(target), "--fixtures-config", str(fixtures)]), 1)
                receipt = json.loads(output.getvalue())
                self.assertEqual(len(receipt["issues"]), 3)
                self.assertNotIn(SENTINEL, output.getvalue())
                self.assertNotIn(temporary, output.getvalue())
            target.write_text(json.dumps(valid_config()["target"]), encoding="utf-8")
            fixtures.write_text(json.dumps(valid_config()["fixtures"]), encoding="utf-8")
            with patch.object(launcher, "command", side_effect=AssertionError("no engine")), contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(launcher.main(["validate-config", "--target-config", str(target), "--fixtures-config", str(fixtures)]), 0)
            self.assertEqual(json.loads(output.getvalue())["scope"], "configuration_schema_only")

    def test_config_output_cannot_overwrite_an_input(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "target.json"
            path.write_text(SENTINEL, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(launcher.main(["validate-config", "--target-config", str(path), "--output", str(path)]), 1)
            self.assertEqual(path.read_text(), SENTINEL)
            self.assertIn("OUTPUT_OVERWRITES_CONFIG", output.getvalue())

    def test_live_transport_passes_config_only_by_stdin(self):
        config = valid_config()
        config["fixtures"]["populated"]["answer_marker"] = SENTINEL
        receipt = {"mode": "live-journal", "versions": {"selenium": "4.54.0", "chromium": "156.0.8078.114", "chromedriver": "156.0.8078.114"},
                   "results": [{"case": case, "status": "passed", "code": "OK"} for case in launcher.EXPECTED_CASES["live-journal"]]}
        with patch.object(launcher, "image_identity", return_value="a" * 64), \
             patch.object(launcher, "check_secret_drivers") as check, \
             patch.object(launcher, "command", return_value=self.completed(json.dumps(receipt))) as command:
            result = launcher.run_container(["podman"], "live-journal", config)
        check.assert_called_once()
        args, kwargs = command.call_args
        self.assertNotIn(SENTINEL, str(args))
        self.assertEqual(json.loads(kwargs["input_text"]), config)
        self.assertNotIn(SENTINEL, json.dumps(result))
        self.assertNotIn("user_a", kwargs["input_text"])

    def test_subprocess_stdin_is_a_pipe_and_never_a_tty_or_environment(self):
        with patch.object(launcher.subprocess, "run", return_value=self.completed()) as run:
            launcher.command(["podman"], ["run", "-i", "synthetic"], input_text=SENTINEL)
        args, kwargs = run.call_args
        self.assertEqual(kwargs["input"], SENTINEL)
        self.assertNotIn("stdin", kwargs)
        self.assertNotIn("env", kwargs)
        self.assertEqual(kwargs["encoding"], "utf-8")
        self.assertNotIn(SENTINEL, str(args))

    def test_rootless_requires_actual_exact_true_and_available_server(self):
        for completed in (self.completed("false"), self.completed(""), self.completed("True"), self.completed("true", returncode=1)):
            with patch.object(launcher, "command", return_value=completed), self.assertRaises(contracts.SafeError):
                launcher.check_rootless(["podman"])
        with patch.object(launcher, "command", return_value=self.completed("true\n")):
            launcher.check_rootless(["podman"])

    def test_secret_preflight_checks_fixed_exact_name_and_file_driver_only(self):
        for stdout in ("kce_apex_user_a pass", "kce_apex_user_a shell", "kce_apex_target file",
                       "prefix-kce_apex_user_a file", "kce_apex_user_a FILE", ""):
            with patch.object(launcher, "command", return_value=self.completed(stdout)), self.assertRaisesRegex(contracts.SafeError, "FILE_DRIVER_REQUIRED"):
                launcher.check_secret_drivers(["podman", "--connection", "synthetic"])
        with patch.object(launcher, "command", return_value=self.completed(returncode=1)), self.assertRaisesRegex(contracts.SafeError, "SECRET_METADATA_UNAVAILABLE"):
            launcher.check_secret_drivers(["podman", "--connection", "synthetic"])
        calls = []
        def metadata(prefix, args):
            calls.append((prefix, args))
            return self.completed(args[-1] + " file")
        with patch.object(launcher, "command", side_effect=metadata):
            launcher.check_secret_drivers(["podman", "--connection", "synthetic"])
        self.assertEqual(len(calls), 2)
        self.assertEqual([args[-1] for _, args in calls], ["kce_apex_user_a", "kce_apex_user_b"])
        self.assertNotIn("--showsecret", str(calls))
        self.assertNotIn("Driver.Options", str(calls))

    def test_container_boundary_and_default_network(self):
        for mode in ("self-test", "validate-secrets", "live-journal"):
            args = launcher.container_arguments(mode, "kce-synthetic")
            for required in ("--user=10001:10001", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--read-only", "--pull=never", "--log-driver=none"):
                self.assertIn(required, args)
            for forbidden in ("--privileged", "--security-opt=seccomp=unconfined", "--no-sandbox", "--volume", "--publish"):
                self.assertNotIn(forbidden, args)
            self.assertIn("--network=private" if mode == "live-journal" else "--network=none", args)
            self.assertEqual(args.count("--secret"), 0 if mode == "self-test" else 2)
            self.assertEqual("-i" in args, mode == "live-journal")
            self.assertNotIn("-t", args)
            self.assertNotIn("type=env", " ".join(args))

    def test_seccomp_changes_only_chroot_against_retained_baseline(self):
        baseline = json.loads((launcher.RUNNER / "seccomp-baseline.json").read_text())
        scoped = json.loads((launcher.RUNNER / "seccomp-chromium.json").read_text())
        added = scoped["syscalls"].pop()
        self.assertEqual(added, {"names": ["chroot"], "args": [], "action": "SCMP_ACT_ALLOW"})
        chroot_rules = [rule for rule in baseline["syscalls"] if "chroot" in rule["names"]]
        self.assertEqual(len(chroot_rules), 2)
        self.assertTrue(all(rule["names"] == ["chroot"] for rule in chroot_rules))
        baseline["syscalls"] = [rule for rule in baseline["syscalls"] if "chroot" not in rule["names"]]
        self.assertEqual(scoped, baseline)
        self.assertEqual(baseline["defaultAction"], "SCMP_ACT_ERRNO")

    def test_image_identity_rejects_stale_tag_and_runs_inspected_id(self):
        digest = "a" * 64
        identifier = "sha256:" + "b" * 64
        with patch.object(launcher, "command", return_value=self.completed(identifier + " " + "c" * 64)):
            with self.assertRaisesRegex(contracts.SafeError, "IMAGE_STALE_REBUILD_REQUIRED"):
                launcher.image_identity(["podman"], digest)
        with patch.object(launcher, "command", return_value=self.completed(identifier + " " + digest)):
            self.assertEqual(launcher.image_identity(["podman"], digest), identifier)
        self.assertEqual(launcher.container_arguments("self-test", "synthetic", identifier)[-2], identifier)

    def test_receipt_requires_complete_unique_success_cases(self):
        data = {"mode": "validate-secrets", "versions": {"selenium": "4.54.0", "chromium": "156.0.8078.114", "chromedriver": "156.0.8078.114"},
                "results": [{"case": "container.nonroot", "status": "passed", "code": "OK"}]}
        with self.assertRaises(contracts.SafeError):
            launcher.parse_receipt(json.dumps(data), "validate-secrets", 0)
        data["results"].append({"case": "secrets.schema", "status": "passed", "code": "OK"})
        self.assertEqual(launcher.parse_receipt(json.dumps(data), "validate-secrets", 0), data)
        data["results"].append(data["results"][0])
        with self.assertRaises(contracts.SafeError):
            launcher.parse_receipt(json.dumps(data), "validate-secrets", 0)

    def test_build_context_contains_only_allowlisted_public_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            manifest = launcher.stage_context(destination)
            names = {str(p.relative_to(destination)).replace("\\", "/") for p in destination.rglob("*") if p.is_file()}
            self.assertEqual(names, set(launcher.BUILD_FILES) | {"assets/home.html", "assets/explorer.js", "assets/explorer.css", "assets/source-manifest.json"})
            self.assertEqual(len(manifest["explorer_sha256"]), 64)
            self.assertIn('id="kcv-explorer"', (destination / "assets/home.html").read_text(encoding="utf-8"))

    def test_untrusted_output_and_subprocess_errors_are_not_echoed(self):
        for raw in (SENTINEL, json.dumps({"mode": "self-test", "results": [{"case": "runner", "status": "failed", "code": SENTINEL}]})):
            with self.assertRaises(contracts.SafeError) as raised:
                launcher.parse_receipt(raw, "self-test", 1)
            self.assertNotIn(SENTINEL, str(raised.exception))
        output = io.StringIO()
        with patch.object(launcher, "command", return_value=self.completed(SENTINEL, SENTINEL, 125)), contextlib.redirect_stdout(output):
            self.assertEqual(launcher.main(["self-test"]), 1)
        self.assertNotIn(SENTINEL, output.getvalue())

    def test_timeout_and_os_errors_are_static(self):
        for error in (OSError(SENTINEL), subprocess.TimeoutExpired([SENTINEL], 1, output=SENTINEL, stderr=SENTINEL)):
            with patch.object(launcher.subprocess, "run", side_effect=error), self.assertRaisesRegex(contracts.SafeError, "PODMAN_COMMAND_FAILED"):
                launcher.command(["podman"], ["info"])

    def test_result_write_failure_is_static(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(contracts.SafeError, "RESULT_WRITE_FAILED"):
                launcher.write_receipt({"results": []}, Path(temporary) / "absent" / "result.json")

    def test_output_cannot_overwrite_application_worktrees(self):
        for target in (REPO / "scripts/run_selenium.py", REPO.parent / "knowledge-context-graph-hol-release/receipt.json"):
            with self.assertRaisesRegex(contracts.SafeError, "OUTPUT_INSIDE_CHECKOUT"):
                launcher.write_receipt({"results": []}, target)


class RuntimeLeakTests(unittest.TestCase):
    def setUp(self):
        self.version_patch = patch.object(runner, "versions", return_value={"selenium": "4.54.0", "chromium": "156.0.8078.114", "chromedriver": "156.0.8078.114"})
        self.version_patch.start()
        self.addCleanup(self.version_patch.stop)

    def test_browser_failure_exposes_no_exception_or_traceback(self):
        output = io.StringIO()
        with patch.object(runner.os, "getuid", return_value=10001, create=True), \
             patch.object(runner, "browser", side_effect=RuntimeError(SENTINEL)), contextlib.redirect_stdout(output):
            self.assertEqual(runner.main(["self-test"]), 1)
        self.assertNotIn(SENTINEL, output.getvalue())
        self.assertNotIn("Traceback", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["results"][-1]["code"], "RUNNER_FAILURE")

    def test_schema_validation_precedes_any_browser_for_live(self):
        output = io.StringIO()
        with patch.object(runner.os, "getuid", return_value=10001, create=True), \
             patch.object(runner, "load_config_stream", return_value=valid_config()), \
             patch.object(runner, "load_secrets", side_effect=contracts.SafeError("SECRET_SCHEMA_INVALID")), \
             patch.object(runner, "browser", side_effect=AssertionError("browser must not start")), contextlib.redirect_stdout(output):
            self.assertEqual(runner.main(["live-journal"]), 1)
        self.assertEqual(json.loads(output.getvalue())["results"][-1]["code"], "SECRET_SCHEMA_INVALID")

    def test_validate_secrets_never_starts_browser(self):
        output = io.StringIO()
        with patch.object(runner.os, "getuid", return_value=10001, create=True), \
             patch.object(runner, "load_secrets", return_value=valid_secrets()), \
             patch.object(runner, "load_config_stream", side_effect=AssertionError("no config needed")), \
             patch.object(runner, "browser", side_effect=AssertionError("browser must not start")), contextlib.redirect_stdout(output):
            self.assertEqual(runner.main(["validate-secrets"]), 0)
        self.assertNotIn("päss", output.getvalue())
        self.assertEqual(json.loads(output.getvalue())["results"][-1]["case"], "secrets.schema")

    def test_invalid_container_config_never_loads_credentials_or_starts_browser(self):
        with patch.object(runner.os, "getuid", return_value=10001, create=True), \
             patch.object(runner, "load_config_stream", side_effect=contracts.SafeError("CONFIG_SCHEMA_INVALID")), \
             patch.object(runner, "load_secrets", side_effect=AssertionError("no credentials")), \
             patch.object(runner, "browser", side_effect=AssertionError("no browser")), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(runner.main(["live-journal"]), 1)
        self.assertEqual(json.loads(output.getvalue())["results"][-1]["code"], "CONFIG_SCHEMA_INVALID")

    def test_denial_with_protected_payload_does_not_pass_isolation(self):
        self.assertTrue(runner.denial_response({"ok": False, "error": "Unavailable", "error_code": -20244}, -20244))
        for payload in ({"ok": False, "error_code": -20244, "turns": [SENTINEL]},
                        {"ok": False, "error_code": -20244, "trace": SENTINEL},
                        {"ok": False, "error_code": -20244, "error": {"password": SENTINEL}}, {"ok": True}, None):
            self.assertFalse(runner.denial_response(payload, -20244))

    def test_only_expected_denial_code_establishes_negative_case(self):
        for expected in (-20244, 100, -20241):
            self.assertTrue(runner.denial_response({"ok": False, "error_code": expected}, expected))
            for unexpected in (-6502, -20130, 0, False, str(expected), None):
                self.assertFalse(runner.denial_response({"ok": False, "error_code": unexpected}, expected))
            self.assertFalse(runner.denial_response({"ok": False}, expected))
            for other in {-20244, 100, -20241} - {expected}:
                self.assertFalse(runner.denial_response({"ok": False, "error_code": other}, expected))

    def test_negative_fixture_ids_need_positive_owned_answer(self):
        class Driver:
            def find_elements(self, *_args):
                return []
        class EndOfHistory:
            def is_enabled(self):
                return False
        with patch.object(runner, "element", return_value=EndOfHistory()):
            with self.assertRaisesRegex(contracts.SafeError, "FIXTURE_ANSWER_NOT_FOUND"):
                runner.require_owned_answer(Driver(), 80)

    def test_login_origin_accepts_browser_normalization_only(self):
        class Driver:
            current_url = "https://example.invalid/ords/login"
        driver = Driver()
        target = {"app_url": "https://EXAMPLE.invalid:443/ords/r/test/journal/my-contexts"}
        runner.same_origin(driver, target)
        driver.current_url = "https://EXAMPLE.INVALID:443/ords/login"
        runner.same_origin(driver, {"app_url": "https://example.invalid/ords/r/test/journal/my-contexts"})
        for url in ("http://example.invalid/ords/login", "https://example.invalid:8443/ords/login",
                    "https://different.invalid/ords/login", "https://example.invalid.evil.invalid/ords/login",
                    "https://sub.example.invalid/ords/login", "https://user@example.invalid/ords/login",
                    "https://@example.invalid/ords/login", "https://example.invalid:invalid/ords/login",
                    "https://example.invalid:0/ords/login"):
            driver.current_url = url
            with self.assertRaisesRegex(contracts.SafeError, "UNEXPECTED_LOGIN_ORIGIN"):
                runner.same_origin(driver, target)


class DenialTransportTests(unittest.TestCase):
    def evaluate(self, cases):
        # Execute the actual browser callback script with APEX's documented
        # three-argument failure callback, not a Python copy of its extraction.
        harness = """
          let input='';process.stdin.on('data',chunk=>input+=chunk);process.stdin.on('end',()=>{
            const specification=JSON.parse(input), script=new Function(specification.script);
            const results=specification.cases.map(item=>{
              let calls=0, completions=0, value=null;
              global.apex={server:{process:()=>{
                calls++;
                return {then:(resolved,rejected)=>{
                  if(item.route==='resolved') resolved(item.data);
                  else rejected(item.request,item.status,'Synthetic transport detail');
                }};
              }}};
              script('history','synthetic-session',42,result=>{completions++;value=result;});
              return {calls,completions,value};
            });
            process.stdout.write(JSON.stringify(results));
          });
        """
        result = subprocess.run(["node", "-e", harness],
                                input=json.dumps({"script": runner.CALLBACK_DENIAL_SCRIPT, "cases": cases}),
                                capture_output=True, text=True, timeout=15, check=False)
        self.assertEqual(result.returncode, 0, "Callback script transport harness failed")
        values = json.loads(result.stdout)
        self.assertEqual(len(values), len(cases))
        for item in values:
            self.assertEqual((item["calls"], item["completions"]), (1, 1))
        return [item["value"] for item in values]

    def test_expected_denial_on_resolved_or_apex_json_rejection_uses_same_predicate(self):
        cases = []
        for code in (-20244, 100, -20241):
            data = {"ok": False, "error": "Synthetic denial", "error_code": code}
            cases.extend([
                {"route": "resolved", "data": data},
                {"route": "rejected", "status": "APEX", "request": {"status": 200, "responseJSON": data}},
                {"route": "rejected", "status": "APEX", "request": {"status": 200, "responseText": json.dumps(data)}},
            ])
        values = self.evaluate(cases)
        for index, data in enumerate(values):
            class Driver:
                def execute_async_script(self, script, *_args):
                    self.asserted_script = script
                    return data
            driver = Driver()
            self.assertTrue(runner.callback_denied(driver, "history", "synthetic-session", 42,
                                                  expected_code=(-20244, 100, -20241)[index // 3]))
            self.assertEqual(driver.asserted_script, runner.CALLBACK_DENIAL_SCRIPT)

    def test_transport_parser_and_body_failures_never_count_as_expected_denial(self):
        valid = {"ok": False, "error": "Synthetic denial", "error_code": -20244}
        cases = [{"status": status, "request": {"status": 200, "responseJSON": valid}}
                 for status in ("error", "timeout", "parsererror", "abort", "cancel", "superseded", None, "apex")]
        cases += [{"status": "APEX", "request": {"status": status, "responseJSON": valid}}
                  for status in (0, 199, 300, 302, 401, 500, "200", None)]
        cases += [{"status": "APEX", "request": request} for request in (
            None, {}, {"status": 200},
            {"status": 200, "responseText": "<html>Login</html>"},
            {"status": 200, "responseText": "not JSON"},
            {"status": 200, "responseText": "x" * 65537},
            {"status": 200, "responseJSON": {**valid, "error": "x" * 65537}},
            {"status": 200, "responseJSON": None, "responseText": json.dumps(valid)},
            {"status": 200, "responseJSON": "invalid", "responseText": json.dumps(valid)},
        )]
        for data in (None, [], "denied", {"ok": True, "error_code": -20244},
                     {"ok": False}, {**valid, "error_code": "-20244"}, {**valid, "error_code": -6502},
                     {**valid, "error_code": True}, {**valid, "error": {"private": SENTINEL}},
                     {**valid, "turns": [SENTINEL]}, {**valid, "trace": SENTINEL}):
            cases.append({"status": "APEX", "request": {"status": 200, "responseJSON": data}})
            cases.append({"status": "APEX", "request": {"status": 200, "responseText": json.dumps(data)}})
        for value in self.evaluate(cases):
            self.assertFalse(runner.denial_response(value, -20244))


class LibraryNavigationTests(unittest.TestCase):
    class Driver:
        """Bare entry loses page state; only the issued library URL rejoins."""
        def __init__(self):
            self.target = valid_config()["target"]
            self.session = "synthetic-session-token"
            self.library_url = self.target["app_url"] + "?session=" + self.session
            self.current_url = self.library_url
            self.app_id, self.user, self.page_id = "123", "SYNTHETIC-A", "10"
            self.visited, self.submits, self.page = [], [], "library"
            self.search_text = ""
            self.generation = 0
            self.ready = True

        def get(self, url):
            self.visited.append(url)
            self.generation += 1
            self.current_url = url
            self.page = "library" if url == self.library_url else "login"

        def execute_script(self, script):
            return {"return apex.env.APP_ID": self.app_id, "return apex.env.APP_USER": self.user,
                    "return apex.env.APP_SESSION": self.session, "return document.readyState==='complete'": self.ready}[script]

        def find_element(self, by, name):
            return self.find_elements(by, name)[0]

        def find_elements(self, by, name):
            driver = self
            class Element:
                text = "Synthetic context"
                def __init__(self):
                    self.id = str(driver.generation) + ":" + name
                def get_attribute(self, _name):
                    return driver.search_text if name == "P10_SEARCH" else driver.page_id if name == "pFlowStepId" else driver.app_id
                def send_keys(self, value):
                    driver.search_text = value
                def clear(self):
                    driver.search_text = ""
                def click(self):
                    driver.submits.append(name)
                    if "Sign In" in name:
                        driver.get(driver.library_url)
                    if "Search" in name:
                        driver.generation += 1
            if (by == "id" and name == "P10_SEARCH" and self.page == "library"
                or by == "id" and name == "pFlowStepId"
                or by == "id" and name in {"pFlowId", "P9999_USERNAME", "P9999_PASSWORD"} and self.page == "login"
                or by == "xpath" and ("Sign In" in name and self.page == "login" or "Search" in name and self.page == "library")
                or by == "tag name" and name == "a" and self.page == "library"):
                return [Element()]
            return []

    @staticmethod
    def observe(driver, predicate, code="UI_TIMEOUT"):
        result = predicate(driver)
        contracts.require(result, code)
        return result

    def test_login_retains_private_navigation_without_changing_configuration(self):
        driver = self.Driver()
        original = json.dumps(driver.target, sort_keys=True)
        with patch.object(runner, "wait", side_effect=self.observe):
            library = runner.login(driver, driver.target, valid_secrets()["user_a"])
            driver.get(driver.target["app_url"])
            self.assertEqual(driver.page, "login")  # Reproduce the rejected old path.
            library.open(driver, driver.target)
        self.assertEqual(driver.page, "library")
        self.assertEqual(driver.visited[-1], driver.library_url)
        self.assertEqual(json.dumps(driver.target, sort_keys=True), original)
        self.assertNotIn(driver.session, repr(library))
        self.assertNotIn(driver.user, repr(library))
        with self.assertRaises(TypeError):
            json.dumps(library)

    def test_find_context_reuses_library_and_submits_search_once(self):
        driver = self.Driver()
        library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
        driver.current_url = "https://example.invalid/explorer"
        with patch.object(runner, "wait", side_effect=self.observe):
            links = runner.find_context(driver, driver.target, "Synthetic context", library)
        self.assertEqual(len(links), 1)
        self.assertEqual(driver.visited, [driver.library_url])
        self.assertEqual(driver.search_text, "Synthetic context")
        self.assertEqual(len(driver.submits), 1)

    def test_missing_session_and_wrong_principal_rejected_at_capture(self):
        for value in (None, "", " ", "0", 0, False):
            driver = self.Driver()
            driver.session = value
            with self.assertRaisesRegex(contracts.SafeError, "LOGIN_FAILED"):
                runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
        driver = self.Driver()
        with self.assertRaisesRegex(contracts.SafeError, "LOGIN_FAILED"):
            runner.AuthenticatedLibrary(driver, driver.target, "synthetic-b", runner.same_origin)

    def test_search_wait_rejects_old_complete_dom_and_wrong_new_value(self):
        driver = self.Driver()
        library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
        old_search = driver.find_element("id", "P10_SEARCH")
        driver.search_text = "Synthetic context"
        def observe_transition(current, predicate, code):
            self.assertTrue(current.execute_script("return document.readyState==='complete'"))
            self.assertFalse(predicate(current))  # Old, complete, edited search.
            current.generation += 1
            current.search_text = "Wrong search"
            self.assertFalse(predicate(current))  # New DOM is insufficient alone.
            current.search_text = "Synthetic context"
            current.ready = False
            self.assertFalse(predicate(current))  # Do not inspect a parsing page.
            current.ready = True
            return self.observe(current, predicate, code)
        with patch.object(runner, "wait", side_effect=observe_transition):
            runner.wait_search_result(driver, old_search, "Synthetic context", library, driver.target)
        self.assertFalse(driver.submits)  # Waiting itself can never replay a click.

    def test_search_replacement_rechecks_identity_before_using_results(self):
        driver = self.Driver()
        library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
        old_search = driver.find_element("id", "P10_SEARCH")
        driver.generation += 1
        driver.search_text, driver.user = "Synthetic context", "synthetic-b"
        with patch.object(runner, "wait", side_effect=self.observe), self.assertRaisesRegex(contracts.SafeError, "LOGIN_FAILED"):
            runner.wait_search_result(driver, old_search, "Synthetic context", library, driver.target)

    def test_revisit_rejects_wrong_app_user_or_changed_session_before_search(self):
        for name, value, code in (("app_id", "456", "WRONG_APPLICATION"),
                                  ("page_id", "11", "CONTEXT_SEARCH_UNAVAILABLE"),
                                  ("user", "synthetic-b", "LOGIN_FAILED"),
                                  ("session", "another-session", "LOGIN_FAILED"),
                                  ("session", None, "LOGIN_FAILED")):
            driver = self.Driver()
            library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
            setattr(driver, name, value)
            with patch.object(runner, "wait", side_effect=self.observe), self.assertRaisesRegex(contracts.SafeError, code):
                runner.find_context(driver, driver.target, "Synthetic context", library)
            self.assertFalse(driver.submits)

    def test_external_saved_url_is_rejected_before_navigation(self):
        driver = self.Driver()
        library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
        for url in ("https://other.invalid/my-contexts?session=" + SENTINEL,
                    "https://user@example.invalid/my-contexts", "http://example.invalid/my-contexts"):
            library._url = url
            with self.assertRaisesRegex(contracts.SafeError, "UNEXPECTED_LOGIN_ORIGIN") as error:
                library.open(driver, driver.target)
            self.assertNotIn(SENTINEL, str(error.exception))
            self.assertFalse(driver.visited)

    def test_redirect_origin_and_expired_page_rejected_without_search(self):
        for redirect, code in (("https://other.invalid/login", "UNEXPECTED_LOGIN_ORIGIN"),
                               ("https://example.invalid/login", "CONTEXT_SEARCH_UNAVAILABLE")):
            driver = self.Driver()
            library = runner.AuthenticatedLibrary(driver, driver.target, "synthetic-a", runner.same_origin)
            original_get = driver.get
            driver.get = lambda _url: original_get(redirect)
            with patch.object(runner, "wait", side_effect=self.observe), self.assertRaisesRegex(contracts.SafeError, code):
                library.open(driver, driver.target)
            self.assertFalse(driver.submits)


if __name__ == "__main__":
    unittest.main()
