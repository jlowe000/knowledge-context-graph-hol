#!/usr/bin/env python3
"""Build/run the isolated rootless Selenium runner without exposing secrets.

With no command, defaults to the synthetic, network-isolated self-test. Describe and
validate-config commands are offline. setup-journal creates synthetic scenario data;
live-journal separately verifies saved data.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import uuid

REPO = Path(__file__).resolve().parents[1]
RUNNER = REPO / "integration-test/selenium_runner"
sys.path.insert(0, str(RUNNER))
from contracts import SECRET_NAMES, SafeError, encode_config, load_config_files, require  # noqa: E402
from setup_journal import SETUP_CASES, SETUP_CODES, setup_input, validate_target, recipe, COUNTS  # noqa: E402
from setup_host import SetupOutput  # noqa: E402

IMAGE = "localhost/kce-selenium-runner:journal-v1"
BUILD_FILES = ("Containerfile", "requirements.txt", "contracts.py", "runner.py", "setup_journal.py", "setup_fixture.py", "setup-scenarios.json", "secret-contract.json", "config-contract.json", "fixture.js",
               "seccomp-baseline.json", "seccomp-chromium.json", "LICENSE.seccomp", "SECCOMP-PROVENANCE.md")
ASSET_FILES = {"home.apx": "apex/application/pages/p00001-home.apx", "explorer.js": "apex/explorer.js", "explorer.css": "apex/explorer.css"}
CASES = frozenset(("container.nonroot", "browser.sandbox", "secrets.schema", "config.schema", "runner",
    "synthetic.empty", "synthetic.populated", "synthetic.pagination_focus", "synthetic.trace_reopen",
    "synthetic.queued_close", "synthetic.legacy", "synthetic.denial_late_response",
    "live.login_a", "live.populated_pagination", "live.saved_trace_reopen",
    "live.authenticated_callback_isolation", "live.empty", "live.other_owned",
    "live.login_b_owned", "live.reverse_callback_isolation", "synthetic.setup_capture", "synthetic.setup_unknown")) | SETUP_CASES
CODES = frozenset(("OK", "CONTAINER_USER_INVALID", "BROWSER_START_FAILED", "BROWSER_SANDBOX_UNCONFIRMED",
    "SECRET_SCHEMA_INVALID", "SECRET_UNREADABLE", "SECRET_SIZE_INVALID", "SECRET_JSON_INVALID", "SECRET_DUPLICATE_FIELD",
    "CONFIG_SCHEMA_INVALID", "CONFIG_UNREADABLE", "CONFIG_SIZE_INVALID", "CONFIG_JSON_INVALID", "CONFIG_DUPLICATE_FIELD",
    "TARGET_URL_INVALID", "TARGET_APP_ID_INVALID", "ACCOUNTS_NOT_DISTINCT", "FIXTURE_ID_INVALID",
    "FIXTURE_PAGINATION_REQUIRED", "FIXTURES_NOT_DISTINCT", "UI_TIMEOUT", "JOURNAL_UNAVAILABLE",
    "EMPTY_RECORDS_VISIBLE", "EMPTY_NOTICE_MISSING", "EMPTY_PAGING_ENABLED", "PAGE_BOUND_INVALID",
    "RECORDED_LABEL_MISSING", "DISCLOSURE_MISSING", "EARLIER_PAGE_INVALID", "EMPTY_BOUNDARY_LOST_PAGE",
    "BOUNDARY_PAGING_ENABLED", "PAGINATION_FOCUS_LOST", "PAGES_NOT_INDEPENDENT", "NOTES_PAGE_INVALID",
    "RECORDED_CONTEXT_LOST", "TRACE_FOCUS_LOST", "TRACE_NOT_REREAD", "QUEUED_CLOSE_CLEARED_TRACE",
    "LEGACY_REVISION_MISSING", "DENIED_DATA_REAPPEARED", "DENIED_DIALOG_OPEN", "DENIAL_FOCUS_LOST",
    "MUTATION_ATTEMPTED", "UNEXPECTED_LOGIN_ORIGIN", "LOGIN_FORM_UNAVAILABLE", "LOGIN_FAILED",
    "WRONG_APPLICATION", "CONTEXT_SEARCH_UNAVAILABLE", "FIXTURE_CONTEXT_NOT_FOUND",
    "FIXTURE_CONTEXT_AMBIGUOUS", "CONTEXT_OVERVIEW_UNAVAILABLE", "FIXTURE_CONVERSATION_NOT_FOUND",
    "FIXTURE_CONVERSATION_AMBIGUOUS", "JOURNAL_CANDIDATE_NOT_DEPLOYED", "WRONG_CONVERSATION",
    "PAGINATION_REPEATED", "PAGINATION_LIMIT", "FIXTURE_COUNT_MISMATCH", "FIXTURE_MARKER_MISSING",
    "SAVED_TRACE_UNAVAILABLE", "RECORDED_TRACE_REQUIRED", "CROSS_CONVERSATION_DENIAL_UNCONFIRMED",
    "CROSS_ACCOUNT_DENIAL_UNCONFIRMED", "CONVERSATION_DATA_STALE", "INTERRUPTED", "RUNNER_FAILURE", "VERSION_UNAVAILABLE", "FIXTURE_ANSWER_NOT_FOUND")) | SETUP_CODES
EXPECTED_CASES = {
    "self-test": {"container.nonroot", "browser.sandbox"} | {case for case in CASES if case.startswith("synthetic.")},
    "validate-secrets": {"container.nonroot", "secrets.schema"},
    "live-journal": {"container.nonroot", "config.schema", "secrets.schema", "browser.sandbox"} | {case for case in CASES if case.startswith("live.")},
    "setup-journal": {"container.nonroot", "config.schema", "secrets.schema", "browser.sandbox"} | SETUP_CASES,
}


def command(prefix, args, timeout=60, *, input_text=None):
    try:
        standard_input = {"stdin": subprocess.DEVNULL} if input_text is None else {"input": input_text}
        return subprocess.run(prefix + args, **standard_input, capture_output=True,
                              text=True, encoding="utf-8", errors="replace", timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise SafeError("PODMAN_COMMAND_FAILED") from None


def check_rootless(prefix):
    result = command(prefix, ["info", "--format", "{{.Host.Security.Rootless}}"])
    require(result.returncode == 0, "PODMAN_UNAVAILABLE")
    require(result.stdout.strip() == "true", "ROOTLESS_REQUIRED")


def check_secret_drivers(prefix):
    for name in SECRET_NAMES.values():
        result = command(prefix, ["secret", "inspect", "--format", "{{.Spec.Name}} {{.Spec.Driver.Name}}", name])
        require(result.returncode == 0, "SECRET_METADATA_UNAVAILABLE")
        require(result.stdout.strip() == name + " file", "FILE_DRIVER_REQUIRED")


def stage_context(destination: Path):
    """An explicit file allowlist: no repo-root context, symlinks or host mounts."""
    hashes = {}
    for name in BUILD_FILES:
        source = RUNNER / name
        require(source.is_file() and not source.is_symlink(), "BUILD_INPUT_INVALID")
        payload = source.read_bytes()
        (destination / name).write_bytes(payload)
        hashes["integration-test/selenium_runner/" + name] = hashlib.sha256(payload).hexdigest()
    assets = destination / "assets"
    assets.mkdir()
    for name, relative in ASSET_FILES.items():
        source = REPO / relative
        require(source.is_file() and not source.is_symlink(), "BUILD_INPUT_INVALID")
        payload = source.read_bytes()
        hashes[relative] = hashlib.sha256(payload).hexdigest()
        if name == "home.apx":
            matches = re.findall(r"```html\s*\n(.*?)\n\s*```", payload.decode("utf-8"), re.S)
            require(len(matches) == 1 and 'id="kcv-explorer"' in matches[0], "HOME_HTML_INVALID")
            (assets / "home.html").write_text(matches[0], encoding="utf-8", newline="\n")
        else:
            (assets / name).write_bytes(payload)
    manifest = {"inputs": hashes, "explorer_sha256": hashes["apex/explorer.js"]}
    (assets / "source-manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return manifest


def input_hashes():
    hashes = {}
    for name in BUILD_FILES:
        path = RUNNER / name
        require(path.is_file() and not path.is_symlink(), "BUILD_INPUT_INVALID")
        hashes["integration-test/selenium_runner/" + name] = hashlib.sha256(path.read_bytes()).hexdigest()
    for relative in ASSET_FILES.values():
        path = REPO / relative
        require(path.is_file() and not path.is_symlink(), "BUILD_INPUT_INVALID")
        hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def fingerprint(hashes):
    return hashlib.sha256(json.dumps(hashes, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def host_metadata():
    return {"launcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "setup_host_sha256": hashlib.sha256((RUNNER / "setup_host.py").read_bytes()).hexdigest(),
            "seccomp_sha256": hashlib.sha256((RUNNER / "seccomp-chromium.json").read_bytes()).hexdigest()}


def image_identity(prefix, expected):
    inspected = command(prefix, ["image", "inspect", "--format", '{{.Id}} {{index .Config.Labels "org.kce.runner.inputs"}}', IMAGE])
    require(inspected.returncode == 0, "IMAGE_UNAVAILABLE")
    parts = inspected.stdout.strip().split()
    require(len(parts) == 2 and re.fullmatch(r"(?:sha256:)?[a-f0-9]{64}", parts[0]), "IMAGE_ID_UNAVAILABLE")
    require(parts[1] == expected, "IMAGE_STALE_REBUILD_REQUIRED")
    return parts[0]


def build(prefix, work_dir):
    work_dir = work_dir.resolve()
    require(not work_dir.is_relative_to(REPO.resolve()), "WORK_DIR_INSIDE_CHECKOUT")
    release = REPO.parent / "knowledge-context-graph-hol-release"
    require(not work_dir.is_relative_to(release.resolve()), "WORK_DIR_INSIDE_CHECKOUT")
    work_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="build-", dir=work_dir) as temporary:
        context = Path(temporary)
        manifest = stage_context(context)
        digest = fingerprint(manifest["inputs"])
        result = command(prefix, ["build", "--tag", IMAGE, "--label", "org.kce.runner.inputs=" + digest,
                                  "--file", str(context / "Containerfile"), str(context)], timeout=1800)
        require(result.returncode == 0, "IMAGE_BUILD_FAILED")
    identifier = image_identity(prefix, digest)
    return {"mode": "build", "image_id": identifier, "input_fingerprint": digest, "inputs": manifest["inputs"], **host_metadata(),
            "results": [{"case": "image.build", "status": "passed", "code": "OK"}]}


def container_arguments(mode, container_name, image=IMAGE):
    args = ["run", "--rm", "--name", container_name, "--pull=never", "--user=10001:10001",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--security-opt", "seccomp=" + str(RUNNER / "seccomp-chromium.json"),
            "--pids-limit=256", "--memory=2g", "--shm-size=256m", "--timeout=3600" if mode == "setup-journal" else "--timeout=600",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=1g,mode=1777",
            "--log-driver=none", "--network=private" if mode in ("live-journal", "setup-journal") else "--network=none"]
    if mode != "self-test":
        for name in SECRET_NAMES.values():
            args.extend(["--secret", f"source={name},type=mount,target={name},uid=10001,gid=10001,mode=0400"])
    if mode in ("live-journal", "setup-journal"):
        args.append("-i")  # Pipe config only; no TTY, bind mount, environment or argv values.
    return args + [image, mode]


def parse_receipt(raw, mode, returncode):
    try:
        value = json.loads(raw)
        require(isinstance(value, dict) and set(value) == {"mode", "results", "versions"}, "RUNNER_OUTPUT_INVALID")
        require(value["mode"] == mode and isinstance(value["results"], list) and 0 < len(value["results"]) <= 30, "RUNNER_OUTPUT_INVALID")
        for item in value["results"]:
            require(isinstance(item, dict) and set(item) == {"case", "status", "code"}, "RUNNER_OUTPUT_INVALID")
            require(item["case"] in CASES and item["status"] in ("passed", "failed") and item["code"] in CODES, "RUNNER_OUTPUT_INVALID")
            require((item["status"] == "passed") == (item["code"] == "OK"), "RUNNER_OUTPUT_INVALID")
        failed = any(item["status"] == "failed" for item in value["results"])
        require((returncode == 0 and not failed) or (returncode == 1 and failed), "RUNNER_OUTPUT_INVALID")
        names = [item["case"] for item in value["results"]]
        require(len(names) == len(set(names)), "RUNNER_OUTPUT_INVALID")
        versions = value["versions"]
        require(isinstance(versions, dict) and set(versions) <= {"selenium", "chromium", "chromedriver"}, "RUNNER_OUTPUT_INVALID")
        require(all(isinstance(v, str) and re.fullmatch(r"[0-9]+(?:\.[0-9]+){1,4}", v) for v in versions.values()), "RUNNER_OUTPUT_INVALID")
        if not failed:
            require(set(names) == EXPECTED_CASES[mode] and len(versions) == 3, "RUNNER_OUTPUT_INVALID")
        return value
    except (ValueError, TypeError, KeyError):
        raise SafeError("RUNNER_OUTPUT_INVALID") from None


def run_container(prefix, mode, config=None, setup_output=None):
    payload = encode_config(config) if mode == "live-journal" else None
    if mode == "setup-journal":
        payload = json.dumps(setup_input(config, setup_output.run_token), separators=(",", ":"))
    hashes = input_hashes()
    digest = fingerprint(hashes)
    identifier = image_identity(prefix, digest)
    if mode != "self-test":
        check_secret_drivers(prefix)
    if setup_output is not None:
        setup_output.reserve()
    name = "kce-selenium-" + uuid.uuid4().hex
    try:
        result = command(prefix, container_arguments(mode, name, identifier), timeout=3660 if mode == "setup-journal" else 660, input_text=payload)
        value = (setup_output.consume(result.stdout, result.returncode, config, parse_receipt) if setup_output is not None
                 else parse_receipt(result.stdout, mode, result.returncode))
        value.update(image_id=identifier, input_fingerprint=digest, inputs=hashes, **host_metadata())
        return value
    except BaseException:
        # Only the unique container allocated by this invocation is eligible.
        try:
            command(prefix, ["rm", "--force", name], timeout=30)
        except SafeError:
            pass
        raise


def write_receipt(value, output):
    payload = json.dumps(value, sort_keys=True, indent=2) + "\n"
    if output:
        resolved = output.resolve()
        require(not resolved.is_relative_to(REPO.resolve())
                and not resolved.is_relative_to((REPO.parent / "knowledge-context-graph-hol-release").resolve()),
                "OUTPUT_INSIDE_CHECKOUT")
        try:
            output.write_text(payload, encoding="utf-8")
        except OSError:
            raise SafeError("RESULT_WRITE_FAILED") from None
    print(payload, end="")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", nargs="?", default="self-test", choices=("describe-secrets", "describe-config", "validate-config", "build", "self-test", "validate-secrets", "live-journal", "setup-journal"))
    parser.add_argument("--target-config", type=Path, help="Target JSON file; required by validate-config, setup-journal and live-journal.")
    parser.add_argument("--fixtures-config", type=Path, help="Synthetic fixture JSON file; required by validate-config and live-journal.")
    parser.add_argument("--fixtures-output", type=Path, help="Fresh external fixture manifest for setup-journal; parent directory must exist. Creates retained app records; no automatic retry or cleanup.")
    parser.add_argument("--connection", help="Existing Podman connection name; never changes the default connection.")
    parser.add_argument("--work-dir", type=Path, default=REPO.parent / "agent-work/selenium-podman-runner", help="Build scratch outside application checkouts; temporary context is removed after build.")
    parser.add_argument("--output", type=Path, help="Optional sanitised JSON receipt; never raw browser/Podman logs.")
    args = parser.parse_args(argv)
    setup_output = None
    try:
        if args.output:
            require(all(path is None or args.output.resolve() != path.resolve()
                        for path in (args.target_config, args.fixtures_config, args.fixtures_output)), "OUTPUT_OVERWRITES_CONFIG")
        require(args.mode == "setup-journal" or args.fixtures_output is None, "CONFIG_NOT_APPLICABLE")
        if args.mode in ("describe-secrets", "describe-config"):
            name = "secret-contract.json" if args.mode == "describe-secrets" else "config-contract.json"
            print((RUNNER / name).read_text(encoding="utf-8"))
            return 0
        config = None
        if args.mode == "setup-journal":
            from contracts import load_json
            require(args.target_config is not None and args.fixtures_config is None, "SETUP_INPUT_INVALID")
            config = validate_target(load_json(args.target_config, "CONFIG"))
            recipe()
            setup_output = SetupOutput(args.fixtures_output, args.target_config, args.output, REPO)
        elif args.mode in ("validate-config", "live-journal"):
            config, issues = load_config_files(args.target_config, args.fixtures_config)
            if issues or args.mode == "validate-config":
                value = {"mode": args.mode, "scope": "configuration_schema_only", "issues": issues,
                         "results": [{"case": "config.schema", "status": "failed" if issues else "passed",
                                      "code": "CONFIG_SCHEMA_INVALID" if issues else "OK"}]}
                write_receipt(value, args.output)
                return int(bool(issues))
        else:
            require(args.target_config is None and args.fixtures_config is None, "CONFIG_NOT_APPLICABLE")
        prefix = ["podman"]
        if args.connection:
            require(bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", args.connection)), "CONNECTION_NAME_INVALID")
            prefix += ["--connection", args.connection]
        check_rootless(prefix)
        value = build(prefix, args.work_dir) if args.mode == "build" else (run_container(prefix, args.mode, config, setup_output) if setup_output else run_container(prefix, args.mode, config))
        if setup_output:
            value["setup"]["planned_actions"] = COUNTS
        value["results"].insert(0, {"case": "podman.rootless", "status": "passed", "code": "OK"})
        if setup_output and setup_output.receipt:
            setup_output.publish(setup_output.receipt, value)
            write_receipt(value, None)
        else:
            write_receipt(value, args.output)
        return int(any(item["status"] == "failed" for item in value["results"]))
    except KeyboardInterrupt:
        code = "INTERRUPTED"
    except SafeError as error:
        code = error.code
    except Exception:
        code = "LAUNCHER_FAILURE"
    # Do not include subprocess stderr, exception messages, paths or input values.
    failure = {"mode": args.mode, "results": [{"case": "launcher", "status": "failed", "code": code}]}
    if setup_output:
        failure["setup"] = {"run_token": setup_output.run_token,
                            "state": "captured" if setup_output.published else "unknown" if setup_output.sidecar.exists() else "not_started"}
    print(json.dumps(failure))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
