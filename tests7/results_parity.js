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
  if(method==='dirty')return true;
  if(method==='series')return real.data[a.kind][a.id][a.var];
  if(method==='slice')return Object.fromEntries(Object.entries(real.data[a.kind]).map(([id,d])=>[id,d[a.var][a.index]]));
  if(method==='saveText'){files.push(a);return true}
  if(method==='observedExample')return real.lesson;
  if(method==='print7'){ok(a.op!=='printer','no physical printer');const result=await bridge(a);rpc.push(a.op+'-'+a.kind);return result}
  throw Error('unexpected '+method);
 };
}

async function commands(){
 const rows=[71,75,76,77,78,79,80,81,82,83,84,85,91,92,93,101,102,113,114,140,145,146,155,184,185,186,187,194,195,198,199,200,202,204];
 for(const n of rows){
   const [,,en,zh,action]=Flow7Catalog[n-1];
   const message=n+' '+action;
   ok((lang==='zh'?zh:en)&&action,'catalog '+message);
   if(action==='group'){ok([77,81].includes(n),'command group');continue}
   if(action==='plots:close'){Flow7Plots.open('line');await pause();await press('park')}
   await Flow7.go(action);await pause(40);
   if(action.startsWith('tab:')){
     ok(q('#workspace .rs-tabs [aria-pressed=true]').dataset.tab===action.split(':')[1],message);
     if(action.endsWith('summary'))ok(q('#workspace .rs-original'),message);
   }else if(action==='animation'){
     ok(q('#timeSlider')===document.activeElement,message);
   }else if(action.startsWith('analytics')){
     const cal=action.endsWith('calibration');
     ok(q(cal?'#fa7edit':'#fa7metric'),message);await click('#fa7close');
   }else if(action==='plots:close'){ok(!q('#flow7plots'),message)}
   else{
     const key=action.split(':')[1];
     const view=q('#flow7plots');
     ok(view,message);
     if(['customize','profileStyle'].includes(key)){
       await wait(()=>q('#f7appearance'),message);await click('#f7appearance [data-cancel]');
     }else if(key==='preview'){
       await wait(()=>q('#f7preview #f7paper image'),message);await click('#f7preview [data-close]');
     }else if(key==='routes')ok(q('.fp7routes'),message);
     else if(key==='tile'||key==='cascade')ok(q('[data-p7="'+key+'"][aria-pressed="true"]'),message);
     else if(key)ok(q('.fp7panel[data-type="'+key+'"]'),message);
     else ok(list('.fp7panel').length===2,'2 views');
     await press('exit');
   }
   routes.push([lang,n,action]);
 }
}

