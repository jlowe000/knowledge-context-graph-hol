"""Network-isolated fake APEX server for the real native Selenium setup adapter.

The fake application owns IDs, authorization, page transitions and durable rows;
it does not manufacture a ready fixture manifest for the code under test.
"""
from __future__ import annotations

from copy import deepcopy
from html import escape
import http.server
from http.cookies import SimpleCookie
import json
from pathlib import Path
import threading
import uuid
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from contracts import SafeError, require, validate_config
from setup_journal import execute, new_capture, validate_capture

HERE = Path(__file__).resolve().parent
ACCOUNTS = {"user_a": {"username": "synthetic-a", "password": "fixture-a"},
            "user_b": {"username": "synthetic-b", "password": "fixture-b"}}


class FakeApex:
    def __init__(self, fail_ask=0):
        self.contexts, self.sessions, self.tokens = {}, {}, set()
        self.next_id, self.ask_count, self.note_count = 100, 0, 0
        self.fail_ask = fail_ask

    def identifier(self, prefix=""):
        self.next_id += 1
        return prefix + str(self.next_id) if prefix else self.next_id

    def owner_context(self, owner, cid):
        value = self.contexts.get(cid)
        require(value is not None and value["owner"] == owner, "SETUP_IDENTITY_MISMATCH")
        return value

    def state(self, sid):
        session = self.sessions[sid]
        context = self.contexts[session["context"]]
        fields = context["fields"]
        return {"ok": True, "state": {"scenario_session": sid, "conversation_id": "PROVIDER-" + sid,
                "personal_context_id": session["context"], "context_revision": context["revision"],
                "latest_revision": context["revision"], "operation_pending": False, "model_reset_pending": False,
                "read_only": False, "context": {"id": session["context"], "question": fields["question"],
                "objective": fields["objective"], "objective_clarity": "emerging", "topic_preferences": {}}},
                "personal": {"title": fields["title"], "overview_url": "/overview?cid=" + session["context"], "edit_url": "/unused"},
                "turns": deepcopy(session["turns"][-20:]), "observations": deepcopy(session["notes"][-20:][::-1]),
                "packet": {}, "sources": [], "topics": []}

    def callback(self, owner, args):
        action, sid = args.get("x01"), args.get("x02")
        session = self.sessions.get(sid)
        if not session or session["owner"] != owner:
            return {"ok": False, "error": "Synthetic ownership denial", "error_code": -20241}
        context = self.owner_context(owner, session["context"])
        if action in {"ask", "observe"}:
            token = args.get("x06")
            require(token and token not in self.tokens, "SETUP_RESPONSE_INVALID")
            self.tokens.add(token)
            if action == "ask":
                require(args.get("x04") == "question", "SETUP_RESPONSE_INVALID")
                self.ask_count += 1
                session["turns"].append({"turn_id": self.identifier(), "role": "user", "body": args["x03"], "revision_id": context["revision"], "response_status": None})
                if self.ask_count == self.fail_ask:
                    # Server committed a user turn, then completion was lost. No retry.
                    return {"ok": False, "error": "Synthetic lost completion", "error_code": -20199}
                answer = self.identifier()
                body = json.dumps(["Shared  synthetic booking explanation"] if self.ask_count == 11 else {"answer": "Shared  synthetic booking explanation"})
                if self.ask_count % 2 == 0:
                    body = "```json\n" + body + "\n```"
                session["turns"].append({"turn_id": answer, "role": "assistant", "body": body,
                    "revision_id": context["revision"], "response_status": "COMPLETED"})
            else:
                require(args.get("x04") == "other" and not args.get("x05"), "SETUP_RESPONSE_INVALID")
                self.note_count += 1
                session["notes"].append({"observation_id": self.identifier(), "revision": context["revision"],
                    "method": "other", "observation": args["x03"], "next_step": None})
            return self.state(sid)
        if action in {"state", "open_personal"}:
            return self.state(sid)
        if action in {"history", "observations"}:
            rows = session["turns"] if action == "history" else session["notes"]
            key = "turn_id" if action == "history" else "observation_id"
            cursor = args.get("x03")
            if cursor and not any(r[key] == int(cursor) for r in rows):
                return {"ok": False, "error": "Synthetic cursor denial", "error_code": -20244}
            rows = [row for row in rows if not cursor or row[key] < int(cursor)][-20:]
            return {"ok": True, "turns" if action == "history" else "observations": deepcopy(rows if action == "history" else rows[::-1])}
        if action == "trace":
            answer = next((r for r in session["turns"] if r["turn_id"] == int(args["x03"]) and r["role"] == "assistant"), None)
            if not answer:
                return {"ok": False, "error": "Synthetic missing saved trace", "error_code": 100}
            return {"ok": True, "trace": {"availability": "RECORDED", "status": "COMPLETED", "revision_id": context["revision"],
                    "execution_id": "EXEC-" + str(answer["turn_id"]), "question": "Synthetic question", "mode": "question",
                    "tool_calls": [], "citations": [], "citation_parse_status": "PARSED", "started_at": "synthetic recorded time",
                    "context": {"objective": "Synthetic framing"}}}
        return {"ok": False, "error": "Synthetic invalid action", "error_code": -20131}


