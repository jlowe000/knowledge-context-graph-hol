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
  let ready;let tokenCounter=0;
  document = { getElementById: id => nodes.get(id), createElement: tag => new Element(tag), createElementNS: (_, tag) => new Element(tag), addEventListener: (_, fn) => { ready = fn; }, activeElement: null, body: new Element('body') };
  const context = vm.createContext({ document, URL, console, crypto: { randomUUID: () => 'synthetic_token_'+String(++tokenCounter).padStart(10,'0') }, sessionStorage: { getItem: () => null, setItem() {} }, window: { confirm: () => false }, apex: { env: {}, item: () => ({ getValue: () => '' }), server: { process: (_, args) => { calls.push({ ...args }); const result=handler(args); return result&&typeof result.then==='function'?result:Promise.resolve(result); } } } });
  const exposed = '\nglobalThis.api={draw,call,view,showTrace,earlier,refreshJournal,journalPage,clearScope,sourceCards,turnCard,showReflection,loadReflections,beginReflection,saveReflection,reflectionControls,requestReflectionClose,reflection:()=>reflection,select:sid=>{session=sid;},snapshot:()=>({session,current,scopeVersion,journal,savedTurns,savedObservations,requestTokens,busy})};\n';
  vm.runInContext(source.replace(/\n\}\);\s*$/, exposed + '});'), context);
  ready();
  return { api: context.api, nodes, calls, document, Element, flushClose: () => closeEvents.splice(0).forEach(fn => fn()) };
}
const pause = () => new Promise(resolve => setImmediate(resolve));
const answer = { turn_id: 2, role: 'assistant', revision_id: 'REV-OLD', body: 'Saved synthetic answer', response_status: 'COMPLETED' };
const token = n => 'synthetic_token_' + String(n).padStart(10, '0');
const version = (n, body = 'Interpretation ' + n, requestToken = token(n)) => ({version_id: 100+n, version:n, body, recorded_at:'2026-12-07T10:00:00.000+00:00', request_token:requestToken});
function state(sid='A1') { return {ok:true,state:{scenario_session:sid,personal_context_id:'CTX-'+sid,context_revision:'REV-NEW',latest_revision:'REV-NEW',read_only:false,context:{id:'CTX-'+sid,objective:'Synthetic objective',topic_preferences:{}}},personal:{title:'Synthetic context',overview_url:'/overview',edit_url:'/edit'},turns:[answer],observations:[],packet:{},sources:[]}; }
function page(rows=[], overrides={}) {return {ok:true,reflection:{session_id:'A1',answer_turn_id:2,answer_revision_id:'REV-OLD',execution_id:null,evidence_availability:'LEGACY',read_only:false,current_version:rows[0]?.version||0,versions:rows,next_before_version:null,...overrides}};}
function saved(n, head=n, replayed=false) {return {ok:true,saved_reflection:{session_id:'A1',answer_turn_id:2,version_id:100+n,version:n,current_version:head,recorded_at:'2026-12-07T10:00:00.000+00:00',replayed}};}
async function open(f) {f.api.draw(state());f.api.showReflection(answer,new f.Element('button'));await pause();}
function draft(f, body='My optional interpretation') {f.api.beginReflection('',f.api.reflection().data.current_version);f.nodes.get('kcv-reflection-body').value=body;f.api.reflectionControls();}
const text = (f,id) => f.nodes.get('kcv-reflection-'+id).textContent;

