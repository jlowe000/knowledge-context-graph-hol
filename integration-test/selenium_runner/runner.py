"""Private execution boundary for direct Selenium; stdout contains only receipts."""
from __future__ import annotations

import argparse
import contextlib
import http.server
import importlib.metadata
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
from urllib.parse import unquote, urlsplit

from contracts import SafeError, load_config_stream, load_secrets, require

HERE = Path(__file__).resolve().parent
TIMEOUT = 20


def receipt(case, status="passed", code="OK"):
    return {"case": case, "status": status, "code": code}


def versions():
    values = {"selenium": importlib.metadata.version("selenium")}
    for name in ("chromium", "chromedriver"):
        result = subprocess.run(["/usr/bin/" + name, "--version"], capture_output=True, text=True, timeout=10, check=False)
        match = re.match(r"(?:Chromium|ChromeDriver) ([0-9]+(?:\.[0-9]+){1,4})(?: |$)", result.stdout.strip())
        require(result.returncode == 0 and match is not None, "VERSION_UNAVAILABLE")
        values[name] = match.group(1)
    return values


def browser():
    """Explicit installed driver: no Selenium Manager download or retained profile."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    os.makedirs(os.environ["HOME"], mode=0o700, exist_ok=True)
    options = Options()
    options.binary_location = "/usr/bin/chromium"
    for argument in ("--headless=new", "--window-size=1440,1000", "--no-first-run",
                     "--disable-background-networking", "--disable-component-update",
                     "--disable-sync", "--disable-breakpad", "--metrics-recording-only",
                     "--password-store=basic", "--use-mock-keychain"):
        options.add_argument(argument)
    service = Service("/usr/bin/chromedriver", log_output=subprocess.DEVNULL)
    try:
        driver = webdriver.Chrome(options=options, service=service)
        driver.set_page_load_timeout(TIMEOUT)
        driver.set_script_timeout(TIMEOUT)
        return driver
    except Exception:
        service.stop()
        raise SafeError("BROWSER_START_FAILED") from None


@contextlib.contextmanager
def browser_session():
    driver = browser()
    try:
        driver.get("chrome://sandbox")
        status = driver.find_element("tag name", "body").text
        require(bool(re.search(r"Seccomp-BPF sandbox\s+Yes", status, re.I))
                and bool(re.search(r"(?:Namespace Sandbox|PID namespaces)\s+Yes", status, re.I)),
                "BROWSER_SANDBOX_UNCONFIRMED")
        yield driver
    finally:
        with contextlib.suppress(Exception):
            driver.quit()


def wait(driver, predicate, code="UI_TIMEOUT"):
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.common.exceptions import StaleElementReferenceException
    try:
        # Native submits may replace elements between a read-only lookup and its
        # text/value read. Retry the observation, never the submit/mutation.
        return WebDriverWait(driver, TIMEOUT, poll_frequency=0.1,
                             ignored_exceptions=(StaleElementReferenceException,)).until(predicate)
    except Exception:
        raise SafeError(code) from None


def element(driver, identifier):
    return driver.find_element("id", identifier)


def text(driver, identifier):
    return element(driver, identifier).text


def click(driver, identifier):
    button = wait(driver, lambda d: element(d, identifier) if element(d, identifier).is_displayed()
                  and element(d, identifier).is_enabled() else False)
    button.click()


def journal_ready(driver):
    def ready(d):
        for family in ("turns", "notes"):
            message = text(d, f"kcv-journal-{family}-status")
            if not message or message.startswith("Loading"):
                return False
        return element(d, "kcv-journal-refresh").is_enabled()
    wait(driver, ready, "JOURNAL_UNAVAILABLE")


def enter_journal(driver):
    click(driver, "kcv-journal-nav")
    journal_ready(driver)


def cards(driver, family):
    return driver.find_elements("css selector", f"#kcv-journal-{family} > article.kcv-turn")


class FixtureServer:
    def __enter__(self):
        home = (HERE / "assets/home.html").read_text(encoding="utf-8")
        page = ("<!doctype html><html><head><meta charset='utf-8'>"
                "<link rel='stylesheet' href='/explorer.css'></head><body>" + home
                + "<script src='/fixture.js'></script><script src='/explorer.js'></script></body></html>").encode()
        content = {"/": ("text/html", page)}
        for name in ("explorer.js", "explorer.css"):
            content["/" + name] = ("text/javascript" if name.endswith(".js") else "text/css",
                                  (HERE / "assets" / name).read_bytes())
        content["/fixture.js"] = ("text/javascript", (HERE / "fixture.js").read_bytes())

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                item = content.get(urlsplit(self.path).path)
                if item is None:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", item[0] + "; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'none'; img-src 'none'")
                self.end_headers()
                self.wfile.write(item[1])

            def log_message(self, *_args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        return self

    def __exit__(self, *_args):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def synthetic(driver):
    results = []
    with FixtureServer() as server:
        def open_case(mode):
            driver.get(server.url + "/?case=" + mode)
            enter_journal(driver)

        open_case("empty")
        require(not cards(driver, "turns") and not cards(driver, "notes"), "EMPTY_RECORDS_VISIBLE")
        for family in ("turns", "notes"):
            require("does not establish that no activity occurred" in text(driver, f"kcv-journal-{family}-status"), "EMPTY_NOTICE_MISSING")
            require(not element(driver, f"kcv-journal-earlier-{family}").is_enabled(), "EMPTY_PAGING_ENABLED")
        results.append(receipt("synthetic.empty"))

        open_case("populated")
        require(len(cards(driver, "turns")) == 20 and len(cards(driver, "notes")) == 20, "PAGE_BOUND_INVALID")
        require("REV-OLD" in text(driver, "kcv-journal-turns") and "Proposed next step" in text(driver, "kcv-journal-notes"), "RECORDED_LABEL_MISSING")
        require("Dates and question/answer links are not recorded" in element(driver, "kcv-journal-heading").find_element("xpath", "..").text, "DISCLOSURE_MISSING")
        results.append(receipt("synthetic.populated"))

        original_notes = text(driver, "kcv-journal-notes")
        click(driver, "kcv-journal-earlier-turns")
        journal_ready(driver)
        old_turns = text(driver, "kcv-journal-turns")
        require(len(cards(driver, "turns")) == 20 and "Synthetic question 1" in old_turns, "EARLIER_PAGE_INVALID")
        click(driver, "kcv-journal-earlier-turns")
        journal_ready(driver)
        require(text(driver, "kcv-journal-turns") == old_turns, "EMPTY_BOUNDARY_LOST_PAGE")
        require(not element(driver, "kcv-journal-earlier-turns").is_enabled(), "BOUNDARY_PAGING_ENABLED")
        require(driver.execute_script("return document.activeElement.id") == "kcv-journal-turns-heading", "PAGINATION_FOCUS_LOST")
        require(text(driver, "kcv-journal-notes") == original_notes, "PAGES_NOT_INDEPENDENT")
        click(driver, "kcv-journal-earlier-notes")
        journal_ready(driver)
        require(len(cards(driver, "notes")) == 1 and text(driver, "kcv-journal-turns") == old_turns, "NOTES_PAGE_INVALID")
        click(driver, "kcv-journal-latest-turns")
        journal_ready(driver)
        results.append(receipt("synthetic.pagination_focus"))

        proof_selector = '#kcv-journal-turns button.kcv-proof[data-turn="40"]'
        proof = driver.find_element("css selector", proof_selector)
        for _ in range(2):
            proof.click()
            wait(driver, lambda d: "recorded revision REV-OLD" in text(d, "kcv-trace-subtitle"))
            require("Historical context" in text(driver, "kcv-trace-status"), "RECORDED_CONTEXT_LOST")
            click(driver, "kcv-close-trace")
            wait(driver, lambda d: not element(d, "kcv-explanation").get_property("open"))
            wait(driver, lambda d: d.execute_script("return document.activeElement===arguments[0]", proof), "TRACE_FOCUS_LOST")
        require(driver.execute_script("return kceFixture.calls.filter(c=>c.action==='trace').length") == 2, "TRACE_NOT_REREAD")
        results.append(receipt("synthetic.trace_reopen"))

        driver.execute_script("kceFixture.delayTrace=true")
        proof.click()
        wait(driver, lambda d: d.execute_script("return kceFixture.pendingTrace.length===1"))
        # Closing and re-opening within one task exercises the queued native
        # close event, rather than replacing the product's dialog event handler.
        driver.execute_script("document.getElementById('kcv-close-trace').click(); arguments[0].click();", proof)
        wait(driver, lambda d: d.execute_script("return kceFixture.pendingTrace.length===2"))
        driver.execute_script("kceFixture.releaseTrace()")
        wait(driver, lambda d: "recorded revision REV-OLD" in text(d, "kcv-trace-subtitle"), "QUEUED_CLOSE_CLEARED_TRACE")
        click(driver, "kcv-close-trace")
        results.append(receipt("synthetic.queued_close"))

        open_case("legacy")
        driver.find_element("css selector", proof_selector).click()
        wait(driver, lambda d: "current evidence is not a historical trace" in text(d, "kcv-trace-status"))
        require("Retained context revision: REV-OLD" in text(driver, "kcv-trace-overview"), "LEGACY_REVISION_MISSING")
        click(driver, "kcv-close-trace")
        results.append(receipt("synthetic.legacy"))

        open_case("populated")
        driver.execute_script("kceFixture.holdHistory=true")
        click(driver, "kcv-journal-refresh")
        wait(driver, lambda d: d.execute_script("return kceFixture.pendingHistory.length===1"))
        # The saved answer remains available in the separate conversation view.
        driver.execute_script("kceFixture.deny=true; document.querySelector('[data-view=conversation]').click(); document.querySelector('#kcv-turns .kcv-proof').click();")
        wait(driver, lambda d: "Saved conversation or evidence is unavailable" in text(d, "kcv-status"))
        driver.execute_script("kceFixture.releaseHistory()")
        wait(driver, lambda d: d.execute_script("return kceFixture.pendingHistory.length===0"))
        for identifier in ("kcv-journal-turns", "kcv-journal-notes", "kcv-turns", "kcv-personal-title", "kcv-trace-subtitle"):
            require(not element(driver, identifier).get_attribute("textContent"), "DENIED_DATA_REAPPEARED")
        require(not element(driver, "kcv-explanation").get_property("open"), "DENIED_DIALOG_OPEN")
        require(driver.execute_script("return document.activeElement.id") == "kcv-status", "DENIAL_FOCUS_LOST")
        require(driver.execute_script("return kceFixture.calls.every(c=>['open_personal','state','history','observations','trace'].includes(c.action))"), "MUTATION_ATTEMPTED")
        results.append(receipt("synthetic.denial_late_response"))
    return results


def url_origin(url):
    """Compare origins without retaining or reporting URL/session values."""
    try:
        parsed = urlsplit(url)
        require(parsed.scheme in {"https", "http"} and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None,
                "UNEXPECTED_LOGIN_ORIGIN")
        port = parsed.port if parsed.port is not None else (443 if parsed.scheme == "https" else 80)
        return parsed.scheme, parsed.hostname.casefold(), port
    except (TypeError, ValueError):
        raise SafeError("UNEXPECTED_LOGIN_ORIGIN") from None


def same_origin(driver, target):
    expected = url_origin(target["app_url"])
    require(expected[0] == "https" and url_origin(driver.current_url) == expected, "UNEXPECTED_LOGIN_ORIGIN")


class AuthenticatedLibrary:
    """In-memory native navigation, deliberately absent from configuration/receipts.

    A session-free entry URL can send an authenticated APEX browser to login.
    Reuse the actual library URL returned by login, never manufacture its session.
    """
    __slots__ = ("_url", "_user", "_session", "_origin_check")

    def __init__(self, driver, target, username, origin_check):
        self._url, self._user = driver.current_url, username
        self._origin_check = origin_check
        self._session = driver.execute_script("return apex.env.APP_SESSION")
        require(isinstance(self._session, (str, int)) and not isinstance(self._session, bool)
                and str(self._session).strip() not in {"", "0"}, "LOGIN_FAILED")
        self.check_library(driver, target)

    def check(self, driver, target):
        self._origin_check(driver, target)
        require(str(driver.execute_script("return apex.env.APP_ID")) == target["expected_app_id"], "WRONG_APPLICATION")
        user = driver.execute_script("return apex.env.APP_USER")
        require(isinstance(user, str) and user.casefold() == self._user.casefold()
                and driver.execute_script("return apex.env.APP_SESSION") == self._session, "LOGIN_FAILED")

    def check_library(self, driver, target):
        self.check(driver, target)
        require(element(driver, "pFlowStepId").get_attribute("value") == "10", "CONTEXT_SEARCH_UNAVAILABLE")

    def open(self, driver, target):
        require(url_origin(self._url) == url_origin(target["app_url"]), "UNEXPECTED_LOGIN_ORIGIN")
        driver.get(self._url)
        self._origin_check(driver, target)
        wait(driver, lambda d: d.find_elements("id", "P10_SEARCH"), "CONTEXT_SEARCH_UNAVAILABLE")
        self.check_library(driver, target)


def login(driver, target, account, pre_login=None, origin_check=None):
    origin_check = origin_check or same_origin
    driver.get(target["app_url"])
    wait(driver, lambda d: d.find_elements("id", "P9999_USERNAME"), "LOGIN_FORM_UNAVAILABLE")
    origin_check(driver, target)
    require(element(driver, "pFlowId").get_attribute("value") == target["expected_app_id"], "WRONG_APPLICATION")
    if pre_login:
        pre_login(driver)
    element(driver, "P9999_USERNAME").send_keys(account["username"])
    element(driver, "P9999_PASSWORD").send_keys(account["password"])
    buttons = driver.find_elements("xpath", "//button[normalize-space(.)='Sign In']")
    require(len(buttons) == 1, "LOGIN_FORM_UNAVAILABLE")
    buttons[0].click()
    wait(driver, lambda d: d.find_elements("id", "P10_SEARCH"), "LOGIN_FAILED")
    return AuthenticatedLibrary(driver, target, account["username"], origin_check)


def wait_search_result(driver, previous, title, library, target):
    """Observe one completed native submit; never repeat the Search click.

    APEX may return from click while its old document is still complete. A new
    WebDriver element identity proves the search control has been replaced.
    """
    def replaced(d):
        fields = d.find_elements("id", "P10_SEARCH")
        return (fields[0] if len(fields) == 1 and fields[0].id != previous.id
                and fields[0].get_attribute("value") == title
                and d.execute_script("return document.readyState==='complete'") else False)
    wait(driver, replaced, "CONTEXT_SEARCH_UNAVAILABLE")
    library.check_library(driver, target)


def find_context(driver, target, title, library):
    library.open(driver, target)
    search = wait(driver, lambda d: element(d, "P10_SEARCH"))
    search.clear()
    search.send_keys(title)
    search_buttons = driver.find_elements("xpath", "//button[normalize-space(.)='Search']")
    require(len(search_buttons) == 1, "CONTEXT_SEARCH_UNAVAILABLE")
    search_buttons[0].click()
    wait_search_result(driver, search, title, library, target)
    # Exact title matching avoids depending on the title's XPath/CSS syntax.
    return wait(driver, lambda d: [a for a in d.find_elements("tag name", "a") if a.text == title], "FIXTURE_CONTEXT_NOT_FOUND")


def open_conversation(driver, target, fixture, library):
    links = find_context(driver, target, fixture["context_title"], library)
    require(len(links) == 1, "FIXTURE_CONTEXT_AMBIGUOUS")
    links[0].click()
    wait(driver, lambda d: d.find_elements("id", "P13_CONTEXT_ID"), "CONTEXT_OVERVIEW_UNAVAILABLE")
    library.check(driver, target)
    conversation_id = fixture["conversation_id"]
    def match(d):
        matches = []
        for link in d.find_elements("link text", "Open conversation"):
            href = unquote(link.get_attribute("href") or "")
            if re.search(r"(?<![A-Za-z0-9_-])" + re.escape(conversation_id) + r"(?![A-Za-z0-9_-])", href):
                matches.append(link)
        return matches
    links = wait(driver, match, "FIXTURE_CONVERSATION_NOT_FOUND")
    require(len(links) == 1, "FIXTURE_CONVERSATION_AMBIGUOUS")
    links[0].click()
    wait(driver, lambda d: d.find_elements("id", "kcv-explorer"), "JOURNAL_CANDIDATE_NOT_DEPLOYED")
    library.check(driver, target)
    require(driver.execute_script("return apex.item('P1_SESSION_ID').getValue()") == conversation_id, "WRONG_CONVERSATION")
    expected = json.loads((HERE / "assets/source-manifest.json").read_text())["explorer_sha256"][:12]
    require(driver.execute_script("return [...document.scripts].some(s=>{try{const u=new URL(s.src);return u.pathname.endsWith('/explorer.js')&&u.searchParams.get('v')===arguments[0]}catch(_){return false}})", expected), "JOURNAL_CANDIDATE_NOT_DEPLOYED")
    enter_journal(driver)


def count_family(driver, family, expected):
    total, pages = 0, 0
    seen_answer_ids = set()
    while True:
        rows = cards(driver, family)
        require(len(rows) <= 20, "PAGE_BOUND_INVALID")
        # A final empty fetch retains the preceding page by design.
        at_empty_boundary = text(driver, f"kcv-journal-{family}-status").startswith("Beginning of saved")
        if not at_empty_boundary:
            if family == "turns":
                answer_ids = {button.get_attribute("data-turn") for button in driver.find_elements("css selector", "#kcv-journal-turns .kcv-proof[data-turn]")}
                require(not (answer_ids & seen_answer_ids), "PAGINATION_REPEATED")
                seen_answer_ids.update(answer_ids)
            total += len(rows)
        pages += 1
        require(pages <= 11, "PAGINATION_LIMIT")
        if not element(driver, f"kcv-journal-earlier-{family}").is_enabled():
            break
        click(driver, f"kcv-journal-earlier-{family}")
        journal_ready(driver)
    require(total == expected, "FIXTURE_COUNT_MISMATCH")
    if element(driver, f"kcv-journal-latest-{family}").is_enabled():
        click(driver, f"kcv-journal-latest-{family}")
        journal_ready(driver)


def denial_response(data, expected_code):
    """Only the expected access/cursor failure establishes this negative case.

    Internal errors, expired authentication and generic ok:false responses are
    inconclusive. A matching error accompanied by protected payload also fails.
    """
    return (isinstance(data, dict) and data.get("ok") is False
            and set(data) <= {"ok", "error", "error_code"}
            and ("error" not in data or isinstance(data["error"], str))
            and type(data.get("error_code")) is int
            and data["error_code"] == expected_code)


def require_owned_answer(driver, answer_id):
    """Confirm negative-test IDs exist in their owner's visible saved history."""
    for _ in range(10):
        if driver.find_elements("css selector", f'#kcv-journal-turns .kcv-proof[data-turn="{answer_id}"]'):
            return
        if not element(driver, "kcv-journal-earlier-turns").is_enabled():
            break
        click(driver, "kcv-journal-earlier-turns")
        journal_ready(driver)
    raise SafeError("FIXTURE_ANSWER_NOT_FOUND")


