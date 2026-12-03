"""Separate credential/config contracts; diagnostics never include input values."""
from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlsplit

SECRET_NAMES = {"user_a": "kce_apex_user_a", "user_b": "kce_apex_user_b"}
MAX_SECRET_BYTES = 65536
MAX_CONFIG_BYTES = 65536
MAX_ENVELOPE_BYTES = 2 * MAX_CONFIG_BYTES + 64


class SafeError(Exception):
    """Only a fixed, source-defined error code may cross the output boundary."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def require(condition, code="SECRET_SCHEMA_INVALID"):
    if not condition:
        raise SafeError(code)


def fields(obj, expected):
    require(isinstance(obj, dict) and set(obj) == set(expected))


def text_value(value, maximum=400):
    require(isinstance(value, str) and 0 < len(value) <= maximum)
    require(bool(value.strip()) and not any(ord(c) < 32 or ord(c) == 127 for c in value))
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise SafeError("SECRET_SCHEMA_INVALID") from None
    return value


def positive(value, maximum=9007199254740991):
    require(type(value) is int and 0 < value <= maximum)


def parse_json(raw, kind="SECRET", maximum=MAX_SECRET_BYTES):
    require(0 < len(raw) <= maximum, kind + "_SIZE_INVALID")
    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            require(key not in obj, kind + "_DUPLICATE_FIELD")
            obj[key] = value
        return obj
    def reject_constant(_value):
        raise ValueError
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise SafeError(kind + "_JSON_INVALID") from None


def load_json(path: Path, kind="SECRET"):
    maximum = MAX_SECRET_BYTES if kind == "SECRET" else MAX_CONFIG_BYTES
    try:
        with path.open("rb") as stream:
            raw = stream.read(maximum + 1)
    except OSError:
        raise SafeError(kind + "_UNREADABLE") from None
    return parse_json(raw, kind, maximum)


def validate(secrets):
    """Credentials only: config can never supply or override an account."""
    fields(secrets, SECRET_NAMES)
    for role in SECRET_NAMES:
        fields(secrets[role], ("username", "password"))
        text_value(secrets[role]["username"], 255)
        text_value(secrets[role]["password"], 4096)
    require(secrets["user_a"]["username"].casefold() != secrets["user_b"]["username"].casefold(), "ACCOUNTS_NOT_DISTINCT")
    return secrets


def load_secrets(directory=Path("/run/secrets")):
    return validate({role: load_json(directory / name) for role, name in SECRET_NAMES.items()})


def target_url(value):
    url = text_value(value, 2048)
    try:
        parsed = urlsplit(url)
        require(parsed.scheme == "https" and bool(parsed.hostname)
                and parsed.port in (None, 443) and parsed.username is None
                and parsed.password is None and not parsed.query and not parsed.fragment
                and parsed.path.rstrip("/").endswith("/my-contexts")
                and url == url.strip() and "\\" not in url)
    except ValueError:
        raise SafeError("TARGET_URL_INVALID") from None


def app_id(value):
    require(isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,9}", value))


def conversation_id(value):
    require(re.fullmatch(r"[A-Za-z0-9_-]+", text_value(value, 128)))


def page_count(value):
    positive(value, 200)
    require(value > 20)


def config_schema():
    basic = {"context_title": lambda v: text_value(v, 255), "conversation_id": conversation_id}
    with_answer = {**basic, "answer_id": positive}
    return {
        "target": {"app_url": target_url, "expected_app_id": app_id},
        "fixtures": {
            "populated": {**with_answer, "turn_count": page_count, "note_count": page_count,
                          **{key: lambda v: text_value(v, 1000)
                             for key in ("answer_revision", "answer_marker", "note_marker")}},
            "empty": basic, "other_owned": with_answer, "foreign": with_answer,
        },
    }


def config_issues(config):
    """Aggregate fixed schema paths only; unknown user keys are never echoed."""
    issues = []
    def visit(value, schema, path):
        if isinstance(schema, dict):
            if value is not None and not isinstance(value, dict):
                issues.append({"field": path, "code": "CONFIG_INVALID"})
                return
            value = {} if value is None else value
            if set(value) - set(schema):
                issues.append({"field": path, "code": "CONFIG_UNKNOWN_FIELD"})
            for key, child in schema.items():
                visit(value.get(key), child, key if path == "$" else path + "." + key)
        elif value is None:
            issues.append({"field": path, "code": "CONFIG_MISSING"})
        else:
            try:
                schema(value)
            except (SafeError, TypeError, ValueError):
                issues.append({"field": path, "code": "CONFIG_INVALID"})
    visit(config, config_schema(), "$")
    # Compare only already-valid IDs, avoiding unhashable or missing draft values.
    invalid = {item["field"] for item in issues}
    if isinstance(config, dict) and isinstance(config.get("fixtures"), dict):
        fixtures = config["fixtures"]
        for key, roles in (("conversation_id", ("populated", "empty", "other_owned", "foreign")),
                           ("answer_id", ("populated", "other_owned", "foreign"))):
            seen = set()
            for role in roles:
                path = "fixtures." + role + "." + key
                value = fixtures.get(role)
                if isinstance(value, dict) and path not in invalid and value.get(key) is not None:
                    if value[key] in seen:
                        issues.append({"field": path, "code": "CONFIG_INVALID"})
                    seen.add(value[key])
    return sorted(issues, key=lambda item: (item["field"], item["code"]))


def validate_config(config):
    require(not config_issues(config), "CONFIG_SCHEMA_INVALID")
    return config


def load_config_files(target_path, fixtures_path):
    config, issues = {}, []
    for role, path in (("target", target_path), ("fixtures", fixtures_path)):
        if path is None:
            config[role] = None
            continue
        try:
            config[role] = load_json(path, "CONFIG")
        except SafeError as error:
            issues.append({"field": role, "code": error.code})
    # A malformed/unreadable document has one file-level diagnostic, not fake
    # missing-field findings for content we could not inspect.
    failed = {item["field"] for item in issues}
    issues += [item for item in config_issues(config) if item["field"].split(".")[0] not in failed]
    return config, sorted(issues, key=lambda item: (item["field"], item["code"]))


def encode_config(config):
    validate_config(config)
    payload = json.dumps(config, ensure_ascii=False, separators=(",", ":"))
    require(len(payload.encode("utf-8")) <= MAX_ENVELOPE_BYTES, "CONFIG_SIZE_INVALID")
    return payload


def load_config_stream(stream):
    try:
        raw = stream.read(MAX_ENVELOPE_BYTES + 1)
    except OSError:
        raise SafeError("CONFIG_UNREADABLE") from None
    return validate_config(parse_json(raw, "CONFIG", MAX_ENVELOPE_BYTES))