async function profiles(l){
 lang=l;meta=null;runData=null;
 const load=(text)=>applyData({text,name:'Garden.inp',path:''});
 const profile=async key=>{Flow7Plots.open('routes');await pause(40);if(key)await change('.fp7routes','file:'+key)};
 const file=q=>"#f7profileFile[open] "+q,mode=v=>change(file('[data-mode]'),v);
 const editName=v=>change(file('[data-name]'),v),commit=async()=>{await click(file('[data-commit]'));await wait(()=>!q('#f7profileFile'),'close after commit')};
 const raw=real.classic?.[0]??(real.source+'\n[PROFILES]\n"TestB           " P1 P2 P5 P7 P11\n');
 const more='; keep me\r\n"Other           " P8 P4 ; retained\r\n"Orphan          " Missing\r\n[TAGS]\r\n; tail\r\n';
 load(raw+more);const before=source;
 await profile('TestB');
 ok(q('.rs-draft7').value==='P1\nP2\nP5\nP7\nP11'&&q('.rs-start').value==='J1','quoted original loaded');
 ok(q('option[value="file:Orphan"]').disabled,'blocked missing conduit');
 await press('inp');await mode('rename');await editName('Other');ok(q(file('[data-commit]')).disabled,'duplicate refused');
 await editName('Garden 二');await capture('inpprofile');await click(file('[data-cancel]'));
 ok(source===before,'cancel file update');
 await press('inp');await mode('rename');await editName('Garden 二');await commit();
 ok(source.endsWith(more)&&source.includes('"Garden 二        " P1 P2 P5 P7 P11')&&dirty,'rename keeps all unrelated lines');
 const copy=await bridge({op:'inp',text:source});
 await historyStep(true);ok(source===before&&!dirty,'undo INP');
 await historyStep(false);ok(source===copy,'redo INP');
 load(copy);await profile('Garden 二');await press('inp');await mode('remove');await commit();
 ok(!source.includes('Garden 二')&&source.endsWith(more),'remove one');
 await profile('Other');await click('#flow7plots .rs-pop7');await press('inp');await mode('update');await commit();
 ok(source.includes('"Other           " P8  ; retained')&&source.includes('"Orphan          " Missing'),'update preserves comments');
 load(real.source.trimEnd());meta=structuredClone(real.meta);runData=real.runData;
 await profile();
 await change('#flow7plots .rs-start','J1');await change('#flow7plots .rs-end','Out1');await press('inp');await editName('Line "North"');
 await commit();ok(source.includes('[PROFILES]')&&source.includes('Line ""North""')&&!meta&&!runData&&dirty,'add profile to INP, clear old run');
 await profile('Line "North"');ok(q('.rs-draft7').value==='P1\nP2\nP5\nP7\nP11','embedded quote round trip');await press('exit');
 if(real.classic){
   load(real.classic[1]);await profile('Garden East 20');
   ok(q('.rs-start').value==='Extra14'&&q('.rs-draft7').value.split('\n').length===20,'twenty conduits, four rows');
   await press('inp');await mode('rename');await editName('Garden West 20');await commit();
   ok(source===real.classic[1].replaceAll('Garden East 20','Garden West 20'),'only four names changed');
   load(await bridge({op:'inp',text:source}));await profile('Garden West 20');
   ok(q('.rs-draft7').value.split('\n').length===20,'restore four rows');await press('exit');
 }
 const blank=real.source.replace(/\[COORDINATES\][\s\S]*?(?=\n\[|$)/i,'');
 load(blank);await profile();
 await click('#flow7plots .rs-pick-map7');
 ok(q('#f7selectRoute .fg-map').hidden,'no coordinates, dropdown fallback');
 await click('#f7selectRoute [data-redo]');
 await change('#f7selectRoute select','J8');
 await change('#f7selectRoute label:nth-child(2) select','Out1');
 await click('#f7selectRoute [data-accept]');
 ok(q('#flow7plots .rs-start').value==='J8'&&q('#flow7plots .rs-end').value==='Out1','fallback accepts valid path');
 await press('exit');
 hit([187],'INP profiles import, add, update, rename, remove, orphan, duplicate, cancel, undo, redo, preserve comments');
}

async function mapPick(scope,key,button='.rs-pick-map7',snap=false){
 await click(button,scope);
 const a=q('#f7selectRoute [data-node="'+key+'"]');
 ok(a,'map selection '+key);
 for(const type of ['pointerdown','pointerup'])a.dispatchEvent(new PointerEvent(type,{bubbles:true,button:0,clientX:10,clientY:15}));
 ok(q('#f7selectRoute select').value===key,'picked '+key);
 if(snap)await capture('objectMap');
 await click('#f7selectRoute [data-accept]');
}
async function cycle(l){
 lang=l;meta=null;runData=null;
 applyData({text:real.source,name:'Brookside.inp',path:''});
 Flow7Plots.open('profile');await pause(55);
 ok(q('.fp7static .rs-chart svg')&&!q('.rs-clock')&&!q('.rs-chart [fill="#1682c2"]'),'static INP profile');
 ok(Flow7Plots.copyTarget().text.includes('18.8')&&Flow7Plots.copyTarget().text.split('\n')[0].split('\t').length===4,'geometry + no head column');
 await change('.fp7profiles input','Static');await press('store');await capture('beforeRun');
 await press('exit');
 const staticDoc=Flow7Plots.archive();ok(staticDoc.geometryOnly&&staticDoc.routes.length===1,'static archive');
 const staticCopy=await bridge({op:'workspace',doc:staticDoc});ok(Flow7Plots.restore(staticCopy),'static route round trip');
 await Flow7Analytics.open('calibration');await change('#fa7stage [data-label]','Practice');await change('#fa7stage [data-kind]','csv');
 q('#fa7stage textarea').value=real.lesson;await click('#fa7stage [data-ok]');ok(!q('#fa7stage'),'stage');
 meta=structuredClone(real.meta);runData=real.runData;
 ok(!Flow7Plots.restore(staticDoc),'static routes not silently mixed');
 await Flow7Analytics.open('calibration');await change('#fa7kind','sub');await change('#fa7var',4);await click('#fa7useStaged');
 ok(q('#fa7agree')&&q('#fa7confirm').disabled,'confirm staged');
 await click('#fa7agree');await click('#fa7confirm');ok(q('#fa7content').textContent.includes('43 / 47'),'staged readings');
 await click('#fa7unbind');await click('#fa7close');
 navigate('map');await pause(45);
 await change('#speed7',100);await click('#play');await wait(()=>cart.index>0,'play');await click('#play');
 const was=cart.index;await pause(120);ok(was>0&&was===cart.index,'pause');
 await click('#back7');await wait(()=>cart.index!==was,'back');await click('#rewind7');ok(cart.index===0&&q('#modelTime').textContent==='2024-07-16 08:05:00','clock');
 hit([140],'100ms + forward + pause + reverse + rewind 08:05');
 cart.access7().select(cart.access7().base.subs.get('S1'));Flow7Plots.open('line');await pause(55);
 ok(q('#flow7plots [data-field=id]').value==='S1','pick from map');
 await mapPick(q('#flow7plots'),'S8','.rs-pick-map7',true);
 ok(q('#flow7plots [data-field=id]').value==='S8','map from line');
 await press('exit');
 navigate('results');await pause();
 await click('[data-tab=report]');ok(q('.rs-content pre').textContent.includes('Node Depth Summary'),'report status');
 const search=q('.rs-search');search.value='Node Depth Summary';search.dispatchEvent(new Event('input'));ok(q('.rs-content mark'),'status search');
 hit([75,113,200],'Brookside RPT Node Depth Summary');
 await click('.rs-report-tables');ok(q('.rs-content tbody tr'),'summary');
 await click('.rs-find[data-table="1"]');ok(q('.rs-content tbody tr'),'switch');
 await click('.rs-csv');ok(files.at(-1).ext==='csv','CSV');
 hit([76,114,195],'RPT summary navigation + CSV');
 await click('[data-tab=profile]');ok(q('.rs-manual7'),'legacy profile');
 await click('[data-tab=table]');ok(list('.rs-content tbody tr').length===47,'legacy table');
 await click('.rs-content th:nth-child(2)');ok(q('.rs-content th:nth-child(2)').textContent.includes('↑'),'sort');
 await click('.rs-csv');ok(files.at(-1).text.split('\r\n').length===48,'47 rows');
 hit([202],'47 samples + sort + CSV');
 await click('[data-tab=line]');ok(q('.rs-chart svg'),'legacy line');
 Flow7Plots.open('line');await pause(40);
 await click('#flow7plots .rs-add');
 const pick=list('#flow7plots .rs-pick');
 ok(pick.length===2,'two series');
 await change('#flow7plots .rs-yaxis7','right');
 await click('#flow7plots [data-sort="1"]');
 const chart=()=>q('#flow7plots .rs-chart svg');
 ok(chart().fg7.style.lines.length>=2,'multiple');
 await click('.fp7elap');ok(chart().textContent.includes(t('从模拟起点','Elapsed')),'elapsed');
 await click('.fp7elap');
 await click('#flow7plots .rs-appearance7');
 await change('#f7appearance [data-k=title]','Flow 7 <test> & '+'✓');
 await click('#f7appearance [data-k=titleItalic]');await change('#f7appearance [data-k=titleInk]','#123456');
 await change('#f7appearance [data-k=panel]','#eff8f7');await click('#f7appearance [data-k=raised]');await change('#f7appearance [data-k=depth]',55);
 await click('#f7appearance [data-tab="1"]');
 ok(q('#f7appearance [data-extrema]').textContent.includes('0 … 46'),'observed horizontal bounds');
 await change('#f7appearance [data-k=clockFormat]','dateTime');
 await change('#f7appearance [data-index]',1);
 await click('#f7appearance [data-k=bold]');await change('#f7appearance [data-k=ink]','#765432');
 await change('#f7appearance [data-k=min]',2);await change('#f7appearance [data-k=max]',1);await click('#f7appearance [data-ok]');
 ok(q('#f7appearance section').textContent.length>0,'blocked inverted bounds');
 await click('#f7appearance [data-auto]');
 await change('#f7appearance [data-k=precision]','3');
 await click('#f7appearance [data-tab="2"]');await click('#f7appearance [data-k=legendChecks]');
 await change('#f7appearance [data-k=position]','bottom');
 await click('#f7appearance [data-k=legendBold]');await click('#f7appearance [data-k=legendShadow]');
 await click('#f7appearance [data-k=legendFrame]');await change('#f7appearance [data-k=symbol]',33);
 await click('#f7appearance [data-tab="3"]');await change('#f7appearance [data-k=color]','#095487');
 await change('#f7appearance [data-k=dash]','dash');await change('#f7appearance [data-k=marker]','diamond');
 await change('#f7appearance [data-k=fill]','stripes');await change('#f7appearance [data-k=name]','A <test>');
 await click('#f7appearance [data-k=markerVisible]');await click('#f7appearance [data-k=lineVisible]');await click('#f7appearance [data-ok]');
 ok(q('#f7appearance section')?.textContent.length,'invisible series blocked');
 await click('#f7appearance [data-k=markerVisible]');await click('#f7appearance [data-k=lineVisible]');
 await change('#f7appearance [data-k=labelMode]','index');await click('#f7appearance [data-k=leader]');
 await click('#f7appearance [data-k=showValues]');await click('#f7appearance [data-default]');
 await capture('editor');
 await click('#f7appearance [data-ok]');await pause(45);
 ok(!q('#f7appearance')&&chart().textContent.includes('Flow 7 <test>'),'style applied');
 ok(q('pattern',chart())&&q('[data-depth7]',chart())&&q('[stroke="#095487"]',chart()),'render style');
 ok(q('[data-sample-label=index]',chart()),'index labels');
 ok(q('[fill="#123456"][font-style=italic]',chart()),'italic title');
 ok(chart().fg7.style.axes[1].bold&&chart().fg7.style.axes[1].ink==='#765432','bold axis');
 ok(q('[data-x7]',chart()).textContent.includes('07-16'),'clock format');
 ok(q('[data-fg-legend=bottom]',Flow7Plots.copyTarget().svg),'legend position export');
 await capture('styled');
 hit([146],'bounds, timestamp, fonts, legends, lines, marker, fill, label, visibility guard, export');
 ok(!q('test')&&q('#flow7plots .rs-key').textContent.includes('<test>'),'escaped');
 await click('#flow7plots [data-vis="1"]');ok(chart().fg7.style.lines[1].hide,'toggle legend');
 await click('#flow7plots [data-vis="1"]');
 ok(Flow7Plots.copyTarget().text.includes('2024-07-16')&&Flow7Plots.copyTarget().svg.outerHTML.includes('A &lt;test&gt;'),'target');
 hit([77,79,85,146,155,194,204],'S1 map + add + Y axes + reorder + dates/elapsed + legend + styling');
 const zone=chart().parentNode;
 const shift=(type,x,y)=>{const r=zone.getBoundingClientRect();zone.dispatchEvent(new PointerEvent(type,{clientX:r.x+(chart().fg7.L+x*(chart().fg7.R-chart().fg7.L))*r.width/chart().viewBox.baseVal.width,clientY:r.y+(chart().fg7.T+y*(chart().fg7.B-chart().fg7.T))*r.height/chart().viewBox.baseVal.height,shiftKey:true}))};
 shift('pointerdown',.25,.25);shift('pointermove',.75,.7);shift('pointerup',.75,.7);
 ok(chart().fg7.style.axes[0].min>0&&chart().fg7.style.axes[0].max<47,'shift drag');
 zone.dispatchEvent(new Event('dblclick'));ok(chart().fg7.style.axes[0].min==='','auto-scale');
 await press('park');ok(!q('#flow7plots'),'park');Flow7Plots.open('preview');await wait(()=>q('#f7paper image'),'chart preview');
 await click('#f7preview [data-image]');ok(images.at(-1)?.size>500,'copy PNG');
 await change('#f7preview [data-paper]','A3');await wait(()=>q('#f7paper image'),'A3 preview');
 await click('#f7preview [data-save]');await wait(()=>q('#f7preview section')?.textContent.includes('.pdf'),'chart PDF');
 await capture('preview');
 await click('#f7preview [data-close]');// Generic graph PDF and isolated clipboard. Editor previews have separate tests.
 await change('#fp7type','scatter');await press('add');const s=q('#flow7plots [data-type=scatter]');
 await change('[data-field=kind]','node',q('.rs-pick',s));
 await change('[data-field=kind]','link',list('.rs-pick',s)[1]);await mapPick(q('.rs-pick',s),'J4');await mapPick(list('.rs-pick',s)[1],'P6');
 ok(list('[data-field=id]',s).map(x=>x.value).join(',')==='J4,P6','pick scatter X and Y');
 ok(q('.rs-chart svg circle',s)&&list('.rs-pick',s).length===2,'scatter XY');
 await click('.rs-appearance7',s);await click('#f7appearance [data-tab="3"]');
 ok(q('#f7appearance [data-k=dash]').disabled&&q('#f7appearance [data-k=fill]').disabled,'scatter style applicable');
 await change('#f7appearance [data-k=marker]','ring');
 await click('#f7appearance [data-tab="2"]');await change('#f7appearance [data-k=position]','left');
 await click('#f7appearance [data-ok]');ok(q('circle[fill=none]',s),'hollow scatter');
 ok(q('[data-fg-legend=left]',Flow7Plots.copyTarget().svg),'left label exported');
 hit([80],'scatter X/Y and points');
 await press('park');Flow7Plots.open('cascade');await pause();const boxes=list('.fp7panel');
 ok(boxes[0].style.left!==boxes[1].style.left,'cascade');hit([91],'rearrange same 2 views');
 await press('tile');ok(boxes[0].style.left!==boxes[1].style.left||boxes[0].style.top!==boxes[1].style.top,'tile');hit([92],'tile same 2 views');
 await press('park');Flow7Plots.open('close');await pause(25);ok(!q('#flow7plots')&&!q('.fp7panel'),'close');
 hit([93],'close parked plots');
 for(let cycle=0;cycle<6;cycle++){
   Flow7Plots.open('cascade');const last=q('#flow7plots[open]');ok(last,'open cascade '+cycle);last.close();
   Flow7Plots.open('tile');const tile=q('#flow7plots[open]');
   ok(tile&&tile!==last&&tile.querySelector('[data-p7="tile"][aria-pressed=true]'),'reopen immediately before queued close '+cycle);
   await pause(26);ok(tile.open&&tile.isConnected,'stale close is harmless '+cycle);tile.close()
 }
 await pause(40);hit([91,92,93],'six same-tick cascade, close and fresh tile cycles');
 Flow7Plots.open('object');await pause();
 const obj=q('article[data-type=object]');
 ok(list('tbody tr',obj).length===47&&list('th',obj).length>2,'table by object');
 await change('[data-key=cat]','sub',obj);await mapPick(obj,'S4');
 ok(q('[data-key=id]',obj).value==='S4','map table by object');
 await click('[data-key=elapsed]',obj);ok(!q('tbody td',obj).textContent.includes('2024'),'table elapsed');
 await press('csv',obj);ok(files.at(-1).text.split('\r\n').length===48,'CSV');
 await click('.fgprint7',obj);await wait(()=>q('#f7paper text'),'table preview');
 await change('[data-r2]',4);await change('[data-c2]',2);await change('[data-dec]',3);
 await wait(()=>q('#f7paper text'),'range preview');await click('#f7preview [data-text]');
 ok(text.at(-1).split('\r\n').length===5&&text.at(-1).split('\r\n')[1].split('\t').length===2,'TSV 4x2');
 await click('#f7preview [data-save]');await wait(()=>q('#f7preview section')?.textContent.includes('.pdf'),'table PDF');
 await click('#f7preview [data-close]');await press('exit');hit([81,82,101],'object + variables + elapsed + 4x2 range + TSV + print7 PDF');
 Flow7Plots.open('variable');await pause();const v=q('article[data-type=variable]');
 ok(list('tbody tr',v).length===47&&list('th',v).length>=2,'variable table');
 await change('[data-key=cat]','sub',v);
 await mapPick(v,'S12');ok(q('[data-col=S12]',v).checked,'map column');
 for(let i=0;i<3;i++)await click('[data-col]:not(:checked)',v);
 ok(list('th',v).length===8,'seven selected zones');
 const oldHeader=q('th:nth-child(2)',v).textContent;
 await click('[data-move="1"]',v);ok(q('th:nth-child(2)',v).textContent!==oldHeader,'reorder columns');
 await press('csv',v);ok(files.at(-1).text.includes('08:05:00'),'by-variable CSV');await press('exit');hit([83,102],'variable + objects + 47 rows + CSV');
 Flow7Plots.open('profileStyle');await wait(()=>q('#f7appearance'),'profile options');
 await change('#f7appearance [data-k=water]','#007891');
 await change('#f7appearance [data-k=pipe]','#c9dedc');
 await click('#f7appearance [data-tab="2"]');await click('#f7appearance [data-k=labelsTop]');await change('#f7appearance [data-k=arrows]',17);
 await click('#f7appearance [data-default]');await click('#f7appearance [data-ok]');
 ok(q('[fill="#007891"]',chart()),'water');await click('#flow7plots .rs-refresh7');
 const chooseNode=async id=>{
   const a=q('#f7selectRoute [data-node="'+id+'"] circle');
   ok(a,'map node '+id);for(const type of ['pointerdown','pointerup'])a.dispatchEvent(new PointerEvent(type,{bubbles:true,button:0,clientX:10,clientY:15}));
   await pause();
 };
 const route=q('#flow7plots .rs-start').value;
 await click('#flow7plots .rs-pick-map7');
 await chooseNode('J8');await chooseNode('J1');
 ok(q('#f7selectRoute [data-accept]').disabled,'disconnected start end');
 await chooseNode('Out1');
 ok(q('#f7selectRoute .fg-route-list').textContent==='P8 → P4 → P5 → P7 → P11','path to Out1');
 await click('#f7selectRoute [data-zoom="2"]');await click('#f7selectRoute [data-zoom="0"]');
 ok(q('#f7selectRoute [data-route7="5"] path'),'zoom route');
 await capture('route');await click('#f7selectRoute [data-cancel]');
 ok(q('#flow7plots .rs-start').value===route,'cancel route');
 await click('#flow7plots .rs-pick-map7');await chooseNode('J8');await chooseNode('Out1');await click('#f7selectRoute [data-accept]');
 ok(q('#flow7plots .rs-start').value==='J8'&&q('#flow7plots .rs-end').value==='Out1','commit map');
 hit([186],'map J8 to J1 rejected, J8 to Out1 P8 P4 P5 P7 P11, fit, cancel and accept');
 await change('#flow7plots .rs-start',route);
 await click('#flow7plots .rs-manual7');await click('#flow7plots .rs-append7');
 const draft=q('.rs-draft7'),firstConduit=draft.value;
 draft.setSelectionRange(draft.value.length,draft.value.length);
 await click('[data-shift7=add]');ok(draft.value.split('\n').length===2,'insert draft');
 await click('[data-shift7=up]');ok(!draft.value.startsWith(firstConduit),'shift up');
 await click('[data-shift7=down]');ok(draft.value.startsWith(firstConduit),'shift down');
 await click('[data-shift7=remove]');ok(draft.value===firstConduit,'remove one '+JSON.stringify({dialog:q('#f7profileFile section')?.textContent,original:q('#f7profileFile [data-original]')?.value,reason:q('#f7profileFile [data-preview]')?.textContent,open:q('#f7profileFile')?.open,body:source.slice(-245)}));
 await click('[data-shift7=clear]');ok(!draft.value,'clear all');
 draft.value='NO_SUCH_CONDUIT';await click('.rs-commit7');ok(q('.rs-custom7 [role=status]').textContent.length>0,'bad draft');
 draft.value=firstConduit;await click('.rs-commit7');ok(q('.rs-draft7').value===firstConduit,'commit');
 await change('.fp7profiles input','P1');await press('store');
 await change('.fp7profiles input','Route 2');await press('store');ok(q('.fp7routes').options.length===2,'rename');
 await capture('profile');
 await press('exit');hit([78,184,185,186],'profile heads + styling + refresh + connected route + reject bad link');
 await Flow7Analytics.open('events');await pause();
 await change('#fa7kind','sub');await mapPick(q('#flow7analytics'),'S7','#fa7mapID');
 ok(q('#fa7id').value==='S7','statistics map');
 hit([79,80,82,83,186,194,199,204],'in-window map line S8, scatter J4 P6, S4 table, S12 added column, S7 events');
 await change('#fa7kind','sys');await change('#fa7var',4);
 await change('#fa7period','year');await change('#fa7metric','total');
 ok(q('#fa7table').textContent.includes('10091.989'),'annual volume');
 await click('#flow7analytics [data-view=hist]');await change('#fa7bins',8);await click('#fa7csv');
 ok(files.at(-1).text.includes('10091.989'),'histogram + event export');
 await click('#flow7analytics [data-view=freq]');await click('#fa7svg');ok(files.at(-1).text.includes('fa7clip'),'frequency SVG');
 await change('#fa7period','event');await change('#fa7threshold',4000);await click('#fa7apply');ok(!q('#fa7plot'),'empty');
 await change('#fa7threshold',0);await click('#fa7apply');await pause();
 hit([84,198,199],'annual 10091.989 m3 + empty + histogram 8 bins + exceedance');
 await click('#fa7calibration');await click('#fa7lesson');await click('#fa7agree');await click('#fa7confirm');
 ok(q('#fa7content').textContent.includes('43 / 47'),'43 paired');
 await click('#fa7edit');const read=q('#fa7stationEdit textarea'),old=read.value;
 read.value+=' \n'+old.split('\n')[0];await click('#fa7stationEdit [data-save]');
 ok(q('#fa7stationEdit [role=alert]').textContent.length>0,'duplicate rejected');
 read.value=old;await click('#fa7stationEdit [data-save]');await click('#fa7txt');
 ok(files.at(-1).text.includes('Synthetic'),'teaching preserved');
 await click('#flow7analytics [data-view=pairs]');await click('#fa7csv');
 ok(files.at(-1).text.includes('2024-07-16'),'CSV');
 await click('#fa7close');
 const doc=Flow7Plots.archive();
 ok(doc.routes.length===1&&doc.styles.length===2&&doc.fields[0].values.length===43&&doc.fields[0].synthetic,'archive');
 const copy=await bridge({op:'workspace',doc});
 meta=structuredClone(real.meta);ok(Flow7Plots.archive()===null,'isolation');
 ok(Flow7Plots.restore(copy),'restore');
 const bad=structuredClone(copy);bad.styles[0][1].panel='url(x)';ok(!Flow7Plots.restore(bad),'block invalid styles');
 const bad2=structuredClone(copy);bad2.routes[0].pipes=['not-found'];ok(!Flow7Plots.restore(bad2),'block invalid routes');
 const bad3=structuredClone(copy);bad3.fields[0].values[0][0]=999;ok(!Flow7Plots.restore(bad3),'block index');
 Flow7Plots.open('routes');await pause();
 await change('.fp7routes','Route 2');ok(q('.rs-draft7').value===firstConduit,'use restored route');await press('forget');
 ok(q('.fp7routes').options.length===1,'remove route');await press('exit');hit([187],'workspace profile round trip + rename + restore + remove');
 await Flow7Analytics.open('calibration');await pause();
 ok(q('#fa7content').textContent.includes('43 / 47'),'station archive');
 await capture('station');
 await click('#fa7close');navigate('results',{kind:'sub',id:'S1',var:4});await pause();
 ok(q('.rs-match')?.textContent.includes('43 / 47'),'automatic');await click('.rs-observe');await click('.rs-recall7');ok(q('.rs-match').textContent.includes('43 / 47'),'use registered');
 hit([71,145],'43/47 synthetic + editor + duplicate rejection + TXT/CSV + workspace round trip');
 Flow7Plots.open('line');await pause(45);await press('hold');
 ok(q('.fp7held svg')&&Flow7Plots.copyTarget().text.includes('2024-07-16'),'lock graph');
 await press('park');meta=structuredClone(real.meta);Flow7Plots.open('line');await pause(65);
 const held=q('.fp7haslock');ok(held&&q('.fp7held strong',held).textContent.includes(t('锁','Locked')),'rerun lock');
 await capture('locked');
 await press('hold',held);ok(!q('.fp7held')&&q('.rs-chart',held),'unlock graph');
 await press('exit');
 ok(Flow7Plots.archive()===null,'rewritten run clean');
 await commands();
 values.push([lang,doc.styles.length,doc.fields.length,doc.routes.length]);
}
window.execute=run=>{
 window.wantPreview=run;
 (async()=>{init();await profiles('zh');await profiles('en');await cycle('zh');await cycle('en');ok(!issues.length,'runtime');return {count,values,routes,rpc,files:files.map(f=>[f.name,f.text.length]),checkpoints,stages}})()
  .then(out=>window.finished=out).catch(e=>window.finished={error:e.message,stack:e.stack,issues,count,notes,stages,lastRoute:routes.at(-1)});
};
})();
