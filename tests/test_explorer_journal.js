/* Synthetic handler/DOM tests. These do not execute Oracle or authenticate APEX. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const test = require('node:test');
const root = path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'apex/explorer.js'), 'utf8');
const pageSource = fs.readFileSync(path.join(root, 'apex/application/pages/p00001-home.apx'), 'utf8');

function deferred() { let resolve, reject; const promise = new Promise((a, b) => { resolve = a; reject = b; }); return { promise, resolve, reject }; }
function fixture(handler = async () => ({ ok: false }), queuedClose = false) {
  const nodes = new Map(), calls = [], views = [], panels = [], tabs = [], closeEvents = [];
  let document;
  class Element {
    constructor(tag = 'div') { this.tagName = tag; this.children = []; this.dataset = {}; this.attributes = {}; this.style = {}; this.hidden = false; this.disabled = false; this.value = ''; this.listeners = {}; this.isConnected = true; this._text = ''; this.classList = { toggle() {}, add() {}, remove() {} }; }
    set textContent(text) { this.children = []; this._text = String(text ?? ''); }
    get textContent() { return this._text + this.children.map(n => n.textContent).join(' '); }
    append(...children) { children.forEach(n => { n.parent = this; this.children.push(n); }); }
    replaceChildren(...children) { this.children.forEach(n => { n.isConnected = false; }); this.children = []; this._text = ''; this.append(...children); }
    setAttribute(name, value) { this.attributes[name] = String(value); }
    removeAttribute(name) { delete this.attributes[name]; if (name === 'href') delete this.href; }
    addEventListener(name, fn) { (this.listeners[name] ||= []).push(fn); }
    click() { if (!this.disabled) (this.listeners.click || []).forEach(fn => fn({})); }
    focus() { document.activeElement = this; }
    contains(node) { return this === node || this.children.some(n => n.contains(node)); }
    showModal() { this.open = true; }
    close() { this.open = false; const dispatch = () => (this.listeners.close || []).forEach(fn => fn({})); if (queuedClose) closeEvents.push(dispatch); else dispatch(); }
    querySelectorAll(selector) {
      const all = this.children.flatMap(n => [n, ...n.querySelectorAll('*')]);
      if (selector === '*') return all;
      if (selector === '[data-source]') return all.filter(n => n.dataset.source);
      return all.filter(n => n.tagName === selector);
    }
  }
  for (const match of pageSource.matchAll(/<([a-z0-9]+)\b[^>]*\bid="([^"]+)"[^>]*>/g)) { const n = new Element(match[1]); n.id = match[2]; nodes.set(n.id, n); }
  for (const name of ['conversation', 'evidence', 'context', 'observations', 'journal']) { const n = name === 'journal' ? nodes.get('kcv-journal-nav') : new Element('button'); n.dataset.view = name; views.push(n); const p = new Element('section'); p.dataset.panel = name; panels.push(p); }
  for (const name of ['overview', 'sources', 'lineage', 'limits']) tabs.push(nodes.get('kcv-tab-' + name));
  const classes = new Map(['.kcv-scenario-bar', '.kcv-badge', '.kcv-dialog-tabs', 'label[for="kcv-objective"]', 'label[for="kcv-topic"]'].map(k => [k, new Element()]));
  const app = nodes.get('kcv-explorer'), dialog = nodes.get('kcv-explanation');
  dialog.append(...tabs, nodes.get('kcv-close-trace'));
  app.querySelector = selector => classes.get(selector);
  app.querySelectorAll = selector => selector === '[data-view]' ? views : selector === '[data-panel]' ? panels : selector === '[data-prompt]' ? [] : selector === '.kcv-dialog-tabs button' ? tabs : selector.includes('[role="tabpanel"]') ? ['overview', 'sources', 'lineage', 'limits'].map(n => nodes.get('kcv-trace-' + n)) : selector === 'button,select,textarea' ? [...nodes.values()].filter(n => ['button', 'select', 'textarea'].includes(n.tagName)) : [];
  let ready;
  document = { getElementById: id => nodes.get(id), createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag), addEventListener: (_, fn) => { ready = fn; }, activeElement: null, body: new Element('body') };
  const context = vm.createContext({ document, URL, console, crypto: { randomUUID: () => 'synthetic-token' }, sessionStorage: { getItem: () => null, setItem() {} }, window: { confirm: () => false }, apex: { env: {}, item: () => ({ getValue: () => '' }), server: { process: async (_, args) => { calls.push({ ...args }); return handler(args); } } } });
  const exposed = '\nglobalThis.api={draw,call,view,showTrace,earlier,refreshJournal,journalPage,clearScope,sourceCards,select:sid=>{session=sid;},snapshot:()=>({session,current,scopeVersion,journal,savedTurns,savedObservations,requestTokens,busy})};\n';
  vm.runInContext(source.replace(/\n\}\);\s*$/, exposed + '});'), context);
  ready();
  return { api: context.api, nodes, calls, document, Element, flushClose: () => closeEvents.splice(0).forEach(fn => fn()) };
}
const turn = (id, role = id % 2 ? 'user' : 'assistant') => ({ turn_id: id, role, body: role === 'user' ? 'Synthetic question ' + id : JSON.stringify({ answer: 'Synthetic saved answer ' + id }), revision_id: 'REV-OLD', response_status: 'COMPLETED' });
const note = id => ({ observation_id: id, observation: 'Synthetic note ' + id, next_step: 'Compare alternatives', method: 'source_check', revision: 'REV-OLD' });
function state(sid = 'A1', turns = [], observations = [], readOnly = false) { return { ok: true, state: { scenario_session: sid, personal_context_id: 'CTX-' + sid, context_revision: 'REV-NEW', latest_revision: 'REV-NEW', read_only: readOnly, context: { id: 'CTX-' + sid, objective: 'Synthetic objective ' + sid, topic_preferences: {} } }, personal: { title: 'Synthetic context ' + sid, overview_url: '/overview', edit_url: '/edit' }, turns, observations, packet: {}, sources: [] }; }
function recorded() { return { availability: 'RECORDED', revision_id: 'REV-OLD', question: 'Explicit captured question', context: { objective: 'Original framing', topic_preferences: {} }, status: 'COMPLETED', tool_calls: [], citations: [], citation_parse_status: 'PARSED', mode: 'question', started_at: 'recorded time' }; }
const text = (f, id) => f.nodes.get(id).textContent;

test('journal entry makes fresh separate bounded requests and preserves order and missing pairing', async () => {
  const f = fixture(async a => ({ ok: true, ...(a.x01 === 'history' ? { turns: [turn(3, 'user'), turn(1, 'user'), turn(4)] } : { observations: [note(2), note(7)] }) }));
  f.api.draw(state('A1', [turn(99)], [note(99)]));
  await f.api.refreshJournal();
  assert.deepEqual(f.calls.map(a => [a.x01, a.x02, a.x03]), [['history', 'A1', ''], ['observations', 'A1', '']]);
  assert.deepEqual(Array.from(f.api.snapshot().journal.history.rows, r => r.turn_id), [1, 3, 4]);
  assert.deepEqual(Array.from(f.api.snapshot().journal.observations.rows, r => r.observation_id), [7, 2]);
  assert.doesNotMatch(text(f, 'kcv-journal-turns'), /99|REV-NEW|Explicit captured question/);
  assert.match(text(f, 'kcv-journal-notes'), /Learner-recorded note.*Proposed next step/);
  assert.match(text(f, 'kcv-journal-turns'), /Saved answer.*REV-OLD/);
  assert.match(pageSource, /Dates and question\/answer links are not recorded/);
  await f.api.refreshJournal();
  assert.equal(f.calls.length, 4, 'Re-enter/refresh must not rely on cached pages');
});

test('20-row windows support earlier/latest independently and exact-full final empty boundary', async () => {
  const data = Array.from({ length: 40 }, (_, i) => turn(i + 1));
  const f = fixture(async a => ({ ok: true, ...(a.x01 === 'history' ? { turns: data.filter(t => !a.x03 || t.turn_id < Number(a.x03)).slice(-20) } : { observations: [note(3)] }) }));
  f.api.draw(state()); await f.api.refreshJournal();
  assert.equal(f.nodes.get('kcv-journal-turns').children.length, 20);
  await f.api.journalPage('history', true);
  assert.equal(f.calls.at(-1).x03, '21');
  assert.deepEqual(Array.from(f.api.snapshot().journal.history.rows, r => r.turn_id), data.slice(0, 20).map(t => t.turn_id));
  const noteWindow = text(f, 'kcv-journal-notes');
  await f.api.journalPage('history', true);
  assert.equal(f.calls.at(-1).x03, '1');
  assert.equal(f.api.snapshot().journal.history.rows.length, 20, 'Only authorised empty page keeps prior window');
  assert.match(text(f, 'kcv-journal-turns-status'), /Beginning/);
  assert.equal(f.nodes.get('kcv-journal-earlier-turns').disabled, true);
  await f.api.journalPage('history');
  assert.equal(f.calls.at(-1).x03, '');
  assert.equal(f.api.snapshot().journal.history.rows[0].turn_id, 21);
  assert.equal(text(f, 'kcv-journal-notes'), noteWindow);
});

test('empty, one, short, exact and next-page boundaries remain bounded and truthful', async () => {
  for (const size of [0, 1, 19, 20, 21]) {
    const f = fixture(async a => ({ ok: true, ...(a.x01 === 'history' ? { turns: Array.from({ length: size }, (_, i) => turn(i + 1)).filter(t => !a.x03 || t.turn_id < Number(a.x03)).slice(-20) } : { observations: [] }) }));
    f.api.draw(state()); await f.api.refreshJournal();
    assert.equal(f.api.snapshot().journal.history.rows.length, Math.min(size, 20));
    assert.equal(f.api.snapshot().journal.history.earlier, size >= 20);
    if (!size) assert.match(text(f, 'kcv-journal-turns-status'), /does not establish that no activity occurred/);
    if (size === 21) { await f.api.journalPage('history', true); assert.equal(f.api.snapshot().journal.history.rows[0].turn_id, 1); assert.equal(f.api.snapshot().journal.history.earlier, false); }
  }
});

test('notes page independently uses its own cursor and descending order', async () => {
  const f = fixture(async a => ({ ok: true, ...(a.x01 === 'history' ? { turns: [turn(2)] } : { observations: Array.from({ length: 21 }, (_, i) => note(i + 1)).filter(n => !a.x03 || n.observation_id < Number(a.x03)).slice(-20) }) }));
  f.api.draw(state()); await f.api.refreshJournal(); const turns = text(f, 'kcv-journal-turns');
  await f.api.journalPage('observations', true);
  assert.equal(f.calls.at(-1).x01, 'observations'); assert.equal(f.calls.at(-1).x03, '2');
  assert.equal(f.api.snapshot().journal.observations.rows[0].observation_id, 1);
  assert.equal(text(f, 'kcv-journal-turns'), turns);
});

test('scope change ignores delayed page successes and errors, and clears prior content immediately', async () => {
  for (const rejected of [false, true]) {
    const pending = deferred();
    const f = fixture(() => pending.promise); f.api.draw(state('A1', [turn(2)], [note(2)]));
    const read = f.api.journalPage('history');
    f.api.draw(state('A2', [turn(8)]));
    assert.doesNotMatch(text(f, 'kcv-turns'), /answer 2/);
    rejected ? pending.reject(new Error('Secret A1 diagnostic')) : pending.resolve({ ok: true, turns: [turn(2)] });
    await read;
    assert.equal(f.api.snapshot().session, 'A2');
    assert.equal(text(f, 'kcv-journal-turns'), '');
    assert.doesNotMatch(text(f, 'kcv-status'), /Secret/);
  }
});

test('denied or failed page clears every scoped view and invalidates other outstanding reads', async () => {
  for (const failed of [false, true]) {
    const slow = deferred();
    const f = fixture(a => a.x01 === 'observations' ? slow.promise : failed ? Promise.reject(new Error('Private diagnostic')) : Promise.resolve({ ok: false, error: 'Private title' }));
    f.api.draw(state('A1', [turn(2)], [note(2)]));
    const refresh = f.api.refreshJournal();
    await new Promise(resolve => setImmediate(resolve));
    slow.resolve({ ok: true, observations: [note(2)] }); await refresh;
    const snapshot = f.api.snapshot(); assert.equal(snapshot.current, null); assert.equal(snapshot.session, null);
    assert.equal(snapshot.savedTurns.size, 0); assert.equal(snapshot.savedObservations.size, 0);
    for (const id of ['kcv-turns', 'kcv-observation-list', 'kcv-personal-title', 'kcv-personal-revision', 'kcv-context-summary', 'kcv-identifiers', 'kcv-journal-turns', 'kcv-journal-notes', 'kcv-trace-subtitle']) assert.equal(text(f, id), '', id);
    assert.match(text(f, 'kcv-status'), /unavailable/); assert.doesNotMatch(text(f, 'kcv-status'), /Private/);
  }
});

test('saved-answer reopen always rereads exact trace, retains historical meaning and never generates', async () => {
  const f = fixture(async () => ({ ok: true, trace: recorded() })); f.api.draw(state('A1', [turn(2)]));
  const button = new f.Element('button');
  await f.api.showTrace(turn(2), button); assert.match(text(f, 'kcv-trace-subtitle'), /REV-OLD/); assert.doesNotMatch(text(f, 'kcv-trace-subtitle'), /REV-NEW/);
  assert.match(text(f, 'kcv-trace-overview'), /Explicit captured question.*Original framing/);
  f.nodes.get('kcv-explanation').close(); await f.api.showTrace(turn(2), button);
  assert.deepEqual(f.calls.map(a => [a.x01, a.x02, a.x03]), [['trace', 'A1', '2'], ['trace', 'A1', '2']]);
  assert.match(text(f, 'kcv-trace-limits'), /learner-confirmed review are not recorded/);
});

test('legacy authorised gap retains eligible turn while denied trace clears target and scope', async () => {
  let deny = false;
  const f = fixture(async () => deny ? { ok: false, error: 'Private answer title' } : { ok: true, trace: { availability: 'LEGACY', revision_id: 'REV-OLD', message: 'Untrusted diagnostic' } }); f.api.draw(state('A1', [turn(2)]));
  await f.api.showTrace(turn(2), new f.Element('button')); assert.match(text(f, 'kcv-trace-status'), /Process details were not captured/); assert.match(text(f, 'kcv-turns'), /saved answer 2/);
  deny = true; await f.api.showTrace(turn(2), new f.Element('button'));
  assert.equal(text(f, 'kcv-trace-subtitle'), ''); assert.equal(text(f, 'kcv-trace-overview'), ''); assert.equal(text(f, 'kcv-turns'), '');
  assert.doesNotMatch(text(f, 'kcv-status'), /Private|Untrusted/);
});

test('closing trace or switching scope rejects delayed trace success and errors', async () => {
  for (const switchScope of [false, true]) for (const reject of [false, true]) {
    const pending = deferred(); const f = fixture(() => pending.promise); f.api.draw(state('A1', [turn(2)]));
    const reading = f.api.showTrace(turn(2), new f.Element('button'));
    assert.equal(text(f, 'kcv-trace-subtitle'), '', 'No target metadata before authorisation');
    if (switchScope) f.api.draw(state('A2', [turn(8)])); else f.nodes.get('kcv-explanation').close();
    reject ? pending.reject(new Error('Private old failure')) : pending.resolve({ ok: true, trace: recorded() }); await reading;
    assert.equal(text(f, 'kcv-trace-overview'), ''); assert.equal(text(f, 'kcv-trace-subtitle'), ''); assert.equal(f.nodes.get('kcv-explanation').open, false);
  }
});

test('invalid answer IDs reject locally; same-owner other-conversation and other-owner targets rely on server scope', async () => {
  for (const id of [undefined, null, 0, -1, 1.5, NaN, Infinity, '2bad', '9007199254740992']) {
    const f = fixture(); f.api.draw(state()); await f.api.showTrace({ ...turn(2), turn_id: id }, new f.Element('button')); assert.equal(f.calls.length, 0); assert.equal(f.api.snapshot().current, null);
  }
  // Synthetic ACL denies A2 and B1 IDs when selected A1. SQL predicates are checked separately below.
  for (const id of [102, 202]) {
    const f = fixture(async a => a.x02 === 'A1' && a.x03 === '2' ? { ok: true, trace: recorded() } : { ok: false, error: 'Forbidden synthetic identity' }); f.api.draw(state('A1', [turn(2)]));
    await f.api.showTrace(turn(id), new f.Element('button')); assert.equal(f.calls[0].x02, 'A1'); assert.equal(text(f, 'kcv-trace-subtitle'), ''); assert.equal(f.api.snapshot().current, null);
  }
});

test('invalid, oversized and duplicate pages fail closed or deduplicate within the fixed bound', async () => {
  for (const turns of [[turn(-1)], null, Array.from({ length: 21 }, (_, i) => turn(i + 1))]) {
    const f = fixture(async () => ({ ok: true, turns })); f.api.draw(state()); await f.api.journalPage('history'); assert.equal(f.api.snapshot().current, null);
  }
  const f = fixture(async () => ({ ok: true, turns: [turn(2), turn(2), turn(1)] })); f.api.draw(state()); await f.api.journalPage('history'); assert.deepEqual(Array.from(f.api.snapshot().journal.history.rows, r => r.turn_id), [1, 2]);
});

test('both page handlers keep selected A1 when forged cursors belong to A2 or another owner B1', async () => {
  // These responses model the server denial contract; they do not execute or reimplement its SQL.
  for (const kind of ['history', 'observations']) for (const cursor of [102, 202]) for (const surface of ['journal', 'existing']) {
    const f = fixture(async () => ({ ok: false, error: 'Restricted synthetic title', turns: [turn(cursor)], observations: [note(cursor)] }));
    f.api.draw(state('A1', [turn(2)], [note(2)]));
    const snapshot = f.api.snapshot();
    if (surface === 'journal') { snapshot.journal[kind].rows = [kind === 'history' ? turn(cursor) : note(cursor)]; snapshot.journal[kind].earlier = true; await f.api.journalPage(kind, true); }
    else { const rows = kind === 'history' ? snapshot.savedTurns : snapshot.savedObservations; rows.clear(); rows.set(cursor, kind === 'history' ? turn(cursor) : note(cursor)); await f.api.earlier(kind); }
    assert.deepEqual(f.calls.map(a => [a.x01, a.x02, a.x03]), [[kind, 'A1', String(cursor)]]);
    assert.equal(f.api.snapshot().current, null); assert.equal(f.api.snapshot().savedTurns.size, 0); assert.equal(f.api.snapshot().savedObservations.size, 0);
    for (const id of ['kcv-journal-turns', 'kcv-journal-notes', 'kcv-turns', 'kcv-observation-list', 'kcv-personal-title']) assert.equal(text(f, id), '');
    assert.doesNotMatch(text(f, 'kcv-status'), /Restricted|102|202/);
  }
});

test('other-owner open/state denial does not expose returned diagnostic or prior content', async () => {
  for (const action of ['open_personal', 'state']) {
    const f = fixture(async () => ({ ok: false, error: 'Restricted B1 title', state: state('B1').state, personal: state('B1').personal }));
    f.api.draw(state('A1', [turn(2)], [note(2)])); f.api.select('B1'); await f.api.call(action);
    assert.equal(f.calls[0].x02, 'B1'); assert.equal(f.api.snapshot().current, null); assert.equal(text(f, 'kcv-personal-title'), ''); assert.equal(text(f, 'kcv-turns'), ''); assert.doesNotMatch(text(f, 'kcv-status'), /B1|Restricted/);
  }
});

test('partial citation parsing keeps matched citations but never declares unmatched passages uncited', () => {
  const f = fixture(), host = new f.Element();
  const packet = { evidence: [{ id: 'P1', source_id: 'S1', text: 'Synthetic passage' }, { id: 'P2', source_id: 'S1', text: 'Synthetic passage' }] };
  f.api.sourceCards(host, packet, [], [{ id: 'P1', matched: true }], true, 'PARTIAL');
  assert.match(host.textContent, /Cited in this answer/); assert.match(host.textContent, /Citation matching incomplete/); assert.doesNotMatch(host.textContent, /not explicitly cited/);
  f.api.sourceCards(host, packet, [], [], true, 'UNAVAILABLE'); assert.match(host.textContent, /Citation matching unavailable/); assert.doesNotMatch(host.textContent, /not explicitly cited/);
});

test('archived conversations remain readable; denied open and state clear old content', async () => {
  const archived = fixture(async a => ({ ok: true, ...(a.x01 === 'history' ? { turns: [turn(2)] } : { observations: [] }) })); archived.api.draw(state('A1', [], [], true)); await archived.api.refreshJournal(); assert.match(text(archived, 'kcv-journal-turns'), /saved answer 2/); assert.equal(archived.nodes.get('kcv-send').disabled, true);
  for (const action of ['state', 'open_personal']) { const f = fixture(async () => ({ ok: false, error: 'Private deleted context' })); f.api.draw(state('A1', [turn(2)])); await f.api.call(action); assert.equal(f.api.snapshot().current, null); assert.equal(text(f, 'kcv-turns'), ''); assert.doesNotMatch(text(f, 'kcv-status'), /Private/); }
});

test('sample start and restored state preserve normal control unlocking and sample journal exclusion', async () => {
  const sample = state('SAMPLE', [turn(2)]); delete sample.state.personal_context_id;
  const f = fixture(async () => sample);
  await f.api.call('start', 'CTX01');
  assert.equal(f.api.snapshot().session, 'SAMPLE'); assert.equal(f.api.snapshot().busy, false); assert.equal(f.nodes.get('kcv-send').disabled, false); assert.equal(f.nodes.get('kcv-journal-nav').hidden, true);
  assert.match(text(f, 'kcv-turns'), /saved answer 2/);
  f.api.clearScope(); f.api.select('SAMPLE'); await f.api.call('state');
  assert.equal(f.api.snapshot().session, 'SAMPLE'); assert.equal(f.api.snapshot().busy, false); assert.equal(f.calls.at(-1).x01, 'state');
});

test('uncertain mutation failure retains token and refreshes state once without model retry', async () => {
  const f = fixture(async a => a.x01 === 'ask' ? { ok: false, error_code: -20401, error: 'Synthetic uncertain operation' } : { ...state('A1', [turn(2)]), state: { ...state('A1').state, operation_pending: true } });
  f.api.draw(state('A1')); await f.api.call('ask', 'Synthetic request');
  assert.deepEqual(f.calls.map(a => a.x01), ['ask', 'state']); assert.equal(f.api.snapshot().requestTokens.size, 1); assert.equal(f.api.snapshot().busy, false); assert.equal(f.nodes.get('kcv-send').disabled, true);
  const denied = fixture(async a => a.x01 === 'ask' ? { ok: false, error_code: -20401, error: 'Synthetic uncertain operation' } : { ok: false, error: 'Private context' });
  denied.api.draw(state('A1', [turn(2)])); await denied.api.call('ask', 'Synthetic request');
  assert.equal(denied.api.snapshot().current, null); assert.equal(denied.api.snapshot().requestTokens.size, 1); assert.equal(text(denied, 'kcv-turns'), ''); assert.doesNotMatch(text(denied, 'kcv-status'), /Private/);
});

test('pending call success or error cannot repopulate a changed or denied scope', async () => {
  for (const rejected of [false, true]) {
    const pending = deferred(); const f = fixture(() => pending.promise); f.api.draw(state('A1', [turn(2)]));
    const reading = f.api.call('state'); f.api.clearScope(); f.api.draw(state('A2', [turn(8)]));
    rejected ? pending.reject(new Error('Private A1 failure')) : pending.resolve(state('A1', [turn(2)])); await reading;
    assert.equal(f.api.snapshot().session, 'A2'); assert.match(text(f, 'kcv-turns'), /saved answer 8/); assert.doesNotMatch(text(f, 'kcv-turns'), /saved answer 2/); assert.doesNotMatch(text(f, 'kcv-status'), /Private/);
  }
});

test('denial focuses generic recovery instead of a removed answer trigger', async () => {
  const f = fixture(async () => ({ ok: false })); f.api.draw(state('A1', [turn(2)]));
  const button = new f.Element('button'); await f.api.showTrace(turn(2), button);
  assert.equal(f.document.activeElement, f.nodes.get('kcv-status')); assert.equal(f.nodes.get('kcv-explanation').open, false);
});

test('queued old close cannot cancel or clear a reopened trace in the new scope', async () => {
  const pending = deferred(); const f = fixture(async a => a.x02 === 'A1' ? { ok: true, trace: recorded() } : pending.promise, true);
  f.api.draw(state('A1', [turn(2)])); await f.api.showTrace(turn(2), new f.Element('button'));
  f.api.draw(state('A2', [turn(8)])); const reading = f.api.showTrace(turn(8), new f.Element('button'));
  f.flushClose(); assert.equal(f.nodes.get('kcv-explanation').open, true);
  pending.resolve({ ok: true, trace: recorded() }); await reading;
  assert.match(text(f, 'kcv-trace-subtitle'), /Answer 8/); assert.match(text(f, 'kcv-trace-overview'), /Explicit captured question/);
});

test('pagination restores deliberate focus after disabled-button blur without stealing moved focus', async () => {
  for (const moved of [false, true]) {
    const pending = deferred(); let loading = false;
    const f = fixture(async () => loading ? pending.promise : { ok: true, turns: Array.from({ length: 20 }, (_, i) => turn(i + 1)) }); f.api.draw(state()); await f.api.journalPage('history');
    const button = f.nodes.get('kcv-journal-earlier-turns'); button.focus(); loading = true;
    const reading = f.api.journalPage('history', true, button);
    const destination = moved ? f.nodes.get('kcv-journal-nav') : f.document.body; f.document.activeElement = destination;
    pending.resolve({ ok: true, turns: [] }); await reading;
    assert.equal(f.document.activeElement, moved ? destination : f.nodes.get('kcv-journal-turns-heading'));
  }
});

test('maintained server predicates bind each delivered route to owner, selected session and lifecycle', () => {
  const read = file => fs.readFileSync(path.join(root, file), 'utf8');
  const dispatch = read('sql/extensions/05_apex_api.sql'), access = read('sql/extensions/11_context_access.sql'), journey = read('sql/extensions/14_personal_journey.sql'), trace = read('sql/extensions/06_response_provenance.sql');
  assert.ok(dispatch.indexOf('status_json:=kcv_scenario.state(sid)') < dispatch.indexOf("IF action='trace'"));
  for (const kind of ['history', 'observations']) { const body = journey.split(' FUNCTION ' + kind + '(').at(-1).split('\n END;')[0]; assert.match(body, /kcv_access\.assert_session\(p_session\)/); assert.match(body, /session_id=p_session/); assert.match(body, /Invalid (?:history|observation) cursor/); assert.match(body, /FETCH FIRST 20 ROWS ONLY/); }
  assert.match(journey, /FROM kcv_chat_turns WHERE session_id=p_session AND turn_id=p_before/);
  assert.match(journey, /FROM kcv_scenario_observations WHERE session_id=p_session AND observation_id=p_before/);
  assert.match(trace, /WHERE turn_id=p_turn AND session_id=p_session AND role='assistant'/); assert.match(trace, /WHERE session_id=p_session AND assistant_turn_id=p_turn/);
  assert.match(access, /WHERE context_id=p_context AND owner_scope=s AND owner_subject=u/); assert.match(access, /deletion_state='PENDING'/); assert.match(access, /kcv_context_attachments WHERE session_id=p_session\s+AND owner_scope=s AND owner_subject=u AND apex_session_id=/);
  assert.doesNotMatch(source, /traceCache|localStorage|fetch\(/);
  assert.match(pageSource, /Historical access and learner-confirmed review are not recorded/);
});