class SetupServer:
    def __init__(self, fail_ask=0):
        self.app = FakeApex(fail_ask)
        self.auth_sessions = {}
        self.library_rejections = 0
        self.library_visits = 0

    def __enter__(self):
        app = self.app
        server = self
        home = (HERE / "assets/home.html").read_text(encoding="utf-8")
        digest = json.loads((HERE / "assets/source-manifest.json").read_text())["explorer_sha256"][:12]
        shim = """window.apex={env:{APP_ID:'123',APP_SESSION:'fixture'},
          item:id=>({getValue:()=>document.getElementById(id)?.value||'',setValue:v=>{document.getElementById(id).value=Array.isArray(v)?JSON.stringify(v):v;}}),
          server:{process:(_name,args)=>{
            const pending=fetch('/callback',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(args)})
              .then(async response=>({status:response.status,responseText:await response.text()}));
            // APEX exposes jQuery-style failure arguments; a native Promise's
            // single rejection value would conceal the actual transport contract.
            return {then:(resolve,reject)=>pending.then(request=>{
              try {request.responseJSON=JSON.parse(request.responseText);}
              catch(error) {return reject(request,'parsererror',error);}
              if(request.status<200 || request.status>=300) return reject(request,'error','HTTP');
              const data=request.responseJSON;
              if(data && typeof data.error==='string') return reject(request,'APEX',data.error);
              return resolve(data);
            },error=>reject({status:0},'error',error))};
          }}};"""
        def hidden(name, value):
            return '<input type="hidden" id="' + name + '" name="' + name + '" value="' + escape(str(value), quote=True) + '">'
        def page(body, page_id="10"):
            return ('<!doctype html><html><head><meta charset="utf-8"><script src="/shim.js"></script></head><body>'
                    + hidden("pFlowId", "123") + hidden("pFlowStepId", page_id) + body + '</body></html>')
        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *_args):
                pass

            def session(self):
                cookie = SimpleCookie(self.headers.get("Cookie", ""))
                return cookie["account"].value if "account" in cookie else None

            def owner(self):
                return server.auth_sessions.get(self.session())

            def send(self, content, kind="text/html"):
                self.send_response(200)
                self.send_header("Content-Type", kind + "; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content if isinstance(content, bytes) else content.encode("utf-8"))

            def redirect(self, where, cookie=None):
                self.send_response(303)
                self.send_header("Location", where)
                if cookie:
                    self.send_header("Set-Cookie", "account=" + cookie + "; HttpOnly; SameSite=Strict")
                self.end_headers()

            def do_GET(self):
                path = urlsplit(self.path).path
                query = parse_qs(urlsplit(self.path).query)
                owner = self.owner()
                try:
                    if path == "/shim.js":
                        script = shim.replace("APP_SESSION:'fixture'", "APP_SESSION:" + json.dumps(self.session() if owner else "")
                                              + ",APP_USER:" + json.dumps(ACCOUNTS[owner]["username"] if owner else "NOBODY"))
                        return self.send(script, "text/javascript")
                    if path == "/files/explorer.js":
                        return self.send((HERE / "assets/explorer.js").read_bytes(), "text/javascript")
                    if path == "/files/explorer.css":
                        return self.send((HERE / "assets/explorer.css").read_bytes(), "text/css")
                    if path.endswith("/icons/app-icon-512.png"):
                        return self.send(b"", "image/png")
                    # APEX need not rejoin an authenticated session from the
                    # session-free entry URL. Model that exact regression even
                    # when this browser still has an authentication cookie.
                    missing_session = path == "/my-contexts" and query.get("session", [None])[0] != self.session()
                    if not owner or missing_session:
                        if owner and missing_session:
                            server.library_rejections += 1
                        return self.send(page('<img src="/files/icons/app-icon-512.png"><form method="post" action="/login">'
                          '<input id="P9999_USERNAME" name="username"><input id="P9999_PASSWORD" name="password" type="password"><button>Sign In</button></form>', "9999"))
                    if path == "/my-contexts":
                        server.library_visits += 1
                        search = query.get("search", [""])[0]
                        links = ''.join('<a href="/overview?cid=' + cid + '">' + escape(c["fields"]["title"]) + '</a>' for cid, c in app.contexts.items()
                                        if c["owner"] == owner and (not search or search in c["fields"]["title"]))
                        # Native APEX submission can leave the old complete DOM
                        # visible after click, then replace it asynchronously.
                        submit = 'event.preventDefault();const form=this;setTimeout(()=>form.submit(),500);return false;'
                        return self.send(page('<form id="context-search" onsubmit="' + submit + '">' + hidden("session", self.session()) + '<input id="P10_SEARCH" name="search" value="' + escape(search, quote=True) + '"><button>Search</button></form>'
                                              '<a href="/editor">Create context</a>' + links))
                    if path == "/editor":
                        fields = ["TITLE", "QUESTION", "CLARITY", "OBJECTIVE", "PERSON", "ROLE", "ORGANISATION", "SITUATION", "UNKNOWNS", "CONSTRAINTS", "PURPOSE", "HORIZON", "TOPICS"]
                        form = '<form method="post" action="/draft">' + hidden("P11_CONTEXT_ID", "") + hidden("P11_TOKEN", uuid.uuid4().hex)
                        form += ''.join('<textarea id="P11_' + key + '" name="P11_' + key + '"></textarea>' for key in fields)
                        return self.send(page(form + '<button>Save draft</button></form>', "11"))
                    cid = query.get("cid", [""])[0]
                    if path in {"/overview", "/review"}:
                        context = app.owner_context(owner, cid)
                        if path == "/overview":
                            body = hidden("P13_CONTEXT_ID", cid) + hidden("P13_VERSION", "1") + hidden("P13_TOKEN", uuid.uuid4().hex) + hidden("P13_LIFECYCLE", "ACTIVE" if context["revision"] else "DRAFT") + hidden("P13_HEAD", context["revision"] or "")
                            body += '<button onclick="const f=document.createElement(\'iframe\');f.src=\'/review?cid=' + cid + '\';document.body.append(f)">Review and Apply</button>'
                            if context["revision"]:
                                body += '<form method="post" action="/start">' + hidden("cid", cid) + '<button>Start a new conversation</button></form>'
                            body += ''.join('<a href="/explore?sid=' + sid + '">Open conversation</a>' for sid, s in list(app.sessions.items())[-20:] if s["context"] == cid)
                            return self.send(page(body, "13"))
                        labels = {"Question": "question", "Objective clarity": "clarity", "Objective": "objective", "Person": "person",
                                  "Role": "role", "Organisation": "organisation", "Known situation": "situation", "Learning purpose": "purpose", "Time horizon": "horizon"}
                        after = {label: context["fields"][key] for label, key in labels.items()}
                        after["Unknowns"] = json.dumps(context["fields"]["unknowns"].splitlines())
                        after["Explicit constraints"] = json.dumps(context["fields"]["constraints"].splitlines())
                        after["Topics (learning focus)"] = json.dumps({topic: 1 for topic in json.loads(context["fields"]["topics"])})
                        body = '<table>' + ''.join('<tr><td>' + label + '</td><td></td><td>' + escape(value) + '</td><td>Changed</td></tr>' for label, value in after.items()) + '</table>'
                        body += '<form method="post" action="/apply">' + hidden("P12_CONTEXT_ID", cid) + hidden("P12_VERSION", "1") + hidden("P12_TOKEN", "preview-" + cid) + '<button>Apply reviewed context</button></form>'
                        return self.send(page(body, "12"))
                    if path == "/explore":
                        sid = query.get("sid", [""])[0]
                        require(app.sessions[sid]["owner"] == owner, "SETUP_IDENTITY_MISMATCH")
                        body = hidden("P1_SESSION_ID", sid) + home + '<script src="/files/explorer.js?v=' + digest + '"></script>'
                        return self.send(page(body, "1"))
                    self.send_error(404)
                except Exception:
                    self.send_error(400)

            def do_POST(self):
                raw = self.rfile.read(int(self.headers.get("Content-Length", "0")))
                owner = self.owner()
                try:
                    if self.path == "/callback":
                        return self.send(json.dumps(app.callback(owner, json.loads(raw))), "application/json")
                    form = {k: v[0] for k, v in parse_qs(raw.decode(), keep_blank_values=True).items()}
                    if self.path == "/login":
                        matched = next((role for role, account in ACCOUNTS.items() if form == account), None)
                        require(matched, "LOGIN_FAILED")
                        token = uuid.uuid4().hex
                        server.auth_sessions[token] = matched
                        return self.redirect("/my-contexts?session=" + token, token)
                    require(owner, "LOGIN_FAILED")
                    if self.path == "/draft":
                        require(form.get("P11_CONTEXT_ID") == "", "SETUP_IDENTITY_MISMATCH")
                        fields = {key[4:].lower(): value for key, value in form.items() if key not in {"P11_CONTEXT_ID", "P11_TOKEN"}}
                        require(fields["clarity"] == "emerging" and json.loads(fields["topics"]) == ["Business applications", "Human review", "Data integration"], "SETUP_RESPONSE_INVALID")
                        require(not any(c["fields"]["title"] == fields["title"] for c in app.contexts.values()), "SETUP_TITLE_COLLISION")
                        cid = app.identifier("C")
                        app.contexts[cid] = {"owner": owner, "fields": fields, "revision": None}
                        return self.redirect("/overview?cid=" + cid)
                    if self.path == "/apply":
                        cid = form["P12_CONTEXT_ID"]
                        context = app.owner_context(owner, cid)
                        require(form["P12_VERSION"] == "1" and form["P12_TOKEN"] == "preview-" + cid and not context["revision"], "SETUP_RESPONSE_INVALID")
                        context["revision"] = app.identifier("R")
                        return self.send('<script>parent.location.href="/overview?cid=' + cid + '"</script>')
                    if self.path == "/start":
                        cid = form["cid"]
                        require(app.owner_context(owner, cid)["revision"], "SETUP_ACTIVATION_INCOMPLETE")
                        sid = app.identifier("S")
                        app.sessions[sid] = {"owner": owner, "context": cid, "turns": [], "notes": []}
                        return self.redirect("/explore?sid=" + sid)
                    self.send_error(404)
                except Exception:
                    self.send_error(400)
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.target = {"app_url": "http://127.0.0.1:" + str(self.server.server_port) + "/my-contexts", "expected_app_id": "123"}
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def synthetic_setup(runtime):
    """Only self-test uses this loopback HTTP adapter; no CLI safety override."""
    results = []
    for fail_ask in (0, 2):
        with SetupServer(fail_ask) as server:
            def local_origin(driver, target):
                expected, actual = urlsplit(target["app_url"]), urlsplit(driver.current_url)
                require(expected.hostname == actual.hostname == "127.0.0.1" and expected.scheme == actual.scheme == "http"
                        and expected.port == actual.port == server.server.server_port, "UNEXPECTED_LOGIN_ORIGIN")
            capture = new_capture("a" * 32)
            with patch.object(runtime, "same_origin", local_origin):
                # Prove the fixture actually rejects the original broken route.
                # This fresh browser makes no application-record mutations.
                with runtime.browser_session() as driver:
                    library = runtime.login(driver, server.target, ACCOUNTS["user_a"])
                    old_search = runtime.element(driver, "P10_SEARCH")
                    # Same JS task: submit is pending while the old complete
                    # document still satisfies the former, insufficient wait.
                    require(driver.execute_script("""
                      document.getElementById('context-search').requestSubmit();
                      return document.readyState==='complete' && document.getElementById('P10_SEARCH')===arguments[0];
                    """, old_search), "SETUP_RESPONSE_INVALID")
                    runtime.wait_search_result(driver, old_search, "", library, server.target)
                    driver.get(server.target["app_url"])
                    require(bool(driver.find_elements("id", "P9999_USERNAME")), "SETUP_RESPONSE_INVALID")
                require(server.library_rejections == 1, "SETUP_RESPONSE_INVALID")
                try:
                    fixtures = execute(server.target, ACCOUNTS, "a" * 32, runtime, capture)
                    require(not fail_ask, "SETUP_RESPONSE_INVALID")
                    require(len(server.app.contexts) == 3 and len(server.app.sessions) == 4 and server.app.ask_count == 13 and server.app.note_count == 21, "SETUP_RECORD_MISMATCH")
                    # Use the unmodified verifier on the saved records actually created.
                    checked = runtime.live({"target": server.target, "fixtures": fixtures}, ACCOUNTS)
                    require(all(row["status"] == "passed" for row in checked), "SETUP_RECORD_MISMATCH")
                    require(server.library_rejections == 1 and server.library_visits >= 10, "SETUP_RESPONSE_INVALID")
                    serialized = json.dumps({"fixtures": fixtures, "capture": capture, "results": checked})
                    require(not any(token in serialized for token in server.auth_sessions), "SETUP_CAPTURE_INVALID")
                    results.append(runtime.receipt("synthetic.setup_capture"))
                except SafeError as error:
                    if not fail_ask:
                        raise  # Retain the original fixed code for synthetic diagnostics.
                    require(fail_ask == 2 and error.code == "SETUP_MUTATION_UNKNOWN" and server.app.ask_count == 2, "SETUP_RESPONSE_INVALID")
                    require(capture["state"] == "unknown" and len(capture["conversations"]) == 1 and server.app.note_count == 0, "SETUP_RECORD_MISMATCH")
                    validate_capture(capture, "a" * 32)
                    require(server.library_rejections == 1, "SETUP_RESPONSE_INVALID")
                    results.append(runtime.receipt("synthetic.setup_unknown"))
    return results