CALLBACK_DENIAL_SCRIPT = """
  const done=arguments[arguments.length-1];
  apex.server.process('KCV_EXPLORER', {x01:arguments[0],x02:arguments[1],x03:String(arguments[2])}, {dataType:'json'})
    .then(data=>done(data), (request,status)=>{
      // APEX rejects application-error JSON even when the HTTP request succeeds.
      // Transport/parser/session failures are not evidence of an access denial.
      if(status!=='APEX' || !request || !Number.isInteger(request.status)
          || request.status<200 || request.status>=300) {done(null);return;}
      let data=null;
      try {
        if(request.responseJSON!==undefined) {
          const encoded=JSON.stringify(request.responseJSON);
          if(typeof encoded==='string' && encoded.length<=65536) data=request.responseJSON;
        } else if(typeof request.responseText==='string' && request.responseText.length<=65536) {
          data=JSON.parse(request.responseText);
        }
      } catch(_) {data=null;}
      done(data);
    });
"""


def callback_denied(driver, action, sid, cursor="", *, expected_code):
    # Exercise real authenticated read callbacks. Never fabricate APEX links;
    # checksum rejection would not establish this ownership boundary. Both APEX
    # transport routes must satisfy the same exact application-denial predicate.
    data = driver.execute_async_script(CALLBACK_DENIAL_SCRIPT, action, sid, cursor)
    return denial_response(data, expected_code)