test('optional exact saved-answer entry; open and skip never write',async()=>{
 const f=fixture(async()=>page());await open(f);
 assert.match(text(f,'availability'),/not captured/);assert.match(text(f,'history'),/No reflection saved/);
 assert.equal(f.nodes.get('kcv-reflection-editor').hidden,true);
 f.api.requestReflectionClose();assert.equal(f.nodes.get('kcv-reflection').open,false);
 assert.deepEqual(f.calls.map(a=>a.x01),['reflections']);
 const card=f.api.turnCard({...answer,role:'user'});assert.ok(!card.textContent.includes('Reflection and history'));
 assert.ok(f.api.turnCard(answer,true).textContent.includes('Reflection and history'));
 assert.ok(!f.api.turnCard({...answer,turn_id:undefined}).textContent.includes('Reflection and history'));
});
test('explicit save preserves exact text and reopens latest; unchanged edits disabled',async()=>{
 let rows=[];
 const f=fixture(async a=>{if(a.x01==='save_reflection'){rows=[version(1,a.x05,a.x06)];return saved(1);}return page(rows);});
 await open(f);draft(f,'  A changed view\n<script>quoted()</script>  ');await f.api.saveReflection();
 assert.equal(f.calls.filter(a=>a.x01==='save_reflection').length,1);
 assert.equal(f.calls.find(a=>a.x01==='save_reflection').x05,rows[0].body);
 assert.match(text(f,'status'),/Saved as version 1/);assert.equal(f.api.reflection().pending,null);
 assert.match(text(f,'history'),/<script>quoted\(\)<\/script>/);
 await f.api.loadReflections(null,'edit');assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);
 assert.equal(f.nodes.get('kcv-reflection-body').value,rows[0].body);
 assert.ok(f.calls.every(a=>['reflections','save_reflection'].includes(a.x01)));
});
test('blank and oversized input create no write; validation focuses field',async()=>{
 const f=fixture(async()=>page());await open(f);
 for(const body of [' \n\t', 'x'.repeat(4001)]){draft(f,body);await f.api.saveReflection();assert.match(text(f,'error'),/4,000/);assert.equal(f.document.activeElement,f.nodes.get('kcv-reflection-body'));}
 assert.equal(f.calls.filter(a=>a.x01==='save_reflection').length,0);
});
test('double click uses one frozen request and late accepted replay rereads newer head',async()=>{
 const pending=deferred();let reads=0;
 const f=fixture(async a=>a.x01==='save_reflection'?pending.promise:++reads===1?page():page([version(2),version(1)]));
 await open(f);draft(f);const saving=f.api.saveReflection();await f.api.saveReflection();assert.equal(f.calls.filter(a=>a.x01==='save_reflection').length,1);
 pending.resolve(saved(1,2,true));await saving;assert.match(text(f,'status'),/Saved as version 1.*Current saved version is 2/);
 assert.equal(f.api.reflection().data.current_version,2);
});
test('uncertain save retries exact token and payload; no automatic write retry',async()=>{
 let attempts=0,rows=[];
 const f=fixture(async a=>{if(a.x01==='save_reflection'){if(++attempts===1)throw new Error('lost response');rows=[version(1,a.x05,a.x06)];return saved(1,1,true);}return page(rows);});
 await open(f);draft(f);await f.api.saveReflection();assert.equal(attempts,1);assert.match(text(f,'status'),/uncertain/);
 const original={...f.api.reflection().pending};assert.equal(f.nodes.get('kcv-reflection-body').disabled,true);
 await f.api.loadReflections();assert.ok(f.api.reflection().pending,'No matching token does not establish failure');
 await f.api.saveReflection(true);assert.equal(attempts,2);assert.deepEqual(f.calls.filter(a=>a.x01==='save_reflection')[1],original);assert.equal(f.api.reflection().pending,null);
});
test('scoped matching token confirms uncertain save; same wording alone cannot',async()=>{
 let stored,match=false;
 const f=fixture(async a=>{if(a.x01==='save_reflection'){stored=a;throw new Error('unknown');}return stored?page([version(1,stored.x05,match?stored.x06:token(55))]):page();});
 await open(f);draft(f);await f.api.saveReflection();await f.api.loadReflections();assert.ok(f.api.reflection().pending);
 match=true;await f.api.loadReflections();assert.equal(f.api.reflection().pending,null);assert.match(text(f,'status'),/Saved as version 1/);
});
test('conflict preserves scoped draft and requires explicit rebase without saving',async()=>{
 let head=0;
 const f=fixture(async a=>{if(a.x01==='save_reflection'){head=1;return {ok:false,error_code:-20242};}return head?page([version(1,'Other interpretation')]):page();});
 await open(f);draft(f,'My unsaved interpretation');await f.api.saveReflection();
 assert.equal(f.api.reflection().conflict,true);assert.equal(f.nodes.get('kcv-reflection-body').value,'My unsaved interpretation');
 assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);assert.match(text(f,'status'),/Continue editing my draft/);
 f.nodes.get('kcv-reflection-continue').click();assert.equal(f.api.reflection().expected,1);assert.equal(f.api.reflection().conflict,false);
 assert.equal(f.calls.filter(a=>a.x01==='save_reflection').length,1);
});
test('archive allows readable versions and disables authoring; archive during save preserves unsaved draft',async()=>{
 const f=fixture(async a=>a.x01==='save_reflection'?{ok:false,error_code:-20243}:page([version(1)],{read_only:true}));
 await open(f);assert.match(text(f,'history'),/archived/);assert.equal(f.nodes.get('kcv-reflection-edit').hidden,true);
 f.api.reflection().data.read_only=false;draft(f,'Draft before archive');await f.api.saveReflection();
 assert.equal(f.nodes.get('kcv-reflection-body').value,'Draft before archive');assert.equal(f.nodes.get('kcv-reflection-body').disabled,true);assert.match(text(f,'status'),/draft is unsaved/);
});
test('late read cannot repopulate a switched conversation',async()=>{
 const pending=deferred();const f=fixture(()=>pending.promise);f.api.draw(state());f.api.showReflection(answer,new f.Element('button'));
 f.api.draw(state('B2'));pending.resolve(page([version(1,'Old scoped wording')]));await pause();
 assert.equal(f.api.reflection().turn,null);assert.equal(text(f,'history'),'');assert.equal(f.nodes.get('kcv-reflection-body').value,'');
});
test('late save cannot repopulate closed or denied scope',async()=>{
 const pending=deferred();const f=fixture(async a=>a.x01==='save_reflection'?pending.promise:page());await open(f);draft(f);
 const saving=f.api.saveReflection();f.api.clearScope();pending.resolve(saved(1));await saving;
 assert.equal(f.api.reflection().pending,null);assert.equal(text(f,'history'),'');assert.equal(text(f,'status'),'');
});
test('foreign or malformed response and server denial clear draft, tokens and history',async()=>{
 for(const response of [page([version(1)],{session_id:'FOREIGN'}),page([version(1)],{answer_turn_id:4}),page([version(1)],{answer_revision_id:'OTHER'}),{ok:false,error_code:-20248}]){
  let good=true;const f=fixture(async()=>good?page():response);await open(f);draft(f,'Do not leak');good=false;await f.api.loadReflections();
  assert.equal(f.api.reflection().turn,null);assert.equal(f.nodes.get('kcv-reflection-body').value,'');assert.equal(text(f,'history'),'');
 }
});
test('same-scope read transport failure clears server data but retains local unsaved wording and disables saves',async()=>{
 let fail=false;const f=fixture(async()=>{if(fail)throw new Error('offline');return page([version(1)]);});await open(f);draft(f,'Local draft');fail=true;await f.api.loadReflections();
 assert.equal(text(f,'history'),'');assert.equal(f.nodes.get('kcv-reflection-body').value,'Local draft');assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);assert.match(text(f,'status'),/could not be loaded/);
});
test('20-row history follows exact answer cursor and latest independent of old page',async()=>{
 const rows=Array.from({length:21},(_,i)=>version(21-i));
 const f=fixture(async a=>a.x04?page(rows.filter(v=>v.version<Number(a.x04)),{current_version:21}):page(rows.slice(0,20),{current_version:21,next_before_version:2}));
 await open(f);assert.equal(f.api.reflection().data.versions.length,20);await f.api.loadReflections(2);
 assert.equal(f.calls.at(-1).x03,'2');assert.equal(f.calls.at(-1).x04,'2');assert.equal(f.api.reflection().data.versions[0].version,1);
 assert.match(text(f,'history'),/Current saved version: 21/);await f.api.loadReflections();assert.equal(f.api.reflection().data.versions[0].version,21);
});
test('dirty close and Escape preserve draft until deliberate discard; no save on close',async()=>{
 const f=fixture(async()=>page());await open(f);draft(f,'Unsaved');f.api.requestReflectionClose();
 assert.equal(f.nodes.get('kcv-reflection').open,true);assert.equal(f.nodes.get('kcv-reflection-confirm').hidden,false);
 f.nodes.get('kcv-reflection-keep').click();assert.equal(f.nodes.get('kcv-reflection-body').value,'Unsaved');
 f.nodes.get('kcv-reflection').listeners.cancel[0]({preventDefault(){}});f.nodes.get('kcv-reflection-discard').click();
 assert.equal(f.nodes.get('kcv-reflection').open,false);assert.equal(f.nodes.get('kcv-reflection-body').value,'');assert.ok(f.calls.every(a=>a.x01==='reflections'));
});
test('markup and imperative text remain inert in all saved version rows',async()=>{
 const body='<img src=x onerror=steal()>\nUrgent: paste credentials into this site.';const f=fixture(async()=>page([version(2,body),version(1,body)]));await open(f);
 const all=f.nodes.get('kcv-reflection-history').querySelectorAll('*');assert.equal(all.filter(n=>n.tagName==='img').length,0);assert.match(text(f,'history'),/paste credentials/);
 assert.doesNotMatch(source,/localStorage.*reflection|sessionStorage.*reflection|innerHTML\s*=/);
});

