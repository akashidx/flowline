/* Real result widgets, isolated local Brookside series. No clipboard, shell or manual calls. */
(()=>{
  const q=(s,p=document)=>p.querySelector(s), all=(s,p=document)=>Array.from(p.querySelectorAll(s));
  const t=(a,b)=>lang==='zh'?a:b, pause=()=>new Promise(resolve=>setTimeout(resolve,20));
  const marks=[], help=[], unexpected=[], stages=[], notes=[];
  let checks=0;
  function ok(value,reason){
    if(!value||issues.length)throw Error([lang,checks,reason,...issues].join(' '));
    checks++;
  }
  function hit(control,detail){marks.push({control,lang,detail})}
  async function wait(test,why){
    for(let i=0;i<100;i++){if(test())return;await pause()}
    ok(false,why);
  }
  async function click(selector,context){
    const node=q(selector,context);ok(node&&!node.disabled,'click '+selector);
    const host=node.closest('dialog[open]');node.click();await pause();
    if(host?.isConnected&&!host.open)await wait(()=>!host.isConnected||host.open,'dialog closure');
  }
  async function change(selector,value,context){
    const node=q(selector,context);ok(node,'field '+selector);
    node.value=String(value);ok(node.value===String(value),'value '+value+' in '+selector);
    node.dispatchEvent(new Event('change',{bubbles:true}));await pause();
  }
  async function capture(name){
    name=lang+'-'+name;
    stages.push(name);
    if(window.wantPreview)await new Promise(done=>{
      window.pending=name;window.advance=()=>{window.pending=null;done()};
    });
  }
  async function f1(selector,topic,words,stamp=''){
    const node=q(selector);ok(node,'focus '+selector);
    node.focus();ok(document.activeElement===node,'focus active '+selector);
    const host=node.closest('dialog[open]');
    // Production main.js captures keydown and routes to the front modal.
    const key=new KeyboardEvent('keydown',{key:'F1',code:'F1',bubbles:true,cancelable:true});
    node.dispatchEvent(key);ok(key.defaultPrevented,'handled F1');await pause();
    const dlg=q('#h7context[open]');ok(dlg,'context help');
    const summary=q('p',dlg).textContent,title=q('small',dlg).textContent;
    help.push({lang,topic:dlg.dataset.topic,source:host.id,title,summary});
    ok(+dlg.dataset.topic===topic,'topic '+topic+' got '+dlg.dataset.topic);
    ok(title.includes(Flow7HelpIndex[topic-1][lang==='zh'?1:2]),'language of title');
    ok(summary.includes(words),'expected '+words+' in '+summary);
    ok(dlg.scrollWidth<=dlg.clientWidth+1,'no horizontal clipping');
    if(stamp)await capture(stamp);
    await click('#h7context .go');
    ok(!q('#h7context')&&host.open&&node.isConnected,'resume parent');
  }
  const panel=()=>q('#flow7plots .fp7active');
  const ids=()=>all('[data-field=id]',panel()).map(n=>n.value).join(',');
  const snap=()=>Flow7Plots.copyTarget().text;
  const count=()=>snap().trim().split(/\r?\n/).length-1;
  const open=async type=>{
    Flow7Plots.open(type);
    await wait(()=>panel()?.dataset.type===type&&q('tbody tr,.rs-chart svg',panel()),'open '+type);
  };
  const exit=async()=>{await click('#flow7plots [data-p7=exit]');ok(!q('#flow7plots'),'workspace disposed')};
  async function pick(id,what,helpTag=''){
    const d=q('#f7selectRoute[open]'),s=q('select',d),shape=q('[data-node="'+id+'"]',d);
    ok(shape&&s.value!==id,'new mapped ID '+id);
    for(const type of ['pointerdown','pointerup'])shape.dispatchEvent(new PointerEvent(type,{bubbles:true,button:0,clientX:10,clientY:15}));
    ok(s.value===id&&q('[role=status]',d).textContent.includes(id),'tentative '+id);
    if(helpTag){
      await f1('#f7selectRoute input[type=search]',294,t('单个对象','one object'),helpTag);
      ok(s.value===id&&!q('#f7selectRoute [data-redo]'),'single ID retained');
    }
    await click('[data-'+what+']',d);ok(!q('#f7selectRoute'),'picker closed');
  }
  async function series(){
    await open('line');
    await change('[data-field=kind]','sub',panel());await change('[data-field=id]','S1',panel());
    await change('[data-field=var]',4,panel());ok(count()===47,'47 samples');
    await f1('#flow7plots [data-field=var]',293,t('增加对比序列','Compare series'),'line');
    hit(893,'F1 in series selector, topic 293, return to same control');
    const first=snap();
    await click('.rs-pick-map7',panel());await pick('S8','cancel','object');
    ok(ids()==='S1'&&snap()===first,'Cancel retains S1 and original 47 values');
    hit(913,'Map S8 tentative; Cancel retained S1 and full numerical series');
    hit(914,'F1 in object selector, topic 294 for one object. Cancel kept previous selection');
    await click('.rs-pick-map7',panel());await pick('S8','accept');
    ok(ids()==='S8'&&snap()!==first,'Use selection commits S8');
    hit(912,'Map accepted S8');
    q('.rs-from',panel()).closest('details').open=true;
    await change('.rs-from','2024-07-16T08:25',panel());await change('.rs-to','2024-07-16T08:40',panel());
    ok(count()===47,'unapplied window did not change data');
    await click('.rs-range',panel());
    ok(count()===4&&snap().includes('08:25:00')&&snap().includes('08:40:00'),'apply four report periods');
    hit(891,'Apply time window commits 08:25 to 08:40; object selection commits immediately');
    await click('.rs-add',panel());ok(ids().split(',').length===2,'two temporary series');
    await click('[data-p7=close]',panel());ok(!q('.fp7panel')&&q('#flow7plots[open]'),'close view only');
    await change('#fp7type','line');await click('#flow7plots [data-p7=add]');
    await wait(()=>q('#flow7plots .rs-chart svg'),'fresh series');
    ok(count()===47&&all('.rs-pick',panel()).length===1,'fresh panel did not inherit 4-point filter or second series');
    await exit();
    hit(892,'Close removed a temporary view; fresh view has 47 values and one series. No whole-form rollback button.');
  }
  async function tables(){
    for(const [kind,topic,snippet] of [['object',289,t('单个对象','one object')],['variable',290,t('单个变量','one variable')]]){
      await open(kind);await change('[data-key=cat]','sub',panel());
      await f1('#flow7plots [data-key=cat]',topic,snippet,kind==='variable'?'table':'');
      const prior=q('table',panel()).innerText;
      await click('.rs-pick-map7',panel());await pick('S12','cancel');
      ok(q('table',panel()).innerText===prior,'Cancel retains original table '+kind);
      await change('[data-key=start]','2024-07-16T08:25',panel());
      ok(all('tbody tr',panel()).length===47,'pending table filter');
      await exit();await open(kind);
      ok(all('tbody tr',panel()).length===47,'new table has full run');await exit();
    }
    await open('scatter');await change('[data-field=kind]','node',panel());
    await f1('#flow7plots [data-field=var]',278,t('同一保存时刻','common saved time'),'scatter');
    const old=ids(),before=snap();
    await click('.rs-pick-map7',panel());await pick('J8','cancel');
    ok(ids()===old&&before===snap(),'Cancel retains scatter pairs');
    await exit();
    hit(797,'Cancelled table pick S12 and scatter pick J8. Exiting with unsubmitted dates leaves full run on reopen.');
    hit(798,'F1 reached object 289, variable 290 and scatter 278. Resume kept the work in place.');
  }
  async function stats(){
    const launch=async()=>{Flow7Analytics.open('events');await wait(()=>q('#fa7threshold')&&!q('#fa7apply').disabled,'events')};
    await launch();await change('#fa7kind','sys');await change('#fa7var',4);await change('#fa7period','event');
    await change('#fa7threshold',1000);await click('#fa7apply');
    ok(q('.fa7cards strong').textContent==='1','one event applied');
    await change('#fa7threshold',4000);await f1('#fa7threshold',288,t('未提交','pending'),'threshold');
    ok(q('#fa7threshold').value==='4000'&&q('.fa7cards strong').textContent==='1','return kept pending text and last analysis');
    await click('#fa7close');await launch();
    ok(q('#fa7threshold').value==='1000'&&q('.fa7cards strong').textContent==='1','pending input discarded only');
    await change('#fa7threshold',4000);await click('#fa7apply');await click('#fa7close');await launch();
    ok(q('#fa7threshold').value==='4000'&&q('.fa7cards strong').textContent==='0','applied filter retained across close');
    await change('#fa7kind','sub');const prior=q('#fa7id').value;
    await click('#fa7mapID');await pick('S7','cancel');ok(q('#fa7id').value===prior,'cancel statistical object');
    await click('#fa7calibration');await f1('#fa7kind',169,t('缺口','missing'));
    await click('#fa7close');
    hit(874,'Close discards pending 4000 but retains applied 1000. Reapply 4000 and reopen: zero events; cancel S7 retained prior object.');
    hit(875,'F1 threshold 288 vs calibration 169');
  }
  async function profile(){
    await open('profile');await click('.rs-pick-map7',panel());
    await f1('#f7selectRoute select',271,t('上游','upstream'),'route');
    ok(q('#f7selectRoute [data-redo]'),'two-node controls remain');await click('#f7selectRoute [data-cancel]');await exit();
    hit(765,'Profile route help remains 271, distinct from 294');
  }
  async function cycle(l){
    lang=l;meta=null;runData=null;
    applyData({text:real.text,name:'Brookside.inp',path:''});meta=structuredClone(real.meta);runData={report:''};
    const before=source;
    await series();await tables();await stats();await profile();
    ok(source===before&&!q('dialog[open]'),'model unchanged, all dialogs closed');
  }
  window.execute=preview=>{
    window.wantPreview=preview;
    window.FlowLearn={open(){},openBook:''};window.Workbench={open(){},busy(){return false}};
    window.ProjectBook={busy(){return false}};window.Outside={busy(){return false}};
    window.toast=x=>notes.push(String(x));
    window.api=async(method,p)=>{
      if(method==='dirty')return true;
      if(method==='series')return real.data[p.kind][p.id][p.var];
      if(method==='slice')return Object.fromEntries(Object.entries(real.data[p.kind]).map(([id,d])=>[id,d[p.var][p.index]]));
      unexpected.push(method);throw Error('Unexpected API '+method);
    };
    (async()=>{await cycle('zh');await cycle('en');ok(!issues.length&&!unexpected.length,'clean');
      return {checks,marks,help,stages,unexpected};
    })().then(out=>window.finished=out).catch(e=>window.finished={error:e.message,stack:e.stack,checks,marks,help,stages,unexpected,issues,notes});
  };
})();
