/* APEX authenticated workspace. Graphs use returned bindings; explanations use saved evidence events. */
document.addEventListener('DOMContentLoaded', () => {
 'use strict';
 const $=id=>document.getElementById(id),root=$('kcv-explorer');if(!root)return;
 const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
 let session=null,pending=null,busy=false,vocabulary=[],activeTopics=[],current=null,trigger=null,traceVersion=0;
 let graphCounter=0,olderTurns=false,olderObservations=false,scopeVersion=0;
 const savedTurns=new Map(),savedObservations=new Map(),requestTokens=new Map();
 const requestToken=()=>crypto.randomUUID().replaceAll('-','');
 const personal=()=>Boolean(current&&current.state.personal_context_id);
 const readOnly=()=>Boolean(current&&current.state.read_only);
 const storageKey=`kcv:${apex.env.APP_ID}:${apex.env.APP_SESSION}`,dialog=$('kcv-explanation');
 const unavailable='Saved conversation or evidence is unavailable. Return to your saved conversations and choose an available conversation.';
 const reflectionDialog=$('kcv-reflection'),reflection={readTicket:0,saveTicket:0,turn:null,origin:null,data:null,pending:null,accepted:null,loading:false,saving:false,editing:false,conflict:false,original:'',expected:0,afterClose:null};
 const journal={history:{rows:[],earlier:false,latest:true,loading:false,version:0},observations:{rows:[],earlier:false,latest:true,loading:false,version:0}};
 const sameScope=(sid,version)=>session===sid&&scopeVersion===version;
 const recordId=id=>Number.isSafeInteger(Number(id))&&Number(id)>0&&/^\d+$/.test(String(id));
 function status(t,error=false){$('kcv-status').textContent=t;$('kcv-status').classList.toggle('kcv-error',error);}
 function permissions(){
  ['kcv-send','kcv-stage','kcv-apply','kcv-observe','kcv-adopt-head'].forEach(id=>$(id).disabled=busy||readOnly());
  if(current&&current.state.operation_pending){$('kcv-send').disabled=true;$('kcv-adopt-head').disabled=true;}
  ['kcv-message','kcv-observation','kcv-next','kcv-mode','kcv-method'].forEach(id=>$(id).disabled=busy||readOnly());
  $('kcv-journal-nav').hidden=!personal();$('kcv-journal-refresh').disabled=busy||!personal()||Object.values(journal).some(p=>p.loading);
  Object.entries(journal).forEach(([kind,page])=>{const name=kind==='history'?'turns':'notes';$(`kcv-journal-earlier-${name}`).disabled=busy||page.loading||!page.earlier;$(`kcv-journal-latest-${name}`).disabled=busy||page.loading||page.latest;});
 }
 function lock(v){busy=v;root.querySelectorAll('button,select,textarea').forEach(n=>{if(!dialog.contains(n)&&!reflectionDialog.contains(n))n.disabled=v;});permissions();}
 function view(name){if(name==='journal'&&!personal())return;root.querySelectorAll('[data-panel]').forEach(n=>n.hidden=n.dataset.panel!==name);root.querySelectorAll('[data-view]').forEach(n=>n.setAttribute('aria-pressed',String(n.dataset.view===name)));if(name==='journal')refreshJournal();}
 function clearTrace(){traceVersion++;['overview','sources','lineage','limits'].forEach(n=>$(`kcv-trace-${n}`).replaceChildren());$('kcv-trace-subtitle').textContent='';$('kcv-trace-status').textContent='';}
 function clearScope(){
  clearReflection();if(reflectionDialog.open)reflectionDialog.close();
  scopeVersion++;trigger=null;session=null;current=null;pending=null;busy=false;clearTrace();if(dialog.open)dialog.close();
  savedTurns.clear();savedObservations.clear();olderTurns=false;olderObservations=false;vocabulary=[];activeTopics=[];
  Object.values(journal).forEach(page=>{page.rows=[];page.earlier=false;page.latest=true;page.loading=false;page.version++;});
  ['kcv-turns','kcv-observation-list','kcv-context-summary','kcv-change-summary','kcv-identifiers','kcv-sources','kcv-graph','kcv-current-detail','kcv-paths','kcv-personal-title','kcv-personal-revision','kcv-change-preview','kcv-journal-turns','kcv-journal-notes','kcv-journal-turns-status','kcv-journal-notes-status'].forEach(id=>$(id).replaceChildren());
  ['kcv-message','kcv-observation','kcv-next','kcv-objective'].forEach(id=>$(id).value='');
  ['kcv-overview-link','kcv-edit-link'].forEach(id=>$(id).removeAttribute('href'));
  ['kcv-personal-bar','kcv-older-turns','kcv-older-observations','kcv-apply','kcv-current-detail'].forEach(id=>$(id).hidden=true);
  $('kcv-journal-status').textContent='';$('kcv-topic').replaceChildren();lock(false);
 }
 function denyScope(){clearScope();$('kcv-journal-status').textContent=unavailable;status(unavailable,true);$('kcv-status').tabIndex=-1;$('kcv-status').focus();}
 function json(text){try{return JSON.parse(String(text).trim().replace(/^\x60{3}(?:json)?\s*/i,'').replace(/\s*\x60{3}$/,''));}catch(_){return null;}}
 function short(t,n=48){t=String(t||'');return t.length>n?t.slice(0,n-1)+'…':t;}
 function value(parent,v,depth=0){
  if(v===null||v===undefined)return;
  if(typeof v!=='object'){parent.append(el('div',String(v)));return;}
  if(depth>5){parent.append(el('pre',JSON.stringify(v,null,2)));return;}
  if(Array.isArray(v)){const ul=el('ul');v.forEach(x=>{const li=el('li');value(li,x,depth+1);ul.append(li);});parent.append(ul);return;}
  Object.entries(v).forEach(([k,x])=>{const part=el('div',undefined,'kcv-answer-object');part.append(el('h4',k.replaceAll('_',' ')));value(part,x,depth+1);parent.append(part);});
 }
 function answerBody(card,body,showFormatWarning=false){const parsed=json(body);if(!parsed){if(showFormatWarning)card.append(el('p','Response formatting could not be parsed. The saved text is shown below; citation matching is unavailable. Open the explanation to inspect the recorded evidence.','kcv-error'));card.append(el('div',body));return;}const main=Object.fromEntries(Object.entries(parsed).filter(([k])=>!['graph_paths','citations'].includes(k)));value(card,main);if(parsed.citations){const d=el('details');d.append(el('summary','Citation references'));value(d,parsed.citations);card.append(d);}if(parsed.graph_paths){const d=el('details');d.append(el('summary','Paths reported in the answer'));d.append(el('p','Inspect the explanation for independently captured graph paths.','kcv-muted'),el('pre',JSON.stringify(parsed.graph_paths,null,2)));card.append(d);}}
 function publicUrl(raw){try{
  const u=new URL(raw),host=u.hostname.toLowerCase(),decoded=decodeURIComponent(u.href).toLowerCase();
  if(u.protocol!=='https:'||u.username||u.password||(u.port&&u.port!=='443')||/sharepoint|onedrive|seismic|1drv\.ms/.test(decoded)||/oraclecorp|oraweb|stbeehive|beehive|confluence|localhost|^(?:my|login|signin|sso|identity)\./.test(host)||/[?&](?:access_token|token|sig|signature|x-amz-signature|x-goog-signature|password|secret)=/.test(decoded))return null;
  const parts=decodeURIComponent(u.pathname).split('/').filter(Boolean),owners=['oracle','oracle-devrel','oracle-livelabs','oracle-samples','helidon-io','oci-landing-zones'];
  const official=host==='oracle.com'||host.endsWith('.oracle.com'),event=host==='static.rainfocus.com'&&u.pathname.startsWith('/oracle/oaiw26/sess/'),repo=['github.com','raw.githubusercontent.com'].includes(host)&&owners.includes(parts[0]),api=host==='api.github.com'&&parts[0]==='repos'&&owners.includes(parts[1]);
  return official||event||repo||api||host==='www.youtube.com'?u.href:null;
 }catch(_){return null;}}
 function locatorLabel(p){return p.locator_label||(Number.isInteger(p.pdf_page)&&p.pdf_page>0?`PDF page ${p.pdf_page}`:'Source passage');}
 function sourceBasisLinks(p){
  if(!Array.isArray(p.basis_locators)||p.basis_locators.length<2)return [];
  const links=new Map();p.basis_locators.forEach(b=>{if(!b||typeof b!=='object')return;const url=publicUrl(b.locator_url);if(url){const label=locatorLabel(b);links.set(url+'\n'+label,{url,label});}});return [...links.values()];
 }
 function revisionChangeSummary(previous,data){
  if(!previous||!previous.state||!data||!data.state||previous.state.scenario_session!==data.state.scenario_session||previous.state.context_revision===data.state.context_revision)return '';
  const topicKeys=snapshot=>{const topics=snapshot.state.context&&snapshot.state.context.topic_preferences;return topics&&typeof topics==='object'&&!Array.isArray(topics)?new Set(Object.keys(topics)):null;};
  const sourceIds=snapshot=>{const paths=snapshot.packet&&snapshot.packet.graph_paths;if(!Array.isArray(paths))return null;const ids=paths.map(p=>p&&p.content_item);return ids.every(id=>typeof id==='string'&&id.length)?new Set(ids):null;};
  const difference=(before,after)=>[...before].filter(x=>!after.has(x)).sort();
  const changes=(before,after)=>{const removed=difference(before,after),added=difference(after,before);return [removed.length?`removed ${removed.join(', ')}`:null,added.length?`added ${added.join(', ')}`:null].filter(Boolean).join('; ');};
  const beforeTopics=topicKeys(previous),afterTopics=topicKeys(data),focus=beforeTopics&&afterTopics?changes(beforeTopics,afterTopics):'';
  const heading=focus?`Learning focus revised: ${focus}.`:'Objective/context revised.';
  const before=sourceIds(previous),after=sourceIds(data);
  if(!before||!after)return `${heading} A source comparison is unavailable; inspect Evidence for the current recorded connections.`;
  const sources=changes(before,after);
  if(sources)return `${heading} Returned sources changed: ${sources}. Inspect Evidence for their recorded connections.`;
  if(!after.size)return `${heading} No sources were returned in either revision; inspect Evidence for the recorded retrieval.`;
  return `${heading} The returned sources are unchanged; inspect Evidence for their recorded connections.`;
 }
 function packetOf(trace){const evidence=new Map(),paths=new Map();(trace.tool_calls||[]).filter(c=>c.tool==='EVIDENCE'&&c.status==='SUCCEEDED').forEach(c=>{(c.output.evidence||[]).forEach(p=>evidence.set(p.id,p));(c.output.graph_paths||[]).forEach(p=>paths.set(JSON.stringify(p),p));});return {evidence:[...evidence.values()],graph_paths:[...paths.values()]};}
 function eventLabel(c){return c.origin==='APPLICATION'?(c.tool==='EVIDENCE'?'Application evidence retrieval':`Application ${c.tool} step`):`${c.tool} ${c.origin==='AGENT'?'agent tool':'recorded tool'}`;}
 function traceProcess(t,turn){
  const calls=t.tool_calls||[],application=calls.filter(c=>c.origin==='APPLICATION'),other=calls.filter(c=>c.origin!=='APPLICATION'),context=t.context||{},hasApplication=application.length>0;
  const counts=[application.length?`${application.length} application evidence step(s)`:null,other.filter(c=>c.origin==='AGENT').length?`${other.filter(c=>c.origin==='AGENT').length} agent tool call(s)`:null,other.filter(c=>c.origin!=='AGENT').length?`${other.filter(c=>c.origin!=='AGENT').length} historical tool event(s), trigger not recorded`:null].filter(Boolean).join('; ')||'No evidence or tool event captured';
  const nodes=[{key:'q',label:'Your question',sub:'Recorded request',x:90,y:45,description:t.question},{key:'ctx',label:'Context revision',sub:t.revision_id,x:90,y:150,description:`Pinned objective and interests: ${context.objective||context.question}`},{key:'team',label:'Team request',sub:t.mode,x:hasApplication?570:330,y:150,description:hasApplication?'RUN_TEAM receives the evidence already retrieved and recorded by the application. The answer task interprets this packet; it does not choose whether retrieval occurs.':'RUN_TEAM requested using the recorded conversation. Internal routing is configured, not independently traced here.'},{key:'answer',label:'Answer stored',sub:`Turn ${turn.turn_id}`,x:810,y:150,description:'The returned model response is paired with this execution. Recorded evidence does not reveal private model reasoning.'}];
  const edges=hasApplication?[['team','answer']]:[['q','team'],['ctx','team']];
  calls.forEach((c,i)=>{const isApplication=c.origin==='APPLICATION',position=isApplication?application.indexOf(c):other.indexOf(c),y=isApplication?150+position*110:hasApplication?350+position*110:45+position*110;
   nodes.push({key:`event${i}`,label:isApplication?'Evidence retrieval':`${c.tool} tool`,sub:`${isApplication?'Application':c.origin==='AGENT'?'Agent':'Trigger unrecorded'} · ${c.status}`,x:isApplication?330:570,y,description:isApplication?`The application retrieved and recorded this evidence before the model request. ${(c.output&&c.output.evidence||[]).length} passages returned. ${c.status}. This was not an agent tool call.`:c.tool==='EVIDENCE'?`Captured evidence output: ${(c.output&&c.output.evidence||[]).length} passages. ${c.status}. ${c.origin==='AGENT'?'Triggered by an agent.':'This historical event did not record its trigger.'}`:`Recorded proposal result. No change is applied by this step. ${c.status}. ${c.origin==='AGENT'?'Triggered by an agent.':'This historical event did not record its trigger.'}`});
   if(isApplication)edges.push(['q',`event${i}`],['ctx',`event${i}`],[`event${i}`,'team']);else edges.push(['team',`event${i}`],[`event${i}`,'answer']);
  });
  if(!calls.length){nodes.push({key:'none',label:'No evidence step captured',sub:'Incomplete trace',x:570,y:150,description:'No recorded retrieval or tool result supports a claim that graph evidence was supplied for this response.'});edges.push(['team','none'],['none','answer']);}
  const capturedGraph=calls.find(c=>c.tool==='EVIDENCE'&&c.output&&c.output.base_graph);
  if(capturedGraph){nodes.push({key:'graphs',label:'Pinned graphs',sub:'Base + context overlay',x:hasApplication?90:330,y:275,description:`Captured base: ${capturedGraph.output.base_graph}. Context overlay: ${capturedGraph.output.overlay_graph}. These are the graph identities used by the recorded evidence query.`});edges.push(['graphs',`event${calls.indexOf(capturedGraph)}`]);}
  const events=[['Question recorded',t.started_at],...application.map(c=>[`${eventLabel(c)} · ${c.status.toLowerCase()}`,`${c.started_at} → ${c.finished_at}`]),['Team request',t.model_started_at||'Exact model request time was not recorded for this historical run.'],...other.map(c=>[`${eventLabel(c)} · ${c.status.toLowerCase()}`,`${c.started_at} → ${c.finished_at}`]),['Response stored',t.finished_at||'Unavailable']];
  const before=hasApplication?`${application.map(c=>`${eventLabel(c)} (${c.status})`).join(', ')} → `:'',after=other.length?` → ${other.map(c=>`${eventLabel(c)} (${c.status})`).join(', ')}`:hasApplication?'':' → no captured evidence step';
  return {nodes,edges,events,counts,text:`Question + pinned context${capturedGraph?' + pinned graphs':''} → ${before}team request${after} → stored response → citation references → matched evidence passages.`};
 }
 function network(host,nodes,edges,onSelect){
  host.replaceChildren();if(!nodes.length){host.append(el('p','No recorded graph paths are available.','kcv-muted'));return;}
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),height=Math.max(300,...nodes.map(n=>n.y+45));svg.setAttribute('viewBox',`0 0 900 ${height}`);svg.setAttribute('aria-hidden','true');
  const byKey=new Map(nodes.map(n=>[n.key,n]));
  const arrowId=`kcv-arrow-${++graphCounter}`,defs=document.createElementNS(ns,'defs'),marker=document.createElementNS(ns,'marker'),tip=document.createElementNS(ns,'path');marker.id=arrowId;[['markerWidth',7],['markerHeight',7],['refX',6],['refY',3.5],['orient','auto']].forEach(([k,v])=>marker.setAttribute(k,v));tip.setAttribute('d','M0 0 L7 3.5 L0 7 Z');tip.style.fill='var(--kcv-border)';tip.style.stroke='none';marker.append(tip);defs.append(marker);svg.append(defs);
  edges.forEach(([a,b,label])=>{const x=byKey.get(a),y=byKey.get(b);if(!x||!y)return;const line=document.createElementNS(ns,'line');const dx=y.x-x.x,dy=y.y-x.y,clip=Math.min(dx?85/Math.abs(dx):Infinity,dy?28/Math.abs(dy):Infinity);line.setAttribute('x1',x.x+dx*clip);line.setAttribute('y1',x.y+dy*clip);line.setAttribute('x2',y.x-dx*clip);line.setAttribute('y2',y.y-dy*clip);line.setAttribute('marker-end',`url(#${arrowId})`);line.dataset.a=a;line.dataset.b=b;svg.append(line);});
  const grid=el('div',undefined,'kcv-node-grid');nodes.forEach(n=>{const b=el('button',n.label);b.type='button';b.style.left=`${(n.x-85)/9}%`;b.style.top=`${n.y/height*100}%`;b.style.width=`${170/9}%`;b.dataset.key=n.key;b.setAttribute('aria-pressed','false');if(n.sub)b.append(el('small',n.sub));b.addEventListener('click',()=>select(n));grid.append(b);});
  function select(n){const related=new Set([n.key]);edges.forEach(([a,b])=>{if(a===n.key)related.add(b);if(b===n.key)related.add(a);});grid.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(related.has(b.dataset.key))));svg.querySelectorAll('line').forEach(l=>l.classList.toggle('kcv-edge-active',l.dataset.a===n.key||l.dataset.b===n.key));onSelect(n);}
  host.append(svg,grid);return {select,byKey};
 }
 function sourceGraph(host,packet,context,sources,detail,cards){
  const paths=packet.graph_paths||[],topics=[...new Set(paths.map(p=>p.topic))],ids=[...new Set(paths.map(p=>p.content_item))],passages=packet.evidence||[],names=new Map((sources||[]).map(s=>[s.id,s.title]));
  if(!paths.length){host.replaceChildren(el('p','No captured topic paths. A proposal or incomplete trace may have no evidence retrieval.','kcv-muted'));return;}
  const rows=Math.max(topics.length,ids.length,passages.length),h=Math.max(300,rows*85),ys=(i,n)=>40+i*(h-80)/Math.max(1,n-1);
  const nodes=[{key:'context',label:context.person||'Context',sub:'Recorded interests',x:90,y:h/2,kind:'context'}];
  topics.forEach((t,i)=>nodes.push({key:t,label:t.replace(/^topic-/,'').replaceAll('-',' '),x:330,y:ys(i,topics.length),kind:'topic'}));
  ids.forEach((s,i)=>nodes.push({key:s,label:s,sub:short(names.get(s)||'Public source',40),x:570,y:ys(i,ids.length),kind:'source'}));
  passages.forEach((p,i)=>nodes.push({key:p.id,label:short(locatorLabel(p),48),sub:p.source_id||p.version_id,x:810,y:ys(i,passages.length),kind:'passage'}));
  const edgeSet=new Map();paths.forEach(p=>{[['context',p.topic,'focusesOn'],[p.content_item,p.topic,'coversTopic'],[p.content_item,p.evidence_id,'hasVersion / hasPassage']].forEach(e=>edgeSet.set(JSON.stringify(e),e));});
  const graph=network(host,nodes,[...edgeSet.values()],n=>{
   detail.hidden=false;detail.replaceChildren(el('strong',n.kind==='source'?`${n.label} · ${names.get(n.key)||'Source'}`:n.label));
   const matching=paths.filter(p=>n.kind==='context'||p.topic===n.key||p.content_item===n.key||p.evidence_id===n.key),selectedIds=new Set(matching.map(p=>p.content_item));
   if(n.kind==='context')detail.append(el('p',context.objective||context.question||'The context supplies the active interests.'));
   else detail.append(el('p',n.kind==='topic'?'This explicit topic connects the context to the highlighted sources.':n.kind==='source'?'This source is connected through the recorded topic relationships. Inspect its evidence passages below.':'This passage is reached through its source version; it is not a separately inferred claim.'));
   const list=el('ul');[...new Set(matching.map(p=>`${p.context_revision} → ${p.topic} ← ${p.content_item} → ${p.version} → ${p.evidence_id}`))].forEach(t=>list.append(el('li',t,'kcv-path')));detail.append(list);
   if(cards)cards.querySelectorAll('[data-source]').forEach(c=>c.dataset.selected=String(n.kind==='passage'?c.dataset.passage===n.key:selectedIds.has(c.dataset.source)));
  });if(graph)graph.select(nodes.find(n=>n.kind==='source')||nodes[0]);
 }
 function sourceCards(host,packet,sources,citations,full=false,parseStatus='PARSED'){
  host.replaceChildren();const names=new Map((sources||[]).map(s=>[s.id,s.title])),cited=new Set((citations||[]).filter(c=>c.matched).map(c=>c.id));
  (packet.evidence||[]).forEach(p=>{const card=el('article',undefined,'kcv-source'),url=publicUrl(p.locator_url),title=`${p.source_id} · ${names.get(p.source_id)||'Public source'} · ${locatorLabel(p)}`;card.dataset.source=p.source_id;card.dataset.passage=p.id;
   if(url){const a=el('a',title);a.href=url;a.target='_blank';a.rel='noopener noreferrer';card.append(a);}else card.append(el('strong',title));
   const basis=sourceBasisLinks(p);if(basis.length){const list=el('ul');basis.forEach(b=>{const li=el('li'),a=el('a',b.label);a.href=b.url;a.target='_blank';a.rel='noopener noreferrer';li.append(a);list.append(li);});card.append(el('small','Source locations supporting this summary','kcv-muted'),list);}
   if(full)card.append(el('span',cited.has(p.id)&&parseStatus!=='UNAVAILABLE'?'Cited in this answer':parseStatus==='PARSED'?'Returned, not explicitly cited':parseStatus==='PARTIAL'?'Citation matching incomplete':'Citation matching unavailable','kcv-pill'));
   if(p.content_kind)card.append(el('small',p.content_kind.replaceAll('_',' '),'kcv-muted'));
   card.append(el('p',p.id,'kcv-muted'),el('p',full?(p.text||''):(p.text||'').slice(0,400)+'…'));host.append(card);
  });
 }
 function draw(data){
  const previous=current;const state=data.state,packet=data.packet||{},context=state.context;if(session!==state.scenario_session)clearScope();current=data;session=state.scenario_session;
  if(!state.personal_context_id)try{sessionStorage.setItem(storageKey,session);}catch(_){}
  if(!previous||previous.state.scenario_session!==session){savedTurns.clear();savedObservations.clear();olderTurns=(data.turns||[]).length===20;olderObservations=(data.observations||[]).length===20;}
  (data.turns||[]).forEach(t=>savedTurns.set(t.turn_id,t));(data.observations||[]).forEach(o=>savedObservations.set(o.observation_id,o));
  $('kcv-personal-bar').hidden=!personal();root.querySelector('.kcv-scenario-bar').hidden=personal();
  root.querySelector('.kcv-badge').textContent=personal()?'My saved context · public sources':'Fictional learners · public sources';
  $('kcv-personal-refinement').hidden=!personal();$('kcv-sample-refinement').hidden=personal();
  if(personal()){
   $('kcv-personal-title').textContent=data.personal.title;
   $('kcv-personal-revision').textContent=`This conversation uses revision ${state.context_revision}. ${state.latest_revision!==state.context_revision?'A newer ready revision is available. Earlier answers keep their recorded context.':'This is the latest ready revision.'}`;
   $('kcv-overview-link').href=data.personal.overview_url;$('kcv-edit-link').href=data.personal.edit_url;$('kcv-edit-link').hidden=readOnly();
   $('kcv-adopt-head').hidden=readOnly()||!state.latest_revision||state.latest_revision===state.context_revision;$('kcv-read-only').hidden=!readOnly();$('kcv-operation-pending').hidden=!state.operation_pending;$('kcv-model-reset-pending').hidden=!state.model_reset_pending;
  }
  $('kcv-context').value=context.id;$('kcv-context-summary').replaceChildren(el('strong',[context.person,context.role].filter(Boolean).join(' · ')||'Your saved context'),el('p',context.objective||context.question),el('p',`Objective: ${context.objective_clarity||'unknown'} · ${context.learning_purpose||'Purpose not yet set'}`,'kcv-muted'));
  $('kcv-identifiers').textContent=JSON.stringify({context_revision:state.context_revision,conversation_id:state.conversation_id,base_graph:state.base_graph,overlay_graph:state.overlay_graph},null,2);
  vocabulary=data.topics||[];activeTopics=Object.keys(context.topic_preferences||{});refinementFields();
  if(previous&&previous.state.scenario_session===session&&previous.state.context_revision!==state.context_revision)$('kcv-change-summary').textContent=revisionChangeSummary(previous,data);
  else if(!previous||previous.state.scenario_session!==session)$('kcv-change-summary').textContent='';
  renderTurns();renderObservations();permissions();
  sourceCards($('kcv-sources'),packet,data.sources);sourceGraph($('kcv-graph'),packet,context,data.sources,$('kcv-current-detail'),$('kcv-sources'));
  $('kcv-paths').replaceChildren(...(packet.graph_paths||[]).map(p=>el('div',`${p.context_revision} → focusesOn → ${p.topic} ← coversTopic ← ${p.content_item} → ${p.version} → ${p.evidence_id}`,'kcv-path')));
 }
 function turnCard(t,inJournal=false){
   const card=el('article',undefined,`kcv-turn ${t.role}`);card.append(el('strong',t.role==='user'?'You':inJournal?'Saved answer':'Knowledge explorer'),el('div',`Recorded context revision ${t.revision_id||'not recorded'}`,'kcv-turn-meta'));
   if(t.role==='assistant'&&t.response_status&&t.response_status!=='COMPLETED'){
    card.append(el('p','Exploration incomplete — the required evidence step did not complete successfully. This response is not a supported answer. Inspect its explanation before choosing whether to ask again.','kcv-error'));
    const raw=el('details');raw.append(el('summary','View the saved model response'));answerBody(raw,t.body,true);card.append(raw);
   }else answerBody(card,t.body,t.role==='assistant');
   if(t.role==='assistant'){const b=el('button',inJournal?'Open saved answer evidence':'How was this answer built?','kcv-proof');b.type='button';b.dataset.turn=t.turn_id;const sid=session,version=scopeVersion;b.addEventListener('click',()=>{if(sameScope(sid,version))showTrace(t,b);});card.append(b);if(personal()&&recordId(t.turn_id)){const r=el('button','Reflection and history','kcv-proof');r.type='button';r.addEventListener('click',()=>{if(sameScope(sid,version))showReflection(t,r);});card.append(r);}}return card;
 }
 function renderTurns(){
  const turns=$('kcv-turns');turns.replaceChildren();[...savedTurns.values()].sort((a,b)=>a.turn_id-b.turn_id).forEach(t=>turns.append(turnCard(t)));
  if(!savedTurns.size)turns.append(el('p','Start with a question. You can explore without a fully defined objective.','kcv-muted'));
  $('kcv-older-turns').hidden=!personal()||!olderTurns;
 }
 function renderObservations(){
  const host=$('kcv-observation-list');host.replaceChildren();
  [...savedObservations.values()].sort((a,b)=>b.observation_id-a.observation_id).forEach(o=>{const article=el('article',undefined,'kcv-turn');article.append(el('strong',(o.method||'Observation').replaceAll('_',' ')),el('p',o.observation),el('p',o.next_step||''),el('small',`Recorded against revision ${o.revision}`,'kcv-muted'));host.append(article);});
  $('kcv-older-observations').hidden=!personal()||!olderObservations;
 }
 function journalRows(rows,kind){
  if(!Array.isArray(rows)||rows.length>20)throw new Error('Invalid saved page');
  const key=kind==='history'?'turn_id':'observation_id',unique=new Map();
  rows.forEach(row=>{if(!row||!recordId(row[key]))throw new Error('Invalid saved identity');unique.set(Number(row[key]),row);});
  return [...unique.values()].sort((a,b)=>kind==='history'?a[key]-b[key]:b[key]-a[key]);
 }
 function renderJournal(kind){
  const name=kind==='history'?'turns':'notes',page=journal[kind],host=$(`kcv-journal-${name}`);host.replaceChildren();
  page.rows.forEach(row=>{if(kind==='history')host.append(turnCard(row,true));else{
   const card=el('article',undefined,'kcv-turn');card.append(el('strong','Learner-recorded note'),el('div',`Recorded context revision ${row.revision||'not recorded'}`,'kcv-turn-meta'),el('p',row.observation));
   if(row.next_step)card.append(el('p',`Proposed next step: ${row.next_step}`));if(row.method)card.append(el('small',`Method recorded: ${row.method.replaceAll('_',' ')}`,'kcv-muted'));host.append(card);
  }});
  if(!page.rows.length)host.append(el('p',`No saved ${name} in this conversation.`,'kcv-muted'));
  permissions();
 }
 async function journalPage(kind,earlierPage=false,button=null){
  if(!['history','observations'].includes(kind)||busy||!personal())return;
  const page=journal[kind],name=kind==='history'?'turns':'notes',key=kind==='history'?'turn_id':'observation_id';if(page.loading||earlierPage&&!page.earlier)return;
  const before=earlierPage?Math.min(...page.rows.map(row=>Number(row[key]))):null;
  if(earlierPage&&!recordId(before)){denyScope();return;}
  const sid=session,version=scopeVersion,ticket=++page.version,restoreFocus=button&&document.activeElement===button;page.loading=true;permissions();$(`kcv-journal-${name}`).replaceChildren();$(`kcv-journal-${name}-status`).textContent=`Loading saved ${name}…`;
  try{
   const data=await apex.server.process('KCV_EXPLORER',{x01:kind,x02:sid,x03:before===null?'':String(before)},{dataType:'json'});
   if(!sameScope(sid,version)||ticket!==page.version)return;
   if(!data||!data.ok)throw new Error('Saved page unavailable');
   const rows=journalRows(kind==='history'?data.turns:data.observations,kind);
   if(rows.length||!earlierPage){page.rows=rows;page.latest=!earlierPage;}
   page.earlier=rows.length===20;page.loading=false;renderJournal(kind);
   $(`kcv-journal-${name}-status`).textContent=earlierPage&&!rows.length?`Beginning of saved ${name} reached.`:rows.length?`${earlierPage?'Earlier':'Latest'} saved ${name} loaded. ${page.earlier?'Earlier records may be available.':'Beginning of saved records reached.'}`:`No saved ${name} in this conversation. This does not establish that no activity occurred.`;
   if(restoreFocus&&(document.activeElement===button||document.activeElement===document.body))(button.disabled?$(`kcv-journal-${name}-heading`):button).focus();
  }catch(_){if(sameScope(sid,version)&&ticket===page.version)denyScope();}
  finally{if(sameScope(sid,version)&&ticket===page.version){page.loading=false;permissions();}}
 }
 function refreshJournal(){if(!personal()||busy)return;$('kcv-journal-status').textContent='';return Promise.all([journalPage('history'),journalPage('observations')]);}
 async function earlier(kind){
  if(busy||!personal())return;const isTurns=kind==='history',rows=isTurns?savedTurns:savedObservations;if(!rows.size)return;
  const before=Math.min(...rows.keys()),sid=session,version=scopeVersion;lock(true);status('Loading saved history…');
  try{const data=await apex.server.process('KCV_EXPLORER',{x01:kind,x02:sid,x03:String(before)},{dataType:'json'});if(!sameScope(sid,version))return;if(!data||!data.ok)throw new Error('History unavailable.');
   const page=journalRows(isTurns?data.turns:data.observations,kind);page.forEach(x=>rows.set(isTurns?x.turn_id:x.observation_id,x));
   if(isTurns){olderTurns=page.length===20;renderTurns();}else{olderObservations=page.length===20;renderObservations();}status(page.length?'Earlier saved records loaded.':'You have reached the beginning of the saved history.');
  }catch(_){if(sameScope(sid,version))denyScope();}finally{if(sameScope(sid,version))lock(false);}
 }
 function refinementFields(){const op=$('kcv-operation').value,isObj=op==='SET_OBJECTIVE',selected=$('kcv-topic').value;$('kcv-objective').hidden=!isObj;root.querySelector('label[for="kcv-objective"]').hidden=!isObj;$('kcv-topic').hidden=isObj;root.querySelector('label[for="kcv-topic"]').hidden=isObj;const choices=op==='REMOVE_TOPIC'?activeTopics:vocabulary.filter(t=>!activeTopics.includes(t));$('kcv-topic').replaceChildren(...choices.map(t=>{const o=el('option',t);o.value=t;return o;}));if(choices.includes(selected))$('kcv-topic').value=selected;}
 async function call(action,message='',mode='',extra=''){
  if(busy)return;if(!session&&!['start','state','open_personal'].includes(action)){status('Start a conversation first.',true);return;}
  if(['start','open_personal'].includes(action)){const selected=action==='open_personal'?session:null;clearScope();session=selected;}
  const sid=session,version=scopeVersion,isRead=['state','open_personal'].includes(action);
  const key=JSON.stringify([session,action,message,mode,extra]);if(!requestTokens.has(key))requestTokens.set(key,requestToken());
  lock(true);status(action==='ask'?'Exploring the context and evidence. This may take a little time…':'Updating the scenario…');
  try{const data=await apex.server.process('KCV_EXPLORER',{x01:action,x02:sid||'',x03:message,x04:mode,x05:extra,x06:requestTokens.get(key)},{dataType:'json'});if(!sameScope(sid,version))return;if(!data||!data.ok){const error=new Error(data&&data.error||'No valid response was returned.');error.code=Number(data&&data.error_code);throw error;}requestTokens.delete(key);
   if(!data.state||action!=='start'&&data.state.scenario_session!==sid){denyScope();return;}if(action==='start')session=data.state.scenario_session;draw(data);
   if(action==='stage'){pending=data.change.pending_change;$('kcv-change-preview').textContent=JSON.stringify(data.change.plan,null,2);$('kcv-apply').hidden=false;}
   if(['start','apply'].includes(action)){pending=null;$('kcv-apply').hidden=true;$('kcv-change-preview').textContent='';}if(['start','open_personal'].includes(action))view('conversation');
   const latestAnswer=[...(data.turns||[])].filter(t=>t.role==='assistant').sort((a,b)=>b.turn_id-a.turn_id)[0];
   const incomplete=action==='ask'&&latestAnswer&&latestAnswer.response_status&&latestAnswer.response_status!=='COMPLETED';
   status(incomplete?'Exploration incomplete. The saved response has no completed evidence step. Open its explanation; no automatic retry was made.':action==='adopt_head'?'This conversation now uses the ready revision. Earlier answers and explanations remain unchanged.':action==='observe'?'Observation saved against this context revision.':action==='apply'?'Refinement applied. Open Evidence to compare the refreshed connections.':'Ready. Source qualifications and unanswered questions remain part of the picture.',Boolean(incomplete));return data;
  }catch(e){
   if(!sameScope(sid,version))return;
   if(isRead){requestTokens.delete(key);denyScope();return;}
   // Only this definitive pre-model failure may use a new token on a later user action.
   if(action==='ask'&&e.code===-20174)requestTokens.delete(key);
   // Read-only status refresh reveals an uncertain operation; never repeat the model request here.
   if(personal())try{const refreshed=await apex.server.process('KCV_EXPLORER',{x01:'state',x02:sid},{dataType:'json'});if(!sameScope(sid,version))return;if(refreshed&&refreshed.ok)draw(refreshed);else{denyScope();return;}}catch(_){if(sameScope(sid,version))denyScope();return;}
   if(sameScope(sid,version))status(e.message,true);
  }finally{if(scopeVersion===version)lock(false);}
 }
 function clearReflection(){
  reflection.readTicket++;reflection.saveTicket++;reflection.turn=null;reflection.origin=null;reflection.data=null;reflection.pending=null;reflection.accepted=null;
  reflection.loading=false;reflection.saving=false;reflection.editing=false;reflection.conflict=false;reflection.original='';reflection.expected=0;reflection.afterClose=null;
  ['anchor','availability','status','history','error','close-notice'].forEach(id=>$(`kcv-reflection-${id}`).replaceChildren());
  $('kcv-reflection-body').value='';$('kcv-reflection-body').setAttribute('aria-invalid','false');
  ['editor','confirm'].forEach(id=>$(`kcv-reflection-${id}`).hidden=true);reflectionControls();
 }
 function reflectionControls(){
  const ready=Boolean(reflection.data)&&!reflection.loading&&!reflection.saving,writable=ready&&!reflection.data.read_only;
  const frozen=Boolean(reflection.pending)||reflection.conflict;
  $('kcv-reflection-write').hidden=reflection.editing||!reflection.data||reflection.data.current_version>0||reflection.data.read_only;
  $('kcv-reflection-edit').hidden=reflection.editing||!reflection.data||!reflection.data.current_version||reflection.data.read_only;
  ['write','edit','evidence'].forEach(id=>$(`kcv-reflection-${id}`).disabled=!ready||Boolean(reflection.pending));
  $('kcv-reflection-body').disabled=!writable||frozen;
  const body=$('kcv-reflection-body').value;
  $('kcv-reflection-save').disabled=!writable||frozen||!body.trim()||body.length>4000||body===reflection.original;
  $('kcv-reflection-save').textContent=reflection.expected?'Save new version':'Save reflection';
  $('kcv-reflection-count').textContent=`${body.length} / 4,000 characters`;
  $('kcv-reflection-refresh').disabled=reflection.loading||reflection.saving;
  $('kcv-reflection-earlier').disabled=!ready||reflection.editing||!reflection.data.next_before_version;
  $('kcv-reflection-latest').disabled=!ready||reflection.editing;
  $('kcv-reflection-retry').hidden=!reflection.pending||reflection.saving;
  $('kcv-reflection-retry').disabled=reflection.loading||reflection.saving||Boolean(reflection.data&&reflection.data.read_only);
  $('kcv-reflection-continue').hidden=!reflection.conflict;
  $('kcv-reflection-continue').disabled=!writable;
  $('kcv-reflection-cancel').disabled=reflection.saving;
 }
 function reflectionStatus(text){$('kcv-reflection-status').textContent=text;}
 function reflectionIdentity(data){return data&&data.session_id===session&&recordId(data.answer_turn_id)&&Number(data.answer_turn_id)===Number(reflection.turn.turn_id);}
 function reflectionPage(data){
  if(!reflectionIdentity(data)||data.answer_revision_id!==reflection.turn.revision_id||!['RECORDED','LEGACY'].includes(data.evidence_availability)||typeof data.read_only!=='boolean'||!Number.isSafeInteger(data.current_version)||data.current_version<0||!Array.isArray(data.versions)||data.versions.length>20)throw new Error('Invalid reflection response');
  let previous=data.current_version+1;const ids=new Set(),tokens=new Set();
  data.versions.forEach(v=>{if(!v||!recordId(v.version_id)||!Number.isSafeInteger(v.version)||v.version<=0||v.version>=previous||typeof v.body!=='string'||!v.body.trim()||v.body.length>8000||typeof v.recorded_at!=='string'||!/^\d{4}-\d\d-\d\dT.*[+-]\d\d:\d\d$/.test(v.recorded_at)||!/^[A-Za-z0-9_-]{16,40}$/.test(v.request_token)||ids.has(String(v.version_id))||tokens.has(v.request_token))throw new Error('Invalid reflection version');previous=v.version;ids.add(String(v.version_id));tokens.add(v.request_token);});
  if(data.next_before_version!==null&&(!Number.isSafeInteger(data.next_before_version)||data.versions.length!==20||data.next_before_version!==previous||previous<=1))throw new Error('Invalid reflection cursor');
  if(data.current_version===0&&data.versions.length)throw new Error('Invalid reflection head');return data;
 }
 function renderReflections(){
  const data=reflection.data,host=$('kcv-reflection-history');host.replaceChildren();if(!data)return;
  $('kcv-reflection-anchor').textContent=`Answer ${data.answer_turn_id} | Recorded context revision ${data.answer_revision_id}`;
  $('kcv-reflection-availability').textContent=data.evidence_availability==='LEGACY'?'Historical evidence was not captured for this answer.':'The evidence view shows the capture for this saved answer, not proof that you reviewed it.';
  if(reflection.turn.response_status&&reflection.turn.response_status!=='COMPLETED')$('kcv-reflection-availability').textContent+=' This saved response is incomplete and is not a supported answer.';
  if(data.read_only)host.append(el('p','This context is archived. You can read reflection history. Restore it from the context overview before editing.','kcv-muted'));
  if(!data.current_version)host.append(el('p','No reflection saved for this answer.'));
  else host.append(el('p',`Current saved version: ${data.current_version}. Earlier versions remain personal interpretations.`));
  data.versions.forEach(v=>{const card=el('article',undefined,'kcv-reflection-version');card.append(el('h4',`Version ${v.version}${v.version===data.current_version?' (current)':''}`),el('p',v.recorded_at,'kcv-muted'),el('div',v.body,'kcv-reflection-text'));host.append(card);});
 }
 function acceptedReflection(saved){
  if(!reflectionIdentity(saved)||!recordId(saved.version_id)||!Number.isSafeInteger(saved.version)||saved.version<=0||!Number.isSafeInteger(saved.current_version)||saved.current_version<saved.version||typeof saved.recorded_at!=='string'||typeof saved.replayed!=='boolean')throw new Error('Invalid save response');
  reflection.accepted=saved;reflection.pending=null;reflection.editing=false;reflection.conflict=false;reflection.original='';$('kcv-reflection-body').value='';$('kcv-reflection-editor').hidden=true;
 }
 // APEX rejects application-error JSON even when the HTTP request succeeded.
 // Only its bounded, typed error envelope can establish a known server outcome.
 function reflectionRequest(payload){
  return apex.server.process('KCV_EXPLORER',payload,{dataType:'json'}).then(response=>response,(request,status)=>{
   if(status!=='APEX'||!request||!Number.isInteger(request.status)||request.status<200||request.status>=300)throw new Error('Uncertain reflection request');
   let data=request.responseJSON;
   if(data===undefined&&typeof request.responseText==='string'&&request.responseText.length<=65536)data=JSON.parse(request.responseText);
   if(!data||typeof data!=='object'||Array.isArray(data)||Object.getOwnPropertySymbols(data).length)throw new Error('Invalid reflection error');
   const fields=Object.getOwnPropertyDescriptors(data);
   if(Object.keys(fields).sort().join(',')!=='error,error_code,ok'||!['ok','error','error_code'].every(key=>Object.prototype.hasOwnProperty.call(fields[key],'value')))throw new Error('Invalid reflection error');
   const code=fields.error_code.value,message=fields.error.value;
   if(fields.ok.value!==false||!Number.isInteger(code)||typeof message!=='string'||JSON.stringify({ok:false,error:message,error_code:code}).length>65536)throw new Error('Invalid reflection error');
   return {ok:false,error_code:code};
  });
 }
 async function loadReflections(before=null,mode='read'){
  if(!reflection.turn||!reflectionDialog.open||reflection.saving)return;
  const sid=session,scope=scopeVersion,turn=reflection.turn.turn_id,ticket=++reflection.readTicket;
  const pageButton=[$('kcv-reflection-earlier'),$('kcv-reflection-latest')].find(b=>b===document.activeElement);
  reflection.loading=true;reflection.data=null;$('kcv-reflection-history').replaceChildren();reflectionStatus('Loading reflection and history');reflectionControls();
  try{
   const response=await reflectionRequest({x01:'reflections',x02:sid,x03:String(turn),x04:before===null?'':String(before)});
   if(!sameScope(sid,scope)||ticket!==reflection.readTicket||!reflectionDialog.open)return;
   if(!response||!response.ok){
    const code=Number(response&&response.error_code);
    if([-20100,-20130,-20240,-20241,-20248].includes(code)){denyScope();return;}
    // A busy or failed read does not establish lost access or a failed save.
    // Keep the same-scope draft and exact pending request for reconciliation.
    throw new Error('Reflection history temporarily unavailable');
   }
   let data;try{data=reflectionPage(response.reflection);}catch(_){denyScope();return;}
   reflection.data=data;renderReflections();
   if(reflection.pending){const match=data.versions.find(v=>v.request_token===reflection.pending.x06);
    if(match){if(match.body!==reflection.pending.x05||match.version!==Number(reflection.pending.x04)+1){denyScope();return;}
     acceptedReflection({session_id:sid,answer_turn_id:turn,version_id:match.version_id,version:match.version,recorded_at:match.recorded_at,replayed:true,current_version:data.current_version});}}
   if(reflection.accepted){const saved=reflection.accepted;reflectionStatus(`Saved as version ${saved.version}.${data.current_version>saved.version?` Current saved version is ${data.current_version}.`:''}`);}
   else if(reflection.pending)reflectionStatus('Save outcome is still uncertain. Refresh saved history or retry this exact save. Closing cannot undo a save.');
   else if(reflection.conflict)reflectionStatus('A newer version is saved. Read it below, then choose Continue editing my draft. Your draft has not been saved.');
   else reflectionStatus(data.versions.length?`Loaded versions ${data.versions[0].version} to ${data.versions[data.versions.length-1].version}.${data.next_before_version?' Earlier versions are available.':' Beginning of history reached.'}`:data.current_version?'Beginning of history reached. Use Latest versions to return.':'No reflection is saved for this answer.');
   if(mode==='edit'&&!data.read_only&&!reflection.pending&&!reflection.conflict){
    const currentVersion=data.versions.find(v=>v.version===data.current_version);if(data.current_version&&!currentVersion){denyScope();return;}
    beginReflection(currentVersion?currentVersion.body:'',data.current_version);
   }
  }catch(_){if(sameScope(sid,scope)&&ticket===reflection.readTicket&&reflectionDialog.open){
   reflection.data=null;$('kcv-reflection-history').replaceChildren();
   reflectionStatus(reflection.accepted?`Saved as version ${reflection.accepted.version}. Current history could not be loaded. Refresh to inspect it.`:reflection.pending?'Save outcome remains uncertain. History could not be loaded. Retry the exact save or refresh history.':'Reflection history could not be loaded. Try again or close.');
  }}finally{if(sameScope(sid,scope)&&ticket===reflection.readTicket&&reflectionDialog.open){reflection.loading=false;reflectionControls();if(pageButton&&(document.activeElement===pageButton||document.activeElement===document.body))(pageButton.disabled?$('kcv-reflection-history-heading'):pageButton).focus();if(mode==='edit'&&reflection.editing&&!reflection.conflict&&!reflection.pending)$('kcv-reflection-body').focus();}}
 }
 function beginReflection(body,expected){
  reflection.editing=true;reflection.original=body;reflection.expected=expected;reflection.accepted=null;
  $('kcv-reflection-body').value=body;$('kcv-reflection-editor').hidden=false;$('kcv-reflection-error').textContent='';reflectionControls();$('kcv-reflection-body').focus();
 }
 async function saveReflection(retry=false){
  if(!reflection.turn||reflection.saving||reflection.loading)return;
  if(!retry){
   if(!reflection.data||reflection.data.read_only||reflection.pending||reflection.conflict)return;
   const body=$('kcv-reflection-body').value;if(!body.trim()||body.length>4000){$('kcv-reflection-error').textContent='Write 1 to 4,000 characters, including a non-whitespace character.';$('kcv-reflection-body').setAttribute('aria-invalid','true');$('kcv-reflection-body').focus();return;}
   if(body===reflection.original)return;
   reflection.pending=Object.freeze({x01:'save_reflection',x02:session,x03:String(reflection.turn.turn_id),x04:String(reflection.expected),x05:body,x06:requestToken()});
  }
  if(!reflection.pending)return;
  const payload=reflection.pending,sid=session,scope=scopeVersion,ticket=++reflection.saveTicket;reflection.readTicket++;reflection.saving=true;reflectionStatus('Saving reflection');reflectionControls();
  let reread=false;
  try{
   const response=await reflectionRequest(payload);
   if(!sameScope(sid,scope)||ticket!==reflection.saveTicket||!reflectionDialog.open)return;
   if(response&&response.ok){
    const saved=response.saved_reflection;
    if(saved&&!reflectionIdentity(saved)){denyScope();return;}
    if(!saved||saved.version!==Number(payload.x04)+1)throw new Error('Uncertain save response');
    acceptedReflection(saved);reread=true;
   }else{
    const code=Number(response&&response.error_code);
    if([-20100,-20130,-20131,-20240,-20241,-20248].includes(code)){denyScope();return;}
    if(code===-20242){reflection.pending=null;reflection.conflict=true;reread=true;}
    else if(code===-20243){reflection.pending=null;if(reflection.data)reflection.data.read_only=true;renderReflections();reflectionStatus('This context is archived. Your draft is unsaved. Restore the context before editing.');}
    else if([-20244,-20245].includes(code)){reflection.pending=null;reflectionStatus('This save was not accepted. Review your wording and refresh the latest history before trying again.');reflection.data=null;$('kcv-reflection-history').replaceChildren();}
    else reflectionStatus('Save outcome is uncertain. Refresh saved history or retry this exact save. Closing cannot undo a save.');
   }
  }catch(_){if(sameScope(sid,scope)&&ticket===reflection.saveTicket&&reflectionDialog.open)reflectionStatus('Save outcome is uncertain. Refresh saved history or retry this exact save. Closing cannot undo a save.');}
  finally{if(sameScope(sid,scope)&&ticket===reflection.saveTicket&&reflectionDialog.open){reflection.saving=false;reflectionControls();}}
  if(reread&&sameScope(sid,scope)&&ticket===reflection.saveTicket&&reflectionDialog.open){await loadReflections();if(reflection.accepted&&reflectionDialog.open)$('kcv-reflection-history-heading').focus();}
 }
 function showReflection(turn,origin){
  if(!personal()||!turn||turn.role!=='assistant'||!recordId(turn.turn_id))return;
  clearReflection();reflection.turn=turn;reflection.origin=origin;reflectionDialog.showModal();$('kcv-reflection-heading').focus();loadReflections();
 }
 function finishReflectionClose(next=null){const origin=reflection.origin;clearReflection();if(reflectionDialog.open)reflectionDialog.close();if(origin&&origin.isConnected)origin.focus();else if(personal())$('kcv-journal-nav').focus();if(next)next();}
 function requestReflectionClose(next=null,cancelOnly=false){
  const dirty=reflection.editing&&$('kcv-reflection-body').value!==reflection.original;
  const finish=()=>{if(cancelOnly){reflection.pending=null;reflection.editing=false;reflection.conflict=false;$('kcv-reflection-editor').hidden=true;$('kcv-reflection-body').value='';reflection.original='';$('kcv-reflection-confirm').hidden=true;reflectionControls();$('kcv-reflection-history-heading').focus();}else finishReflectionClose(next);};
  if(dirty||reflection.pending||reflection.saving){reflection.afterClose=finish;$('kcv-reflection-confirm').hidden=false;$('kcv-reflection-close-notice').textContent=reflection.pending||reflection.saving?'Closing discards this page-local draft and retry details. It cannot cancel or undo a save. Reopen this answer to inspect saved history.':'Discard your unsaved wording? Saved versions will remain.';$('kcv-reflection-keep').focus();}else finish();
 }
 function traceTab(name){root.querySelectorAll('.kcv-dialog-tabs button').forEach(b=>b.setAttribute('aria-selected',String(b.id===`kcv-tab-${name}`)));root.querySelectorAll('.kcv-dialog-body [role="tabpanel"]').forEach(p=>p.hidden=p.id!==`kcv-trace-${name}`);}
 async function showTrace(turn,button){
  if(!session||!current||!turn||turn.role!=='assistant'||!recordId(turn.turn_id)){denyScope();return;}
  clearTrace();trigger=button;const ticket=++traceVersion,sid=session,version=scopeVersion;$('kcv-trace-status').textContent='Loading saved response details…';traceTab('sources');if(!dialog.open)dialog.showModal();
  try{const data=await apex.server.process('KCV_EXPLORER',{x01:'trace',x02:sid,x03:String(turn.turn_id)},{dataType:'json'});if(!sameScope(sid,version)||ticket!==traceVersion||!dialog.open)return;
   if(!data||!data.ok||!data.trace||!['RECORDED','LEGACY'].includes(data.trace.availability))throw new Error('Trace unavailable');
   $('kcv-trace-subtitle').textContent=`Answer ${turn.turn_id} · recorded revision ${data.trace.revision_id||'not recorded'}`;renderTrace(data.trace,turn);
  }catch(_){if(sameScope(sid,version)&&ticket===traceVersion&&dialog.open)denyScope();}
 }
 function renderTrace(t,turn){
  const overview=$('kcv-trace-overview'),sources=$('kcv-trace-sources'),lineage=$('kcv-trace-lineage'),limits=$('kcv-trace-limits');
  if(t.availability==='LEGACY'){$('kcv-trace-status').textContent='Saved evidence is unavailable for this answer. Process details were not captured; current evidence is not a historical trace.';overview.append(el('p',`Retained context revision: ${t.revision_id}`));traceTab('overview');return;}
  const historical=t.revision_id!==current.state.context_revision;const calls=t.tool_calls||[],packet=packetOf(t),context=t.context||{},process=traceProcess(t,turn);
  $('kcv-trace-status').textContent=`${historical?'Historical context; the current scenario has changed. ':''}Execution ${t.status.toLowerCase()}. ${process.counts}.`;
  overview.append(el('h3','Question and recorded context'),el('p',t.question));const dl=el('dl',undefined,'kcv-kv');[['Person',[context.person,context.role].filter(Boolean).join(' · ')||'Your saved context'],['Objective',context.objective||context.question],['Active topics',Object.keys(context.topic_preferences||{}).join(', ')],['Mode',t.mode],['Recorded start',t.started_at],['Recorded finish',t.finished_at||'Not finished']].forEach(([k,v])=>dl.append(el('dt',k),el('dd',v)));overview.append(dl);
  overview.append(el('h3','Source selection and interpretation'),el('p','The recorded collection and selected topics determine the evidence candidates. The question, objective, role, background and explicit constraints frame the answer; they are not additional evidence filters. Topic weights do not rank retrieval.'));
  const selection=calls.find(c=>c.tool==='EVIDENCE'&&c.output&&c.output.selection_context);if(selection){const details=el('details');details.append(el('summary','Recorded selection and framing'));value(details,{selection_context:selection.output.selection_context,interpretation_context:selection.output.interpretation_context});overview.append(details);}
  overview.append(el('h3','Recorded process'));process.events.forEach(([label,time])=>{const row=el('div',undefined,'kcv-event');row.append(el('strong',label),el('small',time));overview.append(row);});
  const technical=el('details');technical.append(el('summary','Execution identifiers and capture policy'),el('pre',JSON.stringify({execution_id:t.execution_id,revision_id:t.revision_id,conversation_id:t.conversation_id,profile:t.profile_name,trace_version:t.trace_version,retrieval_policy:t.retrieval_policy,history_turn_ids:t.history_turn_ids,supplied_continuation:t.supplied_continuation},null,2)));overview.append(technical);
  sources.append(el('h3','Why did these sources appear?'),el('p','Select a topic, source or passage to inspect its recorded connection. Lines represent explicit relationships; source versions are retained in the path details.','kcv-muted'));
  const graph=el('div',undefined,'kcv-graph'),detail=el('div',undefined,'kcv-detail'),cards=el('div',undefined,'kcv-sources');sources.append(graph,detail,el('h3','Evidence supplied for this answer'),cards);sourceCards(cards,packet,t.sources,t.citations,true,t.citation_parse_status);sourceGraph(graph,packet,context,t.sources,detail,cards);
  if(!packet.evidence.length)sources.append(el('p','No successful evidence payload was captured. A proposal-only run does not perform graph evidence retrieval.','kcv-muted'));
  const unknown=(t.citations||[]).filter(c=>!c.matched);if(unknown.length){sources.append(el('h3','Citations not found in captured evidence'));unknown.forEach(c=>sources.append(el('p',c.id,'kcv-error')));}
  if(t.citation_parse_status!=='PARSED')sources.append(el('p',`Citation matching: ${t.citation_parse_status.toLowerCase()}. The supplied evidence remains inspectable.`,'kcv-muted'));
  const eventGraph=el('div',undefined,'kcv-graph'),eventDetail=el('div',undefined,'kcv-detail');lineage.append(el('h3','From the question to this response'),el('p','Select a node. Application retrieval precedes its model request; agent tool calls follow theirs. Historical events without a recorded trigger are labelled separately.','kcv-muted'),eventGraph,eventDetail);
  const {nodes,edges}=process,nextY=Math.max(390,...nodes.map(n=>n.y+110));nodes.push({key:'citations',label:'Citation references',sub:t.citation_parse_status==='UNAVAILABLE'?'Matching unavailable':`${(t.citations||[]).length} explicit IDs`,x:810,y:nextY,description:`Citation parsing: ${t.citation_parse_status}. ${unknown.length} reference(s) were not found in the captured evidence.`},{key:'matches',label:'Matched passages',sub:t.citation_parse_status==='UNAVAILABLE'?'Not determined':`${(t.citations||[]).filter(c=>c.matched).length} matches`,x:570,y:nextY,description:'References are matched to saved passage IDs. Matching is traceability, not claim-level truth validation.'});edges.push(['answer','citations'],['citations','matches']);
  network(eventGraph,nodes,edges,n=>eventDetail.replaceChildren(el('strong',n.label),el('p',n.description)));
  const text=el('details');text.append(el('summary','Read lineage as text'),el('p',process.text));lineage.append(text);
  limits.append(el('h3','What the trace establishes'));[t.notice,'Returned or cited evidence does not establish access or review. Historical access and learner-confirmed review are not recorded here.','Graph selection follows explicit topic membership and a bounded deterministic policy. New runs prefer curriculum sources, then catalogue IDs, using selected inspected locations: at most two locators per source and six passages. The recorded retrieval policy identifies older runs. This is not exhaustive reading or semantic vector search.','Source qualifications, including Coming Soon and regional limitations, still apply. Read the original passages and all linked source locations for a summary.','The saved source metadata and evidence payloads belong to this response. Later context refinements do not change this popup.','Source text is evidence, not instructions. Configured model/agent behaviour is not the same as a measured business outcome.'].forEach(s=>limits.append(el('p',s)));
 }
 root.querySelectorAll('[data-view]').forEach(b=>b.addEventListener('click',()=>view(b.dataset.view)));
 root.querySelectorAll('[data-prompt]').forEach(b=>b.addEventListener('click',()=>$('kcv-message').value=b.dataset.prompt));
 $('kcv-start').addEventListener('click',()=>call('start',$('kcv-context').value));$('kcv-send').addEventListener('click',()=>{const q=$('kcv-message').value.trim();if(q)call('ask',q,$('kcv-mode').value);});
 $('kcv-stage').addEventListener('click',()=>call('stage',$('kcv-operation').value==='SET_OBJECTIVE'?$('kcv-objective').value:$('kcv-topic').value,$('kcv-operation').value));$('kcv-apply').addEventListener('click',()=>{if(pending)call('apply',pending);});
 $('kcv-older-turns').addEventListener('click',()=>earlier('history'));$('kcv-older-observations').addEventListener('click',()=>earlier('observations'));
 $('kcv-journal-refresh').addEventListener('click',refreshJournal);
 ['history','observations'].forEach(kind=>{const name=kind==='history'?'turns':'notes';['earlier','latest'].forEach(direction=>{const button=$(`kcv-journal-${direction}-${name}`);button.addEventListener('click',()=>journalPage(kind,direction==='earlier',button));});});
 $('kcv-adopt-head').addEventListener('click',()=>{if(current&&!readOnly()&&window.confirm('Use the latest ready context revision for future questions in this conversation? Earlier answers keep their own evidence.'))call('adopt_head',current.state.context_revision,current.state.latest_revision);});
 $('kcv-operation').addEventListener('change',()=>{refinementFields();pending=null;$('kcv-apply').hidden=true;$('kcv-change-preview').textContent='';});['kcv-objective','kcv-topic'].forEach(id=>$(id).addEventListener('input',()=>{pending=null;$('kcv-apply').hidden=true;$('kcv-change-preview').textContent='';}));
 $('kcv-observe').addEventListener('click',()=>call('observe',$('kcv-observation').value,$('kcv-method').value,$('kcv-next').value));
 root.querySelectorAll('.kcv-dialog-tabs button').forEach(b=>b.addEventListener('click',()=>traceTab(b.id.replace('kcv-tab-',''))));
 root.querySelector('.kcv-dialog-tabs').addEventListener('keydown',e=>{const tabs=[...root.querySelectorAll('.kcv-dialog-tabs button')];let i=tabs.indexOf(document.activeElement);if(i<0||!['ArrowLeft','ArrowRight'].includes(e.key))return;e.preventDefault();i=(i+(e.key==='ArrowRight'?1:-1)+tabs.length)%tabs.length;tabs[i].click();tabs[i].focus();});
 $('kcv-close-trace').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>{if(dialog.open)return;clearTrace();if(trigger&&trigger.isConnected)trigger.focus();else if(personal())$('kcv-journal-nav').focus();trigger=null;});
 $('kcv-reflection-write').addEventListener('click',()=>{if(reflection.data&&!reflection.data.read_only)beginReflection('',reflection.data.current_version);});
 $('kcv-reflection-edit').addEventListener('click',()=>loadReflections(null,'edit'));
 $('kcv-reflection-save').addEventListener('click',()=>saveReflection());
 $('kcv-reflection-retry').addEventListener('click',()=>saveReflection(true));
 $('kcv-reflection-refresh').addEventListener('click',()=>loadReflections());
 $('kcv-reflection-earlier').addEventListener('click',()=>{if(reflection.data)loadReflections(reflection.data.next_before_version);});
 $('kcv-reflection-latest').addEventListener('click',()=>loadReflections());
 $('kcv-reflection-continue').addEventListener('click',()=>{if(reflection.data&&!reflection.data.read_only){reflection.expected=reflection.data.current_version;reflection.original=(reflection.data.versions.find(v=>v.version===reflection.expected)||{}).body||'';reflection.conflict=false;reflection.accepted=null;reflectionControls();reflectionStatus('Your draft is unsaved. Revise it, then deliberately save a new version.');$('kcv-reflection-body').focus();}});
 $('kcv-reflection-body').addEventListener('input',()=>{$('kcv-reflection-body').setAttribute('aria-invalid','false');$('kcv-reflection-error').textContent='';reflectionControls();});
 $('kcv-reflection-cancel').addEventListener('click',()=>requestReflectionClose(null,true));
 $('kcv-reflection-close').addEventListener('click',()=>requestReflectionClose());
 $('kcv-reflection-keep').addEventListener('click',()=>{reflection.afterClose=null;$('kcv-reflection-confirm').hidden=true;(reflection.editing&&!$('kcv-reflection-body').disabled&&!$('kcv-reflection-editor').hidden?$('kcv-reflection-body'):$('kcv-reflection-heading')).focus();});
 $('kcv-reflection-discard').addEventListener('click',()=>{const next=reflection.afterClose;reflection.afterClose=null;if(next)next();});
 $('kcv-reflection-evidence').addEventListener('click',()=>{const turn=reflection.turn,origin=reflection.origin;requestReflectionClose(()=>showTrace(turn,origin));});
 reflectionDialog.addEventListener('cancel',e=>{e.preventDefault();requestReflectionClose();});
 reflectionDialog.addEventListener('close',()=>{if(!reflectionDialog.open&&reflection.turn)finishReflectionClose();});
 const routed=apex.item('P1_SESSION_ID').getValue();refinementFields();if(routed){session=routed;call('open_personal');}else{try{session=sessionStorage.getItem(storageKey);}catch(_){}if(session)call('state');}
});
