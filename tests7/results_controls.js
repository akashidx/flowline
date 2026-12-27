/* Hidden local WebView2 validation against one frozen SWMM output. */
(()=>{
const q=(s,e=document)=>e.querySelector(s),list=(s,e=document)=>Array.from(e.querySelectorAll(s));
const t=(a,b)=>lang==='en'?b:a;
const pause=(n=15)=>new Promise(r=>setTimeout(r,n));
let count=0,routes=[],values=[],checkpoints=[],notes=[],files=[],stages=[],text=[],images=[],rpc=[];
function ok(cond,label){
 if(!cond||issues.length)throw Error([lang,count,label,...issues,q('#fp7hint')?.textContent,q('#f7preview section')?.textContent,q('#fa7alert')?.textContent].join(' '));
 count++;
}
function hit(ids,detail){for(const id of ids)checkpoints.push({id,lang,detail})}
async function wait(fn,label){
 for(let k=0;k<100;k++){if(fn())return;await pause()}
 ok(false,label);
}
const click=async (s,e)=>{
 const x=q(s,e);ok(x&&!x.disabled,'click '+s);
 const dlg=x.closest('dialog[open]');x.click();await pause();
 // onclose is an animation-frame task in WebView2, and can run later in
 // a nonvisible test than a 15 ms timeout. Do not operate a closed form.
 if(dlg&&dlg.isConnected&&!dlg.open&&dlg.id!=='dialog')await wait(()=>!dlg.isConnected||dlg.open,'close '+dlg.id);
};
const change=async (s,v,e)=>{const x=q(s,e);ok(x,'change '+s);x.value=v;ok(x.value===String(v),'set '+s+' '+v);x.dispatchEvent(new Event('change',{bubbles:true}));await pause()};
const press=(s,e)=>click('[data-p7="'+s+'"]',e);
const capture=async key=>{
 key=lang+'-'+key;
 const a=q('#f7selectRoute')||q('#f7preview')||q('#f7appearance')||q('dialog[open]')||q('#workspace');
 ok(a.scrollWidth<=a.clientWidth+3,key+' outer overflow');
 for(const svg of list('.rs-chart svg'))ok(!/NaN|Infinity|undefined/.test(svg.outerHTML),'invalid svg');
 stages.push([key,count,innerWidth,innerHeight]);
 if(!window.wantPreview)return;
 await new Promise(done=>{window.pending=key;window.advance=()=>{window.pending=null;done()}});
};
const bridge=args=>new Promise((res,rej)=>{
 const h=e=>{chrome.webview.removeEventListener('message',h);const r=e.data;if(r.error)rej(Error(r.error));else res(r)};
 chrome.webview.addEventListener('message',h);
 chrome.webview.postMessage(JSON.stringify(args));
});
function init(){
 window.FlowLearn={open(){},openBook:''};window.Workbench={open(){},busy(){return false}};
 window.ProjectBook={busy(){return false}};window.Outside={busy(){return false}};
 Object.defineProperty(navigator,'clipboard',{value:{writeText:async val=>{text.push(val)},write:async items=>{images.push(await items[0].getType('image/png'))}}});
 if(typeof ClipboardItem==='undefined')window.ClipboardItem=class {constructor(x){this.data=x}getType(k){return this.data[k]}};
 window.toast=(x)=>notes.push(String(x));
 window.api=async (method,a)=>{
  if(method==='readObserved')return fileText;
  if(method==='dirty')return true;
  if(method==='series')return real.data[a.kind][a.id][a.var];
  if(method==='slice')return Object.fromEntries(Object.entries(real.data[a.kind]).map(([id,d])=>[id,d[a.var][a.index]]));
  if(method==='saveText'){files.push(a);return true}
  if(method==='observedExample')return real.lesson;
  if(method==='print7'){ok(a.op!=='printer','no physical printer');const result=await bridge(a);rpc.push(a.op+'-'+a.kind);return result}
  throw Error('unexpected '+method);
 };
}


let fileText='';
const chart=()=>q('#flow7plots .rs-chart svg');
const draw=async type=>{Flow7Plots.open(type);await wait(()=>q('#flow7plots .rs-chart svg,#flow7plots .fp7tabletop'),type)};
const f=s=>'#f7appearance '+s,cv=(key,val)=>change(f('[data-k='+key+']'),val),ck=key=>click(f('[data-k='+key+']'));
const tab=i=>click(f('[data-tab="'+i+'"]')),style=async (i=3)=>{await click('#flow7plots .rs-appearance7');if(i)await tab(i)};
const apply=async()=>{await click(f('[data-ok]'));ok(!q('#f7appearance'),'style applied '+q('#f7appearance section')?.textContent)};
const series=(i,key,v)=>change('[data-field='+key+']',v,list('#flow7plots .rs-pick')[i]);
const idx=k=>change('#fp7index',k);
const item=(n,j=0)=>q('[data-bar7="'+j+'"][data-index7="'+n+'"]',chart());
const put=async(name,ext)=>{
 const b=list('#flow7plots .rs-export button').find(b=>b.textContent.includes(ext.toUpperCase()));
 ok(b,name+' button '+ext);b.click();await pause();
 const v=files.at(-1);ok(v?.ext===ext,'saved '+ext);
 await bridge({op:'evidence',file:v.text,name,lang,ext});return v.text;
};
const asPdf=async ()=>{
 await click('#flow7plots .fgprint7');await wait(()=>q('#f7paper image'),'preview graphic');
 await click('#f7preview [data-save]');await wait(()=>q('#f7preview section')?.textContent.includes('.pdf'),'saved PDF');
 await click('#f7preview [data-close]');
};
const cssMode=async mode=>{await style();await cv('stacking',mode);await apply()};
const okAt=(v,x)=>ok(Math.abs(+v-x)<1e-6,'expected '+x+' got '+v);
const idList=()=>list('#flow7plots .rs-pick [data-field=id]').map(x=>x.value).join(',');
const begin=l=>{lang=l;meta=null;runData=null;applyData({text:real.source,name:'Brookside.inp',path:''});meta=structuredClone(real.meta);runData=real.runData;};
const help=[];
async function checkHelp(k){
 const top=q(k);ok(top,'help subject '+k);
 const got=HelpDesk7.contextual(top);
 help.push([lang,k,got,q('#h7context p')?.textContent||'']);
 if(got){ok(q('#h7context[open]'),'F1 dialog');await click('#h7context .go')}
}
async function cycle(l){
 begin(l);
 const before=Flow7Figures.initial(meta,'line');
 for(const key of ['stacking','diagram','pieAngle','piePattern','pieCircle'])delete before[key];
 ok(Flow7Figures.readStyles([['line',before]]).line.diagram==='line','legacy defaults');
 let blocked=false;try{Flow7Figures.readStyles([['line',{...before,diagram:'unknown'}]])}catch{blocked=true}
 ok(blocked,'invalid diagram');
 await draw('line');
 await series(0,'kind','sys');await series(0,'var',1);
 await style();ok(q(f('[data-k=stacking]')).options.length===4,'4 states');
 await cv('diagram','columns');await cv('stacking','none');await cv('fillColor','#b3241d');await apply();
 okAt(item(11).dataset.high7,52);
 ok(q('[fill="#b3241d"]',chart()),'rain fill');await put('rain','svg');
 await style();await cv('diagram','line');await apply();
 ok(!item(11),'restore line');
 await series(0,'kind','sub');await series(0,'id','S1');await series(0,'var',4);
 await click('#flow7plots .rs-add');ok(idList()==='S1,S2','S1 + S2');
 await cssMode('side');ok(+item(11).getAttribute('x')+ +item(11).getAttribute('width')<=+item(11,1).getAttribute('x'),'side non-overlap');
 await cssMode('stacked');const a=real.data.sub.S1[4][11],b=real.data.sub.S2[4][11];
 okAt(item(11).dataset.high7,a);okAt(item(11,1).dataset.low7,a);okAt(item(11,1).dataset.high7,a+b);
 await style();await cv('stacking','percent');await cv('fill','grid');
 await apply();okAt(item(11).dataset.high7,100*a/(a+b));okAt(item(11,1).dataset.high7,100);
 ok((await put('bar','svg')).includes('data-stack7="percent"'),'percentage SVG');
 ok((await put('bar','csv')).includes(String((a/(a+b))*100)),'exact percentage CSV');
 await asPdf();await capture('stack');
 hit([176],'System rainfall 52, side, signed stack, percent and graphic exports');
 await idx(12);await style();await cv('diagram','pie');await cv('pieAngle',60);await ck('piePattern');
 await capture('pieopts');await apply();
 okAt(q('[data-slice7="0"]',chart()).dataset.share7,100*a/(a+b));
 ok(q('pattern',chart())&&chart().textContent.includes('09:00:00'),'pattern + selected date');
 const path=q('[data-slice7]',chart()).getAttribute('d'),arc=path.match(/ A([\d.]+) ([\d.]+)/);
 ok(arc[1]===arc[2],'circle');await capture('pie');
 ok((await put('pie','svg')).includes('data-pie7="pie"'),'pie SVG');
 ok((await put('pie','csv')).includes('09:00:00'),'pie CSV');await asPdf();
 await style();await cv('pieAngle',361);await click(f('[data-ok]'));ok(q(f('section')).textContent,'reject rotation');
 await cv('pieAngle',360);await ck('pieCircle');await ck('piePattern');await apply();
 const next=q('[data-slice7]',chart()).getAttribute('d'),ring=next.match(/ A([\d.]+) ([\d.]+)/);
 ok(ring[1]!==ring[2]&&path!==next&&!q('pattern',chart()),'ellipse + 360');
 await change('#flow7plots .rs-pie-index',13);ok(q('#fp7index').value==='13'&&chart().textContent.includes('09:05:00'),'pie to shared clock');
 await series(1,'id','S3');await idx(41);ok(!q('[data-slice7]')&&q('[data-reason7]').textContent.includes(t('零','Zero')),'zero pie');
 await cssMode('percent');ok(!item(40)&&q('[data-omitted7="40"]'),'zero omission');
 await series(0,'kind','link');await series(0,'id','P8');await series(0,'var',0);
 await series(1,'kind','link');await series(1,'id','P1');await series(1,'var',0);
 ok(!item(4)&&q('[data-omitted7="4"]'),'negative omission');
 const csv=await put('negative','csv');ok(csv.includes(t('负值','Negative')),'negative CSV');
 await cssMode('stacked');okAt(item(4).dataset.high7,real.data.link.P8[0][4]);okAt(item(4,1).dataset.low7,0);
 await put('negative','svg');await idx(5);await style();await cv('diagram','pie');await apply();
 ok(!q('[data-slice7]')&&q('[data-reason7]').textContent.includes(t('负值','Negative')),'negative pie blocked');
 await capture('negative');
 await series(1,'id','P8');ok(q('[data-reason7]').textContent.includes(t('重复','duplicate')),'duplicates blocked');
 await series(1,'var',1);ok(q('[data-reason7]').textContent.includes(t('单位','unit')),'mixed units blocked');
 await series(1,'id','P1');await series(1,'var',0);await idx(12);
 await style();await cv('diagram','line');await apply();
 hit([177,178,179,180],'Flowline extension, pie position, date, reject undefined, 0–360, circle, ellipse and patterns');
 await checkIndividual();
}
async function checkIndividual(){
 await checkHelp('#flow7plots');
 await series(0,'kind','sub');await series(0,'id','S1');await series(1,'kind','sub');await series(1,'id','S2');
 await click('#flow7plots [data-sort="1"]');ok(idList()==='S2,S1','line down');
 await click('#flow7plots [data-sort="-1"]:not(:disabled)');ok(idList()==='S1,S2','line up');
 await click('#flow7plots .rs-close');ok(idList()==='S2','delete one');
 await click('#flow7plots .rs-add');
 await change('.rs-yaxis7','left',list('.rs-pick')[0]);await change('.rs-yaxis7','right',list('.rs-pick')[1]);
 await style(0);await checkHelp('#f7appearance');
 await cv('title','Cancel this');await click(f('[data-cancel]'));ok(!chart().textContent.includes('Cancel this'),'cancel title');
 await style(0);await cv('title','Computed');await cv('titleFont','Consolas');await cv('background','#d7efef');await cv('gradient','#e7d8c8');
 await tab(1);await cv('name','Date');await ck('grid');await cv('step',5);
 await change(f('[data-index]'),2);await ck('invert');await ck('grid');await cv('font','Arial');
 await cv('min',0);await cv('max',350);await cv('step',50);await cv('name','Incoming');
 await tab(2);await ck('transparent');await cv('legendColor','#e2ffef');await ck('legendFrame');await ck('legendShadow');await cv('legendFont','Arial');await cv('symbol',28);
 await tab(3);await change(f('[data-index]'),1);await cv('width',4);await cv('name','Label 2');
 await cv('markerColor','#8e3d18');await cv('marker','circle');await cv('radius',5);await cv('fill','stripes');await cv('fillColor','#7d5390');await cv('labelColor','#9d4d10');await ck('showValues');await ck('labelBox');await ck('leader');
 await click(f('[data-default]'));await apply();
 const g=chart(),cap=Flow7Plots.copyTarget().svg;
 ok(q('stop[stop-color="#d7efef"]',g)&&q('stop[stop-color="#e7d8c8"]',g)&&q('text[font-family^="Consolas"]',g).textContent==='Computed','gradient font');
 ok(g.fg7.Y(0,true)<g.fg7.Y(100,true)&&g.fg7.style.axes[2].step===50&&q('text[font-family^="Arial"]',g),'right inverse axis + ticks');
 ok(g.textContent.includes('Date')&&g.textContent.includes('Incoming'),'axis titles');
 ok(q('[fill="#e2ffef"][stroke="#bdcfd3"]',cap)&&q('[opacity=".15"]',cap)&&q('[data-fg-legend] [font-family^="Arial"]',cap),'legend fill border shadow font');
 ok(q('circle[fill="#8e3d18"][r="5"]',g)&&q('[stroke="#7d5390"]',g)&&q('[stroke-width="4"]',g),'marker hatch width');
 ok(q('[data-sample-label][fill="#9d4d10"]:not([paint-order])',g)&&q('path[stroke="#9d4d10"]',g),'label + leader');
 await style(2);await ck('legend');await apply();ok(!q('[data-fg-legend]',Flow7Plots.copyTarget().svg),'legend disabled');
 await style(2);await ck('legend');await apply();
 await change('#flow7plots .rs-from','2024-07-16T08:25');await change('#flow7plots .rs-to','2024-07-16T08:40');
 await click('#flow7plots .rs-range');ok(Flow7Plots.copyTarget().text.split('\r\n').length===5,'select four points');
 await press('exit');await draw('line');ok(chart().fg7.style.title===''&&chart().fg7.style.legendFont==='Arial'&&chart().fg7.style.axes[2].max==='','styles persist but names + bounds reset');await press('exit');
 hit([123,124,125,126,129,132,134,138,139,143,146,147,148,152,154,155,157,158,166,170,171,175,183,184,185,187,896,897,898,899,901,902,915,916],'edits, cancel, axes, labels, legend, line/marker order');
 await draw('profile');
 await style(0);await checkHelp('#f7appearance');await cv('title','Ignore');await click(f('[data-cancel]'));
 ok(!chart().textContent.includes('Ignore'),'cancel profile');
 await style(0);await cv('panel','#eaeafa');await cv('background','#d5e1d1');await cv('pipe','#889988');await cv('water','#289975');
 await cv('title','Branch');await cv('titleFont','Consolas');await ck('pipesOnly');
 await tab(1);await cv('name','Distance');await cv('font','Arial');await ck('grid');
 await change(f('[data-index]'),1);await cv('name','Head');await cv('min',8);await cv('max',24);await cv('step',2);
 await tab(2);await ck('labelsTop');await ck('labelsPlot');await cv('nodeSize',13);await cv('arrows',19);await click(f('[data-default]'));await apply();
 ok(q('[fill="#eaeafa"]',chart())&&q('[stop-color="#d5e1d1"]',chart())&&q('polygon[fill="#889988"]',chart())&&q('polygon[fill="#289975"]',chart()),'profile colours');
 ok(!q('path[stroke="#7e93a0"]',chart())&&chart().textContent.includes('Branch')&&q('[fill="#31556a"][font-size="13"]',chart()),'profile pipes and top');
 ok(q('text[font-family^=Arial]',chart())&&chart().textContent.includes('Head')&&chart().textContent.includes('Distance'),'profile fonts');
 ok([0,1].every(i=>chart().fg7.style.axes[i].grid)&&chart().fg7.style.axes[1].min===8,'profile limits and grids');
 await style(0);await ck('pipesOnly');await tab(1);await change(f('[data-index]'),1);ok(q(f('[data-extrema]')).textContent.includes('…'),'profile data range');await click(f('[data-auto]'));
 await tab(2);await ck('labelsPlot');await apply();ok(chart().fg7.style.axes[1].step===''&&q('[stroke="#647f8e"]',chart()),'scale auto, leader');
 await click('#flow7plots .rs-pick-map7');await checkHelp('#f7selectRoute');await click('#f7selectRoute [data-cancel]');
 await press('exit');
 hit([719,720,721,722,723,724,725,726,727,728,729,730,731,732,733,734,735,736,737,738,739,740,741,742,743,744,745,746,747,748,749,765],'profile axes colours pipes labels defaults cancel');
 await draw('scatter');await series(0,'kind','node');await series(0,'id','J8');await series(0,'var',1);
 await series(1,'kind','link');await series(1,'id','P8');await series(1,'var',0);
 await change('#flow7plots .rs-from','2024-07-16T08:25');await change('#flow7plots .rs-to','2024-07-16T08:40');await click('#flow7plots .rs-range');
 ok(list('[data-point7]',chart()).length===4&&chart().textContent.includes('J8')&&chart().textContent.includes('P8'),'four instant pairs');await press('exit');
 await draw('variable');const obj=q('#flow7plots .rs-side');await change('[data-key=cat]','sub',obj);await change('[data-key=var]',4,obj);
 const order=()=>list('#flow7plots thead th').map(h=>h.textContent).join();
 const key=order();await click('[data-move="1"]',obj);ok(order()!==key,'column down');await click('[data-move="-1"]:not(:disabled)',obj);ok(order()===key,'column up');
 await click('[data-col]:checked',obj);ok(list('#flow7plots thead th').length===3,'remove column');
 await change('[data-key=start]','2024-07-16T08:25',obj);await change('[data-key=end]','2024-07-16T08:40',obj);await press('range',obj);
 ok(list('#flow7plots tbody tr').length===4,'date filter');await press('exit');
 hit([800,801,802,803,805,807,808,809,811,812,813,814,815,816,817,818,819,820],'range, X and Y, remove, reorder');
 await Flow7Analytics.open('events');await pause();await checkHelp('#flow7analytics');await change('#fa7kind','sys');await change('#fa7var',4);
 await change('#fa7metric','peak');await change('#fa7period','event');await change('#fa7gap',1);await change('#fa7threshold',1000);
 await change('#fa7volume',100000);await click('#fa7apply');
 ok(q('.fa7cards strong').textContent==='0','volume rejected');
 await change('#fa7volume',0);await click('#fa7apply');ok(q('.fa7cards strong').textContent==='1','volume allowed');
 await click('#fa7calibration');await change('#fa7kind','sub');await change('#fa7id','S1');await change('#fa7var',4);
 fileText=real.lesson;await click('#fa7import');await checkHelp('.fa7modal[open]');
 await change('#fa7format','csv');await click('#fa7pick');ok(q('#fa7agree')&&q('#fa7synth').disabled,'picked file');
 await click('#fa7cancel');ok(!Flow7Analytics.lookup(meta,{kind:'sub',id:'S1',var:4}),'cancel import');
 await click('#fa7import');await change('#fa7format','csv');await click('#fa7pick');await click('#fa7agree');await click('#fa7confirm');
 const reads=()=>Flow7Analytics.lookup(meta,{kind:'sub',id:'S1',var:4}).column;ok(reads().size===43,'register 43');
 await click('#fa7edit');await checkHelp('#fa7stationEdit');q('#fa7stationEdit textarea').value='2024-07-16 09:00:00 1';await click('#fa7stationEdit [data-cancel]');
 ok(reads().size===43,'cancel edit');await click('#fa7edit');q('#fa7stationEdit textarea').value='2024-07-16 09:00:00 1';await click('#fa7stationEdit [data-save]');
 ok(reads().size===1&&[...reads().values()][0]===1,'single value change');await click('#fa7close');
 hit([116,117,118,119,120,121,863,873,875,876,877,878,879],'browse stub S1, cancel, apply, thresholds 100000 and 0');
 navigate('map');await pause();
 for(const k of ['node','link','sub']){
   await change('#kind',k);await change('#variable',k==='sub'?4:0);const slider=q('#timeSlider');slider.value=11;slider.oninput({target:slider});await pause();
   const id=meta.ids[k][0];ok(cart.shown7.kind===k&&cart.access7().results[id]===real.data[k][id][k==='sub'?4:0][11],'sliced '+k);
 }
 ok(q('#modelTime').textContent==='2024-07-16 09:00:00'&&q('#progress').textContent==='12 / 47','clock');
 hit([567,568,569,570,571,572,573,574],'map 3 themes and real clock');
}
window.execute=preview=>{
 window.wantPreview=preview;
 (async()=>{init();await cycle('zh');await cycle('en');ok(!issues.length,'no errors');return{count,checkpoints,help,stages}})()
 .then(out=>window.finished=out).catch(e=>window.finished={count,error:e.message,stack:e.stack,notes,issues,checkpoints,help,stages});
};
})();
