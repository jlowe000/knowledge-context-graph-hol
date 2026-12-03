"""Explicit native scenario setup. No Journal DOM is used as a capture oracle.

This module returns private capture data to the host's bounded pipe, never logs it.
Native writes are sent once; ambiguous completion stops the run without replay.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import time
import uuid
from urllib.parse import unquote, urljoin, urlsplit

from contracts import (SafeError, app_id, conversation_id, load_json, parse_json,
                       positive, require, target_url, text_value, validate_config)

HERE = Path(__file__).resolve().parent
ROLES = ("populated", "empty", "other_owned", "foreign")
MAX_SETUP_BYTES = 131072
SETUP_CASES = {"setup.preflight", "setup.populated", "setup.empty", "setup.other_owned", "setup.foreign", "setup.capture"}
SETUP_CODES = {
    "SETUP_TARGET_INVALID", "SETUP_RECIPE_INVALID", "SETUP_INPUT_INVALID", "SETUP_CAPTURE_INVALID",
    "SETUP_ASSET_UNAVAILABLE", "SETUP_ASSET_MISMATCH", "SETUP_UI_UNAVAILABLE", "SETUP_IDENTITY_MISMATCH",
    "SETUP_TITLE_COLLISION", "SETUP_ACTIVATION_INCOMPLETE", "SETUP_BASELINE_NOT_EMPTY", "SETUP_RESPONSE_INVALID",
    "SETUP_MUTATION_UNKNOWN", "SETUP_RECORD_MISMATCH", "SETUP_TRACE_UNAVAILABLE", "SETUP_DEADLINE",
}
COUNTS = {"contexts": 3, "conversations": 4, "ask": 13, "observe": 21}
OPERATION_SEQUENCE = ([("populated", action) for action in ("create", "activate", "start")]
                      + [("populated", "ask")] * 11 + [("populated", "observe")] * 21 + [("empty", "start")]
                      + [(role, action) for role in ("other_owned", "foreign") for action in ("create", "activate", "start", "ask")])


def token_value(value):
    require(isinstance(value, str) and re.fullmatch(r"[a-f0-9]{32}", value), "SETUP_INPUT_INVALID")
    return value


def operation_token(value):
    require(isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value), "SETUP_INPUT_INVALID")
    return value


def recipe():
    data = load_json(HERE / "setup-scenarios.json", "CONFIG")
    require(set(data) == {"version", "purpose", "service", "options", "questions", "other_question", "note_count", "note_template"}, "SETUP_RECIPE_INVALID")
    require(type(data["version"]) is int and data["version"] == 1 and type(data["note_count"]) is int
            and data["note_count"] == 21 and isinstance(data["questions"], list) and len(data["questions"]) == 11, "SETUP_RECIPE_INVALID")
    require(set(data["service"]) == {"title", "question", "clarity", "objective", "person", "role", "organisation", "situation", "unknowns", "constraints", "purpose", "horizon", "topics"}, "SETUP_RECIPE_INVALID")
    require(set(data["options"]) == {"title", "objective", "purpose"}, "SETUP_RECIPE_INVALID")
    require(data["service"]["clarity"] == "emerging" and data["service"]["topics"] == ["Business applications", "Human review", "Data integration"], "SETUP_RECIPE_INVALID")
    for question in data["questions"] + [data["other_question"]]:
        text_value(question, 2000)
    require("{number}" in data["note_template"], "SETUP_RECIPE_INVALID")
    return data


def pack_hash():
    return hashlib.sha256((HERE / "setup-scenarios.json").read_bytes()).hexdigest()


def titles(run_token):
    token_value(run_token)
    pack = recipe()
    return {key: pack["service" if key != "options" else "options"]["title"] + " [test " + run_token + " " + key + "]"
            for key in ("service", "options", "foreign")}


def validate_target(target):
    try:
        require(isinstance(target, dict) and set(target) == {"app_url", "expected_app_id"})
        target_url(target["app_url"])
        app_id(target["expected_app_id"])
    except (SafeError, TypeError, ValueError):
        raise SafeError("SETUP_TARGET_INVALID") from None
    return target


def asset_origin(url):
    try:
        parsed = urlsplit(url)
        require(parsed.scheme in {"https", "http"} and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None and not parsed.query and not parsed.fragment,
                "SETUP_ASSET_UNAVAILABLE")
        port = parsed.port if parsed.port is not None else (443 if parsed.scheme == "https" else 80)
        return parsed.scheme, parsed.hostname.casefold(), port
    except ValueError:
        raise SafeError("SETUP_ASSET_UNAVAILABLE") from None


def setup_input(target, run_token):
    validate_target(target)
    return {"target": target, "run_token": token_value(run_token), "pack_sha256": pack_hash()}


def load_setup_stream(stream):
    raw = stream.read(MAX_SETUP_BYTES + 1)
    data = parse_json(raw, "CONFIG", MAX_SETUP_BYTES)
    require(isinstance(data, dict) and set(data) == {"target", "run_token", "pack_sha256"}, "SETUP_INPUT_INVALID")
    require(data == setup_input(data["target"], data["run_token"]), "SETUP_INPUT_INVALID")
    return data


def new_capture(run_token):
    return {"run_token": token_value(run_token), "pack_sha256": pack_hash(), "state": "not_started",
            "contexts": {}, "conversations": {}, "operations": []}


def validate_capture(value, run_token, complete=False):
    """Accept identifiers/operation metadata only, never response bodies or URLs."""
    try:
        require(isinstance(value, dict) and set(value) == {"run_token", "pack_sha256", "state", "contexts", "conversations", "operations"})
        require(value["run_token"] == token_value(run_token) and value["pack_sha256"] == pack_hash())
        require(value["state"] in {"not_started", "partial", "unknown", "complete"})
        require(isinstance(value["contexts"], dict) and set(value["contexts"]) <= {"service", "options", "foreign"})
        for cid in value["contexts"].values():
            conversation_id(cid)
        require(len(set(value["contexts"].values())) == len(value["contexts"]))
        require(isinstance(value["conversations"], dict) and set(value["conversations"]) <= set(ROLES))
        for sid in value["conversations"].values():
            conversation_id(sid)
        require(len(set(value["conversations"].values())) == len(value["conversations"]))
        require(isinstance(value["operations"], list) and len(value["operations"]) <= 44)
        seen_tokens, seen_ids = set(), set()
        counts = {key: 0 for key in COUNTS}
        contexts, conversations = {}, {}
        for index, item in enumerate(value["operations"]):
            require(isinstance(item, dict) and set(item) == {"role", "action", "token", "status", "ids"})
            require(item["role"] in ROLES and item["action"] in {"create", "activate", "start", "ask", "observe"})
            require(item["status"] in {"confirmed", "unknown"})
            require((item["role"], item["action"]) == OPERATION_SEQUENCE[index])
            require(item["status"] == "confirmed" or index == len(value["operations"]) - 1)
            operation_token(item["token"])
            require(item["token"] not in seen_tokens)
            seen_tokens.add(item["token"])
            require(isinstance(item["ids"], list) and len(item["ids"]) <= 2)
            require(len(item["ids"]) == (2 if item["action"] == "ask" else 1) if item["status"] == "confirmed" else not item["ids"])
            for identifier in item["ids"]:
                if item["action"] in {"ask", "observe"}:
                    positive(identifier)
                    identity = ("turn" if item["action"] == "ask" else "note", identifier)
                else:
                    conversation_id(identifier)
                    identity = (item["action"], identifier)
                require(identity not in seen_ids)
                seen_ids.add(identity)
            if item["action"] in counts:
                counts[item["action"]] += 1
            if item["status"] == "confirmed":
                context_key = {"populated": "service", "empty": "service", "other_owned": "options", "foreign": "foreign"}[item["role"]]
                if item["action"] == "create":
                    contexts[context_key] = item["ids"][0]
                elif item["action"] == "activate":
                    require(item["ids"] == [contexts[context_key]])
                elif item["action"] == "start":
                    require(context_key in contexts)
                    conversations[item["role"]] = item["ids"][0]
                elif item["action"] == "ask":
                    require(item["ids"][0] < item["ids"][1])
        require(contexts == value["contexts"] and conversations == value["conversations"])
        if not value["operations"]:
            require(value["state"] == "not_started")
        elif value["operations"][-1]["status"] == "unknown":
            require(value["state"] == "unknown")
        else:
            require(value["state"] in {"partial", "complete"})
        require(counts["ask"] <= 13 and counts["observe"] <= 21)
        if complete:
            require(value["state"] == "complete" and set(value["contexts"]) == {"service", "options", "foreign"}
                    and set(value["conversations"]) == set(ROLES))
            require(len(value["operations"]) == 44 and all(x["status"] == "confirmed" for x in value["operations"]))
            require(counts["ask"] == 13 and counts["observe"] == 21)
            from collections import Counter
            actual = Counter((x["role"], x["action"]) for x in value["operations"])
            expected = Counter({("populated", "create"): 1, ("populated", "activate"): 1, ("populated", "start"): 1,
                                ("populated", "ask"): 11, ("populated", "observe"): 21, ("empty", "start"): 1})
            for role in ("other_owned", "foreign"):
                expected.update({(role, action): 1 for action in ("create", "activate", "start", "ask")})
            require(actual == expected)
    except (SafeError, ValueError, TypeError, KeyError):
        raise SafeError("SETUP_CAPTURE_INVALID") from None
    return value


class Ledger:
    def __init__(self, capture):
        self.capture = capture
        self.deadline = time.monotonic() + 3500

    def begin(self, role, action, token=None):
        require(time.monotonic() < self.deadline, "SETUP_DEADLINE")
        item = {"role": role, "action": action, "token": operation_token(token or uuid.uuid4().hex), "status": "unknown", "ids": []}
        self.capture["operations"].append(item)
        self.capture["state"] = "unknown"
        return item

    def confirm(self, item, ids):
        item.update(status="confirmed", ids=ids)
        self.capture["state"] = "partial"


def marker(body):
    require(isinstance(body, str), "SETUP_RESPONSE_INVALID")
    # The maintained UI renders JSON leaf values, excluding collapsed citation/path
    # metadata. Select from those values, not JSON punctuation absent from the UI.
    parsed_json = True
    try:
        parsed = json.loads(re.sub(r"\s*`{3}$", "", re.sub(r"^`{3}(?:json)?\s*", "", body.strip(), flags=re.I)))
    except (ValueError, TypeError):
        parsed = None
        parsed_json = False
    texts = []
    def collect(value, depth=0):
        if isinstance(value, str):
            texts.append(value)
        elif depth <= 5 and isinstance(value, (dict, list)):
            for child in value.values() if isinstance(value, dict) else value:
                collect(child, depth + 1)
    if isinstance(parsed, dict):
        collect({key: value for key, value in parsed.items() if key not in {"citations", "graph_paths"}})
    elif isinstance(parsed, list):
        collect(parsed)
    elif not parsed_json:
        texts.append(body)
    candidates = [" ".join(text.split()) for text in texts]
    for candidate in candidates:
        candidate = candidate.strip()[:160]
        if len(candidate) >= 12:
            text_value(candidate, 1000)
            return candidate
    raise SafeError("SETUP_RESPONSE_INVALID")


class NativeApp:
    """The supported native forms plus the existing authenticated callback."""
    def __init__(self, driver, target, runtime, origin_check=None):
        self.driver, self.target, self.rt = driver, target, runtime
        self.origin_check = origin_check or runtime.same_origin
        self.overviews = {}
        self.asset_url = None
        self.expected_user = None
        self.library = None

    def identity(self):
        if self.library is not None:
            self.library.check(self.driver, self.target)
        self.origin_check(self.driver, self.target)
        require(self.driver.execute_script("return location.origin === new URL(arguments[0]).origin", self.target["app_url"]), "SETUP_IDENTITY_MISMATCH")
        require(str(self.driver.execute_script("return apex.env.APP_ID")) == self.target["expected_app_id"], "SETUP_IDENTITY_MISMATCH")
        actual = self.driver.execute_script("return apex.env.APP_USER")
        require(isinstance(actual, str) and self.expected_user is not None
                and actual.casefold() == self.expected_user.casefold(), "SETUP_IDENTITY_MISMATCH")

    def login(self, account):
        self.expected_user = account["username"]
        self.driver.set_page_load_timeout(180)
        def capture_icon(driver):
            self.asset_url = driver.execute_script("""
              const urls=[...document.querySelectorAll('[src],link[href]')].map(e=>e.src||e.href)
                .filter(v=>{try{return new URL(v).pathname.endsWith('/icons/app-icon-512.png')}catch(_){return false}});
              return [...new Set(urls)];
            """)
            require(isinstance(self.asset_url, list) and len(self.asset_url) == 1, "SETUP_ASSET_UNAVAILABLE")
            require(asset_origin(self.asset_url[0]) == asset_origin(self.target["app_url"]), "SETUP_ASSET_UNAVAILABLE")
            self.asset_url = urljoin(self.asset_url[0], "../explorer.js")
        self.library = None
        self.library = self.rt.login(self.driver, self.target, account, pre_login=capture_icon, origin_check=self.origin_check)
        self.identity()
        require(asset_origin(self.asset_url) == asset_origin(self.target["app_url"]), "SETUP_ASSET_UNAVAILABLE")
        self.driver.set_script_timeout(30)
        digest = self.driver.execute_async_script("""
          const done=arguments[arguments.length-1];
          fetch(arguments[0],{cache:'no-store',redirect:'error',credentials:'same-origin'})
            .then(r=>{if(!r.ok)throw Error();return r.arrayBuffer()})
            .then(b=>crypto.subtle.digest('SHA-256',b))
            .then(b=>done([...new Uint8Array(b)].map(x=>x.toString(16).padStart(2,'0')).join('')),()=>done(null));
        """, self.asset_url)
        expected = json.loads((HERE / "assets/source-manifest.json").read_text())["explorer_sha256"]
        require(digest == expected, "SETUP_ASSET_MISMATCH")
        self.button("Create context", click=False)

    def button(self, label, click=True):
        buttons = self.rt.wait(self.driver, lambda d: [e for e in d.find_elements("xpath", "//button|//a")
                               if e.text.strip() == label and e.is_displayed() and e.is_enabled()], "SETUP_UI_UNAVAILABLE")
        require(len(buttons) == 1, "SETUP_UI_UNAVAILABLE")
        if click:
            self.identity()
            buttons[0].click()
        return buttons[0]

    def value(self, name):
        return self.rt.element(self.driver, name).get_attribute("value")

    def create(self, fields, title, role, ledger, context_key):
        require(self.library is not None, "LOGIN_FAILED")
        self.library.open(self.driver, self.target)
        self.identity()
        search = self.rt.element(self.driver, "P10_SEARCH")
        search.clear()
        search.send_keys(title)
        self.button("Search")
        self.rt.wait_search_result(self.driver, search, title, self.library, self.target)
        require(not [e for e in self.driver.find_elements("tag name", "a") if e.text == title], "SETUP_TITLE_COLLISION")
        self.button("Create context")
        self.rt.wait(self.driver, lambda d: d.find_elements("id", "P11_TITLE"), "SETUP_UI_UNAVAILABLE")
        self.identity()
        require(not self.value("P11_CONTEXT_ID"), "SETUP_IDENTITY_MISMATCH")
        names = {"title": title, **{key: value for key, value in fields.items() if key != "title"}}
        # Public APEX item API sets editable fields only, never IDs/tokens/checksums.
        self.driver.execute_script("""
          for(const [key,value] of Object.entries(arguments[0])) {
            apex.item('P11_'+key.toUpperCase()).setValue(value);
          }
        """, names)
        require(self.value("P11_TITLE") == title and self.value("P11_QUESTION") == fields["question"], "SETUP_RESPONSE_INVALID")
        operation = ledger.begin(role, "create", self.value("P11_TOKEN"))
        self.button("Save draft")
        self.rt.wait(self.driver, lambda d: d.find_elements("id", "P13_CONTEXT_ID"), "SETUP_MUTATION_UNKNOWN")
        self.identity()
        cid = self.value("P13_CONTEXT_ID")
        conversation_id(cid)
        require(cid not in ledger.capture["contexts"].values(), "SETUP_RECORD_MISMATCH")
        ledger.capture["contexts"][context_key] = cid
        ledger.confirm(operation, [cid])
        version = self.value("P13_VERSION")
        overview = self.driver.current_url
        self.button("Review and Apply")
        frames = self.rt.wait(self.driver, lambda d: d.find_elements("css selector", "iframe"), "SETUP_UI_UNAVAILABLE")
        require(len(frames) == 1, "SETUP_UI_UNAVAILABLE")
        self.driver.switch_to.frame(frames[0])
        try:
            self.rt.wait(self.driver, lambda d: d.find_elements("id", "P12_CONTEXT_ID"), "SETUP_UI_UNAVAILABLE")
            self.identity()
            require(self.value("P12_CONTEXT_ID") == cid and self.value("P12_VERSION") == version and self.value("P12_TOKEN"), "SETUP_ACTIVATION_INCOMPLETE")
            shown = self.driver.execute_script("""
              const out={};for(const row of document.querySelectorAll('tr')) {
                const cells=[...row.querySelectorAll('td')];
                if(cells.length===4)out[cells[0].textContent.trim()]=cells[2].textContent.trim();
              } return out;
            """)
            labels = {"Question": "question", "Objective clarity": "clarity", "Objective": "objective",
                      "Person": "person", "Role": "role", "Organisation": "organisation", "Known situation": "situation",
                      "Learning purpose": "purpose", "Time horizon": "horizon"}
            for label, key in labels.items():
                require(" ".join(str(shown.get(label, "")).split()) == " ".join(fields[key].split()), "SETUP_ACTIVATION_INCOMPLETE")
            try:
                require(json.loads(shown["Unknowns"]) == fields["unknowns"].splitlines()
                        and json.loads(shown["Explicit constraints"]) == fields["constraints"].splitlines()
                        and set(json.loads(shown["Topics (learning focus)"])) == set(fields["topics"]), "SETUP_ACTIVATION_INCOMPLETE")
            except (KeyError, ValueError, TypeError):
                raise SafeError("SETUP_ACTIVATION_INCOMPLETE") from None
            operation = ledger.begin(role, "activate", self.value("P12_TOKEN"))
            self.button("Apply reviewed context")
        finally:
            self.driver.switch_to.default_content()
        self.rt.wait(self.driver, lambda d: not d.find_elements("css selector", "iframe")
                     and d.find_elements("id", "P13_HEAD") and self.value("P13_CONTEXT_ID") == cid
                     and self.value("P13_LIFECYCLE") == "ACTIVE" and self.value("P13_HEAD"), "SETUP_MUTATION_UNKNOWN")
        self.identity()
        require(self.value("P13_CONTEXT_ID") == cid and self.value("P13_LIFECYCLE") == "ACTIVE" and self.value("P13_HEAD"), "SETUP_ACTIVATION_INCOMPLETE")
        ledger.confirm(operation, [cid])
        self.overviews[cid] = overview
        return cid, self.value("P13_HEAD")

    def start(self, context_id, revision, title, role, ledger):
        self.driver.get(self.overviews[context_id])
        self.rt.wait(self.driver, lambda d: d.find_elements("id", "P13_CONTEXT_ID"), "SETUP_UI_UNAVAILABLE")
        require(self.value("P13_CONTEXT_ID") == context_id, "SETUP_IDENTITY_MISMATCH")
        operation = ledger.begin(role, "start", self.value("P13_TOKEN"))
        self.button("Start a new conversation")
        self.rt.wait(self.driver, lambda d: d.find_elements("id", "P1_SESSION_ID"), "SETUP_MUTATION_UNKNOWN")
        self.identity()
        sid = self.value("P1_SESSION_ID")
        conversation_id(sid)
        require(sid not in ledger.capture["conversations"].values(), "SETUP_RECORD_MISMATCH")
        ledger.capture["conversations"][role] = sid
        ledger.confirm(operation, [sid])
        data = self.call("state", sid)
        assert_state(data, sid, context_id, revision, title)
        require(data.get("turns") == [] and data.get("observations") == [], "SETUP_BASELINE_NOT_EMPTY")
        return sid, data["personal"]["title"]

    def call(self, action, sid, text="", mode="", next_step="", token=""):
        require(action in {"state", "ask", "observe", "history", "observations", "trace"}, "SETUP_INPUT_INVALID")
        self.identity()
        self.driver.set_script_timeout(180 if action == "ask" else 30)
        try:
            result = self.driver.execute_async_script("""
              const done=arguments[arguments.length-1];
              apex.server.process('KCV_EXPLORER', {x01:arguments[0],x02:arguments[1],x03:arguments[2],
                x04:arguments[3],x05:arguments[4],x06:arguments[5]}, {dataType:'json'})
                .then(data=>done(data),()=>done(null));
            """, action, sid, str(text), mode, next_step, token)
        except Exception:
            raise SafeError("SETUP_MUTATION_UNKNOWN" if action in {"ask", "observe"} else "SETUP_RESPONSE_INVALID") from None
        require(isinstance(result, dict) and result.get("ok") is True, "SETUP_MUTATION_UNKNOWN" if action in {"ask", "observe"} else "SETUP_RESPONSE_INVALID")
        return result

    def visible(self, context_id, sessions):
        self.driver.get(self.overviews[context_id])
        self.rt.wait(self.driver, lambda d: d.find_elements("id", "P13_CONTEXT_ID"))
        self.identity()
        require(self.value("P13_CONTEXT_ID") == context_id, "SETUP_IDENTITY_MISMATCH")
        links = [unquote(e.get_attribute("href") or "") for e in self.driver.find_elements("link text", "Open conversation")]
        for sid in sessions:
            require(sum(bool(re.search(r"(?<![A-Za-z0-9_-])" + re.escape(sid) + r"(?![A-Za-z0-9_-])", href)) for href in links) == 1,
                    "SETUP_RECORD_MISMATCH")


def assert_state(data, sid, cid, revision, title):
    state = data.get("state", {})
    require(state.get("scenario_session") == sid and state.get("personal_context_id") == cid
            and state.get("context_revision") == revision and state.get("latest_revision") == revision,
            "SETUP_IDENTITY_MISMATCH")
    require(state.get("operation_pending") is False and state.get("model_reset_pending") is False
            and state.get("read_only") is False, "SETUP_MUTATION_UNKNOWN")
    require(data.get("personal", {}).get("title") == title, "SETUP_RECORD_MISMATCH")


def row_ids(rows, key):
    require(isinstance(rows, list) and len(rows) <= 20, "SETUP_RESPONSE_INVALID")
    ids = []
    for row in rows:
        require(isinstance(row, dict), "SETUP_RESPONSE_INVALID")
        positive(row.get(key))
        ids.append(row[key])
    require(len(set(ids)) == len(ids), "SETUP_RECORD_MISMATCH")
    return set(ids)


def read_pages(app, sid, action, key):
    rows, seen, cursor = [], set(), ""
    field = "turns" if action == "history" else "observations"
    for _ in range(11):
        page = app.call(action, sid, cursor).get(field)
        ids = row_ids(page, key)
        require(not ids.intersection(seen), "SETUP_RECORD_MISMATCH")
        if cursor:
            require(all(i < cursor for i in ids), "SETUP_RECORD_MISMATCH")
        rows.extend(page)
        seen.update(ids)
        require(len(rows) <= 200, "SETUP_RECORD_MISMATCH")
        if len(page) < 20:
            return rows
        cursor = min(ids)
    raise SafeError("SETUP_RECORD_MISMATCH")


def populate(app, sid, cid, revision, title, role, questions, notes, ledger):
    turns, observations = {}, {}
    last_answer, last_note = None, None
    for action, values in (("ask", questions), ("observe", notes)):
        for content in values:
            operation = ledger.begin(role, action)
            data = app.call(action, sid, content, "question" if action == "ask" else "other", "", operation["token"])
            assert_state(data, sid, cid, revision, title)
            rows = data.get("turns" if action == "ask" else "observations")
            key = "turn_id" if action == "ask" else "observation_id"
            existing = turns if action == "ask" else observations
            ids = row_ids(rows, key)
            fresh = [row for row in rows if row[key] not in existing]
            if action == "ask":
                require(len(fresh) == 2 and [r.get("role") for r in sorted(fresh, key=lambda x: x[key])] == ["user", "assistant"], "SETUP_RECORD_MISMATCH")
                require(all(r.get("revision_id") == revision for r in fresh), "SETUP_RECORD_MISMATCH")
                user, answer = sorted(fresh, key=lambda x: x[key])
                require(user.get("body") == content and answer.get("response_status") == "COMPLETED" and answer.get("body"), "SETUP_RESPONSE_INVALID")
                last_answer = answer
            else:
                require(len(fresh) == 1 and fresh[0].get("observation") == content and fresh[0].get("revision") == revision
                        and fresh[0].get("method") == "other", "SETUP_RECORD_MISMATCH")
                last_note = fresh[0]
            existing.update({row[key]: row for row in fresh})
            ledger.confirm(operation, sorted(row[key] for row in fresh))
    saved_turns = read_pages(app, sid, "history", "turn_id")
    saved_notes = read_pages(app, sid, "observations", "observation_id")
    require({r["turn_id"]: r for r in saved_turns} == turns and {r["observation_id"]: r for r in saved_notes} == observations,
            "SETUP_RECORD_MISMATCH")
    fixture = {"context_title": title, "conversation_id": sid}
    if last_answer:
        trace = app.call("trace", sid, last_answer["turn_id"]).get("trace", {})
        require(trace.get("availability") == "RECORDED" and trace.get("status") == "COMPLETED"
                and trace.get("revision_id") == revision and trace.get("execution_id"), "SETUP_TRACE_UNAVAILABLE")
        latest = app.call("history", sid).get("turns")
        require(last_answer["turn_id"] in row_ids(latest, "turn_id"), "SETUP_RECORD_MISMATCH")
        fixture["answer_id"] = last_answer["turn_id"]
    if role == "populated":
        require(len(turns) == 22 and len(observations) == 21 and last_note, "SETUP_RECORD_MISMATCH")
        fixture.update(turn_count=len(turns), note_count=len(observations), answer_revision=revision,
                       answer_marker=marker(last_answer["body"]), note_marker=marker(last_note["observation"]))
    return fixture


def execute(target, accounts, run_token, runtime, capture, app_factory=NativeApp):
    pack = recipe()
    planned = titles(run_token)
    ledger, fixtures = Ledger(capture), {}
    # B is validated before any A creation, then rechecked before B's own writes.
    with runtime.browser_session() as driver:
        app_factory(driver, target, runtime).login(accounts["user_b"])
    with runtime.browser_session() as driver:
        app = app_factory(driver, target, runtime)
        app.login(accounts["user_a"])
        fields = pack["service"]
        cid, revision = app.create(fields, planned["service"], "populated", ledger, "service")
        sid, title = app.start(cid, revision, planned["service"], "populated", ledger)
        notes = [pack["note_template"].format(number=i) for i in range(1, 22)]
        fixtures["populated"] = populate(app, sid, cid, revision, title, "populated", pack["questions"], notes, ledger)
        empty, title = app.start(cid, revision, planned["service"], "empty", ledger)
        fixtures["empty"] = populate(app, empty, cid, revision, title, "empty", [], [], ledger)
        app.visible(cid, [sid, empty])
        fields = {**pack["service"], **pack["options"]}
        cid, revision = app.create(fields, planned["options"], "other_owned", ledger, "options")
        sid, title = app.start(cid, revision, planned["options"], "other_owned", ledger)
        fixtures["other_owned"] = populate(app, sid, cid, revision, title, "other_owned", [pack["other_question"]], [], ledger)
        app.visible(cid, [sid])
    with runtime.browser_session() as driver:
        app = app_factory(driver, target, runtime)
        app.login(accounts["user_b"])
        cid, revision = app.create(pack["service"], planned["foreign"], "foreign", ledger, "foreign")
        sid, title = app.start(cid, revision, planned["foreign"], "foreign", ledger)
        fixtures["foreign"] = populate(app, sid, cid, revision, title, "foreign", [pack["questions"][0]], [], ledger)
        app.visible(cid, [sid])
    # Target was validated at the private input boundary. A canonical placeholder
    # here validates only the fixture schema and also supports the loopback harness.
    validate_config({"target": {"app_url": "https://example.invalid/my-contexts", "expected_app_id": "1"}, "fixtures": fixtures})
    capture["state"] = "complete"
    validate_capture(capture, run_token, complete=True)
    return fixtures