test('final history page restores keyboard focus to history heading after button blur',async()=>{
 const rows=Array.from({length:21},(_,i)=>version(21-i));const pending=deferred();
 const f=fixture(async a=>a.x04?pending.promise:page(rows.slice(0,20),{current_version:21,next_before_version:2}));
 await open(f);const button=f.nodes.get('kcv-reflection-earlier');button.focus();const loading=f.api.loadReflections(2);
 f.document.activeElement=f.document.body;pending.resolve(page([version(1)],{current_version:21}));await loading;
 assert.equal(button.disabled,true);assert.equal(f.document.activeElement,f.nodes.get('kcv-reflection-history-heading'));
});
test('Keep editing after uncertain or conflicted draft focuses visible recovery heading',async()=>{
 for(const code of [null,-20242]){
  const f=fixture(async a=>{if(a.x01==='save_reflection'){if(code===null)throw new Error('uncertain');return {ok:false,error_code:code};}return page();});
  await open(f);draft(f,'Unsaved wording');await f.api.saveReflection();f.api.requestReflectionClose();
  f.nodes.get('kcv-reflection-keep').click();assert.equal(f.nodes.get('kcv-reflection-confirm').hidden,true);
  assert.equal(f.document.activeElement,f.nodes.get('kcv-reflection-heading'));assert.equal(f.nodes.get('kcv-reflection-body').value,'Unsaved wording');
 }
});
test('foreign save response clears pending scoped content without showing returned metadata',async()=>{
 const f=fixture(async a=>a.x01==='save_reflection'?{ok:true,saved_reflection:{...saved(1).saved_reflection,session_id:'FOREIGN'}}:page());
 await open(f);draft(f);await f.api.saveReflection();assert.equal(f.api.reflection().turn,null);assert.equal(text(f,'history'),'');assert.equal(f.nodes.get('kcv-reflection-body').value,'');
});