def live(config, secrets):
    results = []
    target, fixtures = config["target"], config["fixtures"]
    with browser_session() as driver:
        results.append(receipt("browser.sandbox"))
        library = login(driver, target, secrets["user_a"])
        results.append(receipt("live.login_a"))
        populated = fixtures["populated"]
        open_conversation(driver, target, populated, library)
        require(populated["answer_marker"] in text(driver, "kcv-journal-turns")
                and populated["note_marker"] in text(driver, "kcv-journal-notes"), "FIXTURE_MARKER_MISSING")
        notes_before = text(driver, "kcv-journal-notes")
        count_family(driver, "turns", populated["turn_count"])
        require(text(driver, "kcv-journal-notes") == notes_before, "PAGES_NOT_INDEPENDENT")
        count_family(driver, "notes", populated["note_count"])
        results.append(receipt("live.populated_pagination"))
        proof = driver.find_element("css selector", f'#kcv-journal-turns .kcv-proof[data-turn="{populated["answer_id"]}"]')
        for _ in range(2):
            proof.click()
            wait(driver, lambda d: text(d, "kcv-trace-subtitle") == f'Answer {populated["answer_id"]} · recorded revision {populated["answer_revision"]}', "SAVED_TRACE_UNAVAILABLE")
            require("Execution " in text(driver, "kcv-trace-status") or "Execution ".lower() in text(driver, "kcv-trace-status"), "RECORDED_TRACE_REQUIRED")
            click(driver, "kcv-close-trace")
            wait(driver, lambda d: d.execute_script("return document.activeElement===arguments[0]", proof), "TRACE_FOCUS_LOST")
        results.append(receipt("live.saved_trace_reopen"))
        for fixture_name in ("other_owned", "foreign"):
            candidate = fixtures[fixture_name]
            for action in ("history", "trace"):
                # Personal history validates the cursor (-20244); trace's
                # session+turn lookup raises NO_DATA_FOUND (SQLCODE 100).
                expected_code = -20244 if action == "history" else 100
                require(callback_denied(driver, action, populated["conversation_id"], candidate["answer_id"], expected_code=expected_code), "CROSS_CONVERSATION_DENIAL_UNCONFIRMED")
            if fixture_name == "foreign":
                for action in ("history", "observations", "trace"):
                    # assert_context rejects the other owner's personal
                    # context before dispatching any of these reads.
                    require(callback_denied(driver, action, candidate["conversation_id"], candidate["answer_id"] if action == "trace" else "", expected_code=-20241), "CROSS_ACCOUNT_DENIAL_UNCONFIRMED")
        results.append(receipt("live.authenticated_callback_isolation"))
        open_conversation(driver, target, fixtures["empty"], library)
        require(not cards(driver, "turns") and not cards(driver, "notes"), "EMPTY_RECORDS_VISIBLE")
        results.append(receipt("live.empty"))
        open_conversation(driver, target, fixtures["other_owned"], library)
        require_owned_answer(driver, fixtures["other_owned"]["answer_id"])
        # Different saved answers may legitimately share model wording. Identify
        # stale records by durable IDs, not incidental prose overlap.
        require(not driver.find_elements("css selector", f'#kcv-journal-turns .kcv-proof[data-turn="{populated["answer_id"]}"]'), "CONVERSATION_DATA_STALE")
        results.append(receipt("live.other_owned"))
    with browser_session() as driver:
        library = login(driver, target, secrets["user_b"])
        open_conversation(driver, target, fixtures["foreign"], library)
        require_owned_answer(driver, fixtures["foreign"]["answer_id"])
        results.append(receipt("live.login_b_owned"))
        for action in ("history", "observations", "trace"):
            require(callback_denied(driver, action, populated["conversation_id"], populated["answer_id"] if action == "trace" else "", expected_code=-20241), "CROSS_ACCOUNT_DENIAL_UNCONFIRMED")
        results.append(receipt("live.reverse_callback_isolation"))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description="Container execution boundary; use scripts/run_selenium.py on the host.")
    parser.add_argument("mode", choices=("self-test", "validate-secrets", "live-journal", "setup-journal"), default="self-test", nargs="?")
    args = parser.parse_args(argv)
    logging.disable(logging.CRITICAL)
    results = []
    installed = {}
    capture, fixtures = None, None
    def emit():
        value = {"mode": args.mode, "results": results, "versions": installed}
        if args.mode == "setup-journal":
            value = {"receipt": value, "capture": capture, "fixtures": fixtures}
        print(json.dumps(value, separators=(",", ":")))
    try:
        require(hasattr(os, "getuid") and os.getuid() == 10001, "CONTAINER_USER_INVALID")
        results.append(receipt("container.nonroot"))
        installed = versions()
        if args.mode == "self-test":
            with browser_session() as driver:
                results.append(receipt("browser.sandbox"))
                results.extend(synthetic(driver))
            from setup_fixture import synthetic_setup
            results.extend(synthetic_setup(sys.modules[__name__]))
        else:
            if args.mode == "live-journal":
                config = load_config_stream(sys.stdin.buffer)
                results.append(receipt("config.schema"))
            if args.mode == "setup-journal":
                from setup_journal import load_setup_stream, new_capture, execute, SETUP_CASES
                config = load_setup_stream(sys.stdin.buffer)
                capture = new_capture(config["run_token"])
                results.append(receipt("config.schema"))
            secrets = load_secrets()
            results.append(receipt("secrets.schema"))
            if args.mode == "live-journal":
                results.extend(live(config, secrets))
            if args.mode == "setup-journal":
                fixtures = execute(config["target"], secrets, config["run_token"], sys.modules[__name__], capture)
                results.append(receipt("browser.sandbox"))
                results.extend(receipt(name) for name in sorted(SETUP_CASES))
        emit()
        return 0
    except KeyboardInterrupt:
        results.append(receipt("runner", "failed", "INTERRUPTED"))
    except SafeError as error:
        results.append(receipt("runner", "failed", error.code))
    except Exception:
        results.append(receipt("runner", "failed", "RUNNER_FAILURE"))
    fixtures = None
    if capture is not None and capture["state"] == "complete":
        capture["state"] = "partial"
    emit()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
