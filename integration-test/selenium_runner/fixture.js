/* Synthetic API only. The HTML, CSS and explorer.js are unmodified source assets. */
(() => {
  'use strict';
  const mode = new URLSearchParams(location.search).get('case') || 'populated';
  const turn = id => ({turn_id:id,role:id%2?'user':'assistant',body:id%2?`Synthetic question ${id}`:JSON.stringify({answer:`Synthetic saved answer ${id}`}),revision_id:'REV-OLD',response_status:'COMPLETED'});
  const note = id => ({observation_id:id,observation:`Synthetic note ${id}`,next_step:'Compare alternatives',method:'source_check',revision:'REV-OLD'});
  const turns = mode === 'empty' ? [] : Array.from({length:40},(_,i)=>turn(i+1));
  const notes = mode === 'empty' ? [] : Array.from({length:21},(_,i)=>note(i+1));
  const state = () => ({ok:true,state:{scenario_session:'A1',personal_context_id:'CTX-A1',context_revision:'REV-NEW',latest_revision:'REV-NEW',read_only:false,context:{id:'CTX-A1',objective:'Synthetic objective',topic_preferences:{}}},personal:{title:'Synthetic context',overview_url:'/overview',edit_url:'/edit'},turns:turns.slice(-20),observations:notes.slice(-20),packet:{},sources:[]});
  const trace = () => mode === 'legacy' ? {availability:'LEGACY',revision_id:'REV-OLD'} : {availability:'RECORDED',revision_id:'REV-OLD',question:'Explicit captured synthetic question',context:{objective:'Original synthetic framing',topic_preferences:{}},status:'COMPLETED',tool_calls:[],citations:[],citation_parse_status:'PARSED',mode:'question',started_at:'synthetic recorded time'};
  const fixture = window.kceFixture = {calls:[],deny:false,delayTrace:false,holdHistory:false,pendingTrace:[],pendingHistory:[],releaseTrace(){this.pendingTrace.splice(0).forEach(fn=>fn());},releaseHistory(){this.pendingHistory.splice(0).forEach(fn=>fn());}};
  window.apex = {env:{APP_ID:'SYNTHETIC',APP_SESSION:'SYNTHETIC'},item:()=>({getValue:()=>'A1'}),server:{process:async(_name,args)=>{
    fixture.calls.push({action:args.x01,sid:args.x02,cursor:args.x03||''});
    if(!['state','open_personal','history','observations','trace'].includes(args.x01))throw new Error('MUTATION_FORBIDDEN');
    if(fixture.deny)return {ok:false};
    if(args.x01==='state'||args.x01==='open_personal')return state();
    if(args.x01==='trace'){
      if(fixture.delayTrace)await new Promise(resolve=>fixture.pendingTrace.push(resolve));
      return {ok:true,trace:trace()};
    }
    const rows=(args.x01==='history'?turns:notes).filter(row=>!args.x03||(row.turn_id||row.observation_id)<Number(args.x03)).slice(-20);
    if(args.x01==='history'&&fixture.holdHistory)await new Promise(resolve=>fixture.pendingHistory.push(resolve));
    return {ok:true,[args.x01==='history'?'turns':'observations']:rows};
  }}};
})();