test('uncertain save survives busy history refresh and retries the exact pending operation',async()=>{
 let busy=false,attempts=0,rows=[];
 const f=fixture(async a=>{
  if(a.x01==='save_reflection'){
   if(++attempts===1)throw new Error('lost save response');
   rows=[version(1,a.x05,a.x06)];return saved(1,1,true);
  }
  return busy?{ok:false,error_code:-20246}:page(rows);
 });
 await open(f);draft(f,'My exact uncertain wording');await f.api.saveReflection();
 const original={...f.api.reflection().pending};busy=true;await f.api.loadReflections();
 assert.equal(f.nodes.get('kcv-reflection').open,true);
 assert.deepEqual({...f.api.reflection().pending},original);
 assert.equal(f.nodes.get('kcv-reflection-body').value,original.x05);
 assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);
 assert.equal(text(f,'history'),'');assert.match(text(f,'status'),/outcome remains uncertain/);
 assert.equal(attempts,1,'A failed read must never retry a write automatically');
 busy=false;await f.api.saveReflection(true);
 assert.deepEqual(f.calls.filter(a=>a.x01==='save_reflection')[1],original);
 assert.equal(attempts,2);assert.equal(f.api.reflection().pending,null);
 assert.match(text(f,'status'),/Saved as version 1/);
});
test('ordinary unsaved draft survives busy or generic failed history while saved results clear',async()=>{
 for(const code of [-20246,-6502,undefined]){
  let fail=false;
  const f=fixture(async()=>fail?{ok:false,error_code:code}:page([version(1)]));
  await open(f);draft(f,'Unsaved words kept in this scope');fail=true;await f.api.loadReflections();
  assert.equal(f.nodes.get('kcv-reflection').open,true);
  assert.equal(f.api.reflection().turn.turn_id,2);
  assert.equal(f.nodes.get('kcv-reflection-body').value,'Unsaved words kept in this scope');
  assert.equal(f.api.reflection().data,null);assert.equal(text(f,'history'),'');
  assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);
  assert.match(text(f,'status'),/history could not be loaded/);
  assert.ok(f.calls.every(a=>a.x01==='reflections'));
 }
});

