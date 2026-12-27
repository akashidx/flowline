/* Exercise transaction boundaries against real saved SWMM output.
 * All browser events and exports stay inside the isolated local test host. */
(()=>{
  const q=(s,p=document)=>p.querySelector(s),list=(s,p=document)=>Array.from(p.querySelectorAll(s));
  const tick=()=>new Promise(resolve=>setTimeout(resolve,20));
  const t=(a,b)=>lang==='zh'?a:b;
  const unexpected=[],files=[],reads=[],checks=[],notes=[],stages=[],exports={},order={},controls={},windows={};
  let fileText='';
  const active=()=>q('.fp7active'),draft=()=>q('#fg72dlg[open]'),item=()=>q('#fg72item[open]');
  function ok(value,label){
    if(!value||issues.length)throw Error([lang,checks.length,label,...issues,...notes.slice(-1),q('[role=alert]',item()||draft()||document)?.textContent].join(' '));
    checks.push(label);
  }
  async function wait(fn,msg){
    for(let i=0;i<75&&!fn();i++)await tick();
    ok(fn(),msg)
  }
  async function click(s,p=document){
    const b=typeof s==='string'?q(s,p):s;
    ok(b&&!b.disabled,'button '+(typeof s==='string'?s:b?.textContent));
    const host=b.closest('dialog[open]');b.click();await tick();
    if(host?.isConnected&&!host.open)await wait(()=>!host.isConnected||host.open,'modal closed');
  }
  async function set(s,value,p=document){
    const el=q(s,p);ok(el&&!el.disabled,'input '+s);
    el.value=String(value);
    ok(el.value===String(value),'set '+value);
    el.dispatchEvent(new Event('input',{bubbles:true}));el.dispatchEvent(new Event('change',{bubbles:true}));
    await tick()
  }
  const edit=(k,value,p=draft())=>set('[data-d="'+k+'"]',value,p);
  const doIt=(key,p=draft())=>click('[data-do="'+key+'"]',p);
  const dismiss=(apply,p=draft())=>click(apply?'[data-ok]':'[data-cancel]',p);
  const cmp=()=>Flow7Plots.copyTarget().text;
  const cols=()=>list('thead th',active()).slice(1).map(o=>o.textContent.split(' (')[0]);
  const entry=async n=>{
    const id=Flow7Catalog[n-1][4];await Flow7.go(id);await tick();ok(id,'route '+n+' '+id)
  };
  async function start(kind){
    if(typeof kind==='number')await entry(kind);
    else Flow7Plots.open(kind);
    await wait(()=>q('.fp7active .rs-chart svg,.fp7active tbody tr'),'ready '+kind)
  }
  async function show(){
    await click('.fg72launch',active()||q('#flow7analytics'));
    ok(draft(),'opened new selector')
  }
  async function help(topic,context=draft()){
    await click('[data-help]',context);
    ok(q('#h7context')?.dataset.topic===String(topic),'F1 '+topic);await click('#h7context .go')
  }
  async function capture(label){
    const node=item()||draft()||q('.fa7modal[open]')||q('dialog[open]');
    ok(node.scrollWidth<=node.clientWidth+2,'width '+label);
    for(const s of list('.fg72body,.fg72dates,footer',node))if(s.offsetWidth)
      ok(s.scrollWidth<=s.clientWidth+2,'child width '+label+' '+s.className);
    label=lang+'-'+label;stages.push(label);
    if(window.wantPreview)await new Promise(finish=>{window.pending=label;window.advance=()=>{window.pending=null;finish()}})
  }
  async function dates(a='08:50',b='09:05'){
    await edit('begin','2024-07-16T'+a);await edit('end','2024-07-16T'+b);
  }
  async function pick(id){
    await doIt('map',item()||draft());
    await set('#f7selectRoute select',id);await click('#f7selectRoute [data-accept]')
  }
  const leave=()=>click('#flow7plots [data-p7=exit]');
  async function line(){
    await start(204);
    await set('[data-field=kind]','sub',active());
    await set('[data-field=id]','S1',active());
    await set('[data-field=var]',4,active());
    await click('.rs-add',active());
    const before=cmp(),count=reads.length;
    const latest=()=>list('[data-field=id]',active()).map(o=>o.value).join();
    ok(latest()==='S1,S2','initial subjects');
    await show();await help(293);
    await doIt('edit');await help(294,item());
    await pick('S12');await edit('axis','right',item());await edit('legend','Lost',item());
    await dismiss(false,item());
    ok(q('[data-slot="0"] strong',draft()).textContent.includes('S1'),'cancel inner edit');
    await doIt('add');await pick('S12');await edit('legend','Also discarded',item());await dismiss(true,item());
    await doIt('remove');await doIt('down');await dates();await click('[data-d=elapsed]',draft());
    ok(latest()==='S1,S2'&&cmp()===before&&reads.length===count,'no interim series or load');
    await dismiss(false);
    ok(latest()==='S1,S2'&&cmp()===before&&!q('.fp7elap',active()).checked,'roll back add, remove, move, clock, dates');
    controls[lang].push(892);
    await show();await doIt('edit');await pick('S8');await edit('axis','left',item());
    await edit('legend','River <A>',item());await capture('edit');await dismiss(true,item());
    await doIt('add');await pick('S12');await edit('axis','right',item());await edit('legend','Right',item());await dismiss(true,item());
    await doIt('remove',q('[data-slot="1"]',draft()));await doIt('down');await click('[data-d=elapsed]',draft());
    await dates('09:05','08:50');await dismiss(true);
    ok(draft()&&cmp()===before,'reject reversed window without mutating');
    await dates();await capture('series');await dismiss(true);
    await wait(()=>latest()==='S12,S8'&&q('.rs-chart svg',active()),'ordered S12 S8');
    ok(cmp().split('\r\n').length===5&&cmp().includes('08:50:00'),'four samples');
    ok(q('.rs-main',active()).textContent.includes('River <A>')&&!q('.rs-main test',active()),'safe legend');
    ok(q('.fp7elap',active()).checked&&q('.rs-yaxis7',active()).value==='right','clock and axes committed');
    const now=cmp();
    await show();await doIt('edit');await edit('var',1,item());await edit('axis','left',item());await dismiss(true,item());
    await dismiss(true);ok(draft()&&q('[role=alert]',draft()).textContent&&now===cmp(),'invalid axes rejected');
    if(draft().requestClose)draft().requestClose();else draft().close();
    await wait(()=>!q('#fg72dlg'),'native close request');
    ok(now===cmp(),'cancel request kept original');controls[lang].push(891);
    await leave();
  }
  async function report(){
    await start('scatter');
    let before=cmp();await show();await help(278);
    const pairs=async()=>{
      const [x,y]=q('.fg72pair',draft()).children;
      await edit('kind','node',x);await edit('id','J8',x);await edit('var',1,x);
      await edit('kind','link',y);await edit('id','P8',y);await edit('var',0,y);await dates()
    };
    await pairs();await dismiss(false);ok(before===cmp(),'scatter cancel both axes');
    await show();await pairs();await capture('scatter');await dismiss(true);
    await wait(()=>list('[data-point7]',active()).length===4,'four XY pairs');
    ok(cmp().includes('J8')&&cmp().includes('P8'),'scatter commits both objects');
    await leave();await start(82);
    before=cmp();
    const configureObject=async()=>{
      await edit('kind','node');await pick('J8');await doIt('down');await doIt('drop');await click('[data-d=elapsed]',draft());await dates()
    };
    await show();await help(289);await configureObject();await dismiss(false);
    ok(cmp()===before,'single object table cancelled');
    await show();await configureObject();await capture('one');await dismiss(true);
    await wait(()=>list('tbody tr',active()).length===4,'single object commit');
    ok(q('[data-key=id]',active()).value==='J8'&&q('[data-key=elapsed]',active()).checked,'J8 elapsed applied');
    await leave();await start(83);
    await set('[data-key=cat]','sub',active());await set('[data-key=var]',4,active());
    const original=cmp(),saved=cols();
    const variable=async()=>{
      await pick('S12');await doIt('drop');await doIt('up',q('[data-index="2"]',draft()));
      await set('input[type=search]','S7',draft());await click('.fg72columns>div:first-child button',draft());
      await dates();
    };
    await show();await help(290);await variable();await dismiss(false);
    ok(cmp()===original&&saved.join()===cols().join(),'variable table cancelled');
    await show();await variable();await capture('many');await dismiss(true);
    await wait(()=>list('tbody tr',active()).length===4,'variable table commit');
    order[lang]=cols();ok(cols().join()==='S2,S12,S3,S7','four chosen columns '+cols().join());
    await click('[data-p7=csv]',active());exports[lang]['variables.csv']=files.at(-1).text;
    await leave();windows[lang].push(83);controls[lang].push(797);
  }
  async function statistics(){
    await entry(199);await set('#fa7kind','sys');await set('#fa7var',4);
    await set('#fa7threshold',1000);await click('#fa7apply');
    const state=()=>JSON.stringify([q('#fa7kind').value,q('#fa7metric').value,q('#fa7threshold').value,q('#fa7period').value,q('#fa7content').innerText]);
    const before=state(),n=reads.length;
    await show();await help(288);await edit('kind','sub');await pick('S7');await edit('metric','total');
    await edit('period','day');await edit('minVolume',15);await edit('threshold',7);await dates();
    ok(state()===before&&reads.length===n,'pending statistical changes remain isolated');
    await dismiss(false);ok(state()===before,'all event criteria discarded');
    await show();await edit('gap',-1);await dismiss(true);ok(draft()&&state()===before,'negative gap rejected');
    await edit('gap',1);await edit('minVolume',100000);await edit('threshold',200);await capture('events');await dismiss(true);
    ok(q('.fa7cards strong').textContent==='0'&&q('#fa7gap').value==='1','committed minimum volume excludes event');
    await show();await edit('period','year');await edit('threshold',0);await edit('minVolume',0);await edit('metric','total');await dismiss(true);
    ok(q('#fa7table').textContent.includes('10091.989'),'year sum');
    await click('#fa7close');await entry(199);ok(q('#fa7period').value==='year','accepted settings stored');
    await click('#fa7close');controls[lang].push(874);
  }
  async function calibrate(){
    meta=null;runData=null;fileText=real.lesson;
    await entry(71);await set('#fa7stage [data-kind]','csv');await click('#fa7stage [data-pick]');
    await set('#fa7stage [data-label]','Brookside S1');
    await click('#fa7stage [data-ok]');meta=structuredClone(real.meta);runData={report:''};
    await entry(145);await set('#fa7kind','sub');await set('#fa7var',4);
    await set('#fa7id','S2');await click('#fa7useStaged');
    ok(q('#fa7confirm').disabled&&q('#fa7error').textContent,'S1 file cannot bind to S2');
    await click('#fa7cancel');await set('#fa7id','S1');await click('#fa7useStaged');
    ok(q('#fa7synth').checked&&q('#fa7synth').disabled&&q('#fa7confirm').disabled,'explicit synthetic and consent');
    await click('#fa7agree');await capture('register');await click('#fa7confirm');
    const station=()=>Flow7Analytics.lookup(meta,{kind:'sub',id:'S1',var:4});
    ok(station().column.size===43&&station().synthetic,'43 matches synthetic');
    await click('#fa7txt');exports[lang]['station.txt']=files.at(-1).text;
    await click('#flow7analytics [data-view=pairs]');await click('#fa7csv');exports[lang]['pairs.csv']=files.at(-1).text;
    await click('#fa7edit');q('#fa7stationEdit textarea').value='2024-07-16 09:00:00 1';await click('#fa7stationEdit [data-cancel]');
    ok(station().column.size===43&&station().column.get(Date.parse('2024-07-16T09:00:00Z'))===130.008,'cancel retains exact reading');
    fileText=exports[lang]['station.txt'];
    await click('#fa7import');await click('#fa7pick');await click('#fa7agree');await click('#fa7confirm');
    ok(station().column.size===43&&station().synthetic,'SWMM block text round trip');
    await click('#fa7close');windows[lang].push(71,145);
  }
  async function cycle(language){
    lang=language;meta=null;runData=null;exports[lang]={};controls[lang]=[];windows[lang]=[];
    applyData({text:real.text,name:'Brookside.inp',path:''});meta=structuredClone(real.meta);runData={report:''};
    const original=source;
    await line();await report();await statistics();await calibrate();
    ok(source===original&&!q('dialog[open]'),'no edits and no extra dialogs');
  }
  window.execute=preview=>{
    window.wantPreview=preview;window.FlowLearn={open(){}};window.Workbench={open(){},busy(){return false}};
    window.ProjectBook={busy(){return false}};window.Outside={busy(){return false}};
    window.toast=x=>notes.push(String(x));
    window.api=async(method,p)=>{
      if(method==='dirty')return true;
      if(method==='series'){reads.push(p);return real.data[p.kind][p.id][p.var]}
      if(method==='slice')return Object.fromEntries(Object.entries(real.data[p.kind]).map(([id,d])=>[id,d[p.var][p.index]]));
      if(method==='readObserved')return fileText;
      if(method==='saveText'){files.push(p);return true}
      unexpected.push(method);throw Error('Unexpected API '+method)
    };
    (async()=>{await cycle('zh');await cycle('en');ok(!issues.length&&!unexpected.length,'clean');
      return {checks:checks.length,controls,windows,order,stages,unexpected,exports};
    })().then(out=>window.finished=out).catch(e=>window.finished={error:e.message,stack:e.stack,checks:checks.slice(-5),controls,windows,stages,unexpected,issues,notes});
  };
})();