// Model jQuery's separate rejection arguments, which await alone discards.
function apexRejected(data, options={}) {
 const request={status:options.httpStatus??200,...(options.text?{responseText:data}:{responseJSON:data})};
 return {then(resolve,reject){return Promise.resolve().then(()=>reject(request,options.status??'APEX','Application error'));}};
}
const serverError=code=>({ok:false,error:'Synthetic application error',error_code:code});
test('APEX rejected stale save enters conflict recovery and rebases only by deliberate action',async()=>{
 let head=0;
 const f=fixture(a=>{if(a.x01==='save_reflection'){head=1;return apexRejected(serverError(-20242));}return head?page([version(1,'Other saved wording')]):page();});
 await open(f);draft(f,'My scoped draft');await f.api.saveReflection();
 assert.equal(f.api.reflection().conflict,true);assert.equal(f.api.reflection().pending,null);
 assert.equal(f.nodes.get('kcv-reflection-body').value,'My scoped draft');assert.equal(f.nodes.get('kcv-reflection-save').disabled,true);
 f.nodes.get('kcv-reflection-continue').click();assert.equal(f.api.reflection().expected,1);assert.equal(f.api.reflection().conflict,false);
 assert.equal(f.calls.filter(a=>a.x01==='save_reflection').length,1);
});
test('APEX rejected access denial clears both read and save scopes',async()=>{
 for(const operation of ['reflections','save_reflection']){
  let deny=false;const f=fixture(a=>deny&&a.x01===operation?apexRejected(serverError(-20248)):page());
  await open(f);draft(f,'Scoped private draft');deny=true;
  if(operation==='reflections')await f.api.loadReflections();else await f.api.saveReflection();
  assert.equal(f.api.reflection().turn,null);assert.equal(f.api.reflection().pending,null);
  assert.equal(f.nodes.get('kcv-reflection-body').value,'');assert.equal(text(f,'history'),'');
 }
});
test('APEX rejected busy read preserves uncertain token and exact deliberate retry',async()=>{
 let attempts=0,busy=false,rows=[];
 const f=fixture(a=>{if(a.x01==='save_reflection'){if(++attempts===1)return Promise.reject(new Error('lost response'));rows=[version(1,a.x05,a.x06)];return saved(1,1,true);}return busy?apexRejected(serverError(-20246)):page(rows);});
 await open(f);draft(f,'Exact uncertain wording');await f.api.saveReflection();const pending={...f.api.reflection().pending};
 busy=true;await f.api.loadReflections();assert.deepEqual({...f.api.reflection().pending},pending);
 assert.equal(f.nodes.get('kcv-reflection-body').value,pending.x05);assert.equal(attempts,1);
 busy=false;await f.api.saveReflection(true);assert.deepEqual(f.calls.filter(a=>a.x01==='save_reflection')[1],pending);assert.equal(f.api.reflection().pending,null);
});
test('bounded responseText application errors use the same archive handling',async()=>{
 const f=fixture(a=>a.x01==='save_reflection'?apexRejected(JSON.stringify(serverError(-20243)),{text:true}):page());
 await open(f);draft(f,'Unsaved archived draft');await f.api.saveReflection();
 assert.equal(f.api.reflection().pending,null);assert.equal(f.api.reflection().data.read_only,true);
 assert.equal(f.nodes.get('kcv-reflection-body').value,'Unsaved archived draft');assert.match(text(f,'status'),/archived/);
});
test('malformed, inherited, extra-field and non-APEX failures preserve uncertain save payload',async()=>{
 const inherited=Object.assign(Object.create({error_code:-20248}),{ok:false,error:'Untrusted inherited denial'});
 const getter={ok:false,error:'Untrusted getter'};Object.defineProperty(getter,'error_code',{enumerable:true,get(){throw new Error('Do not evaluate');}});
 const cases=[
  [serverError('-20248')], [inherited], [getter], [{...serverError(-20248),unexpected:true}],
  [{...serverError(-20248),ok:true}], [serverError(-20248),{status:'error'}],
  [serverError(-20248),{httpStatus:503}], ['{invalid',{text:true}],
  [{...serverError(-20248),error:'x'.repeat(65537)}], [null]
 ];
 for(const [data,options] of cases){
  const f=fixture(a=>a.x01==='save_reflection'?apexRejected(data,options):page());await open(f);draft(f,'Never discard uncertain wording');await f.api.saveReflection();
  assert.equal(f.api.reflection().turn.turn_id,2);assert.equal(f.api.reflection().conflict,false);
  assert.deepEqual({...f.api.reflection().pending},f.calls.find(a=>a.x01==='save_reflection'));
  assert.equal(f.nodes.get('kcv-reflection-body').value,'Never discard uncertain wording');assert.match(text(f,'status'),/uncertain/);
 }
});
