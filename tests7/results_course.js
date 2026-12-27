/* Exercise each actual tutorial action in an isolated, non-visible WebView2.
   No browser automation, clipboard, external file dialogs or published output. */
(()=>{
const q=s=>document.querySelector(s),pause=(n=30)=>new Promise(r=>setTimeout(r,n));
let count=0,seen=[],notes=[],caseID='kin',step=0,dataEpoch=0;
const ok=(x,msg)=>{if(!x||issues.length)throw Error([lang,step,msg,...issues,notes.at(-1),q('.f7msg')?.textContent].join(' '));count++};
const tap=async s=>{const x=q(s);ok(x&&!x.disabled,s);x.click();await pause()};
const change=async (s,v)=>{const x=q(s);ok(x,s);x.value=String(v);x.dispatchEvent(new Event('change',{bubbles:true}));await pause()};
async function wait(f,msg){for(let i=0;i<55;i++){if(f())return;await pause()}ok(false,msg)}
let serial=Promise.resolve();
function query(msg){
 const job=()=>new Promise((done,reject)=>{
   const receive=e=>{chrome.webview.removeEventListener('message',receive);if(e.data?.error)reject(Error(e.data.error));else done(e.data)};
   chrome.webview.addEventListener('message',receive);
   chrome.webview.postMessage(JSON.stringify(msg));
 });
 return serial=serial.then(job,job);
}
async function capture(tag){
 if(!window.preview)return;
 await new Promise(r=>{window.pending=lang+'-'+tag;window.advance=()=>{window.pending=null;r()}});
}
function init(){
 window.FlowLearn={open(){},openBook:''};window.Workbench={open(){},busy(){return false}};
 window.ProjectBook={busy(){return false}};window.Outside={busy(){return false}};
 window.confirm=()=>false;window.toast=message=>notes.push(String(message));
 window.api=async (method,a)=>{
   if(method==='example')return structuredClone(samples[a.index]);
   if(method==='dirty'||method==='language')return true;
   if(method==='run'){const result=await query({op:'check',case:caseID,body:a.text});dataEpoch++;return result}
   if(method==='series'||method==='slice')return query({op:method,case:caseID,args:a});
   if(method==='save')return {name:'Lesson.inp',path:''};
   if(method==='pro7'&&a.op==='progress')return {seconds:0,total:1};
   throw Error(method);
 };
}
async function closeDialogs(){
 const dialog=q('dialog[open]');
 if(!dialog)return;
 if(dialog.id==='f7')Flow7.close();
 else if(dialog.id==='flow7plots')await tap('#flow7plots [data-p7=exit]');
 else if(dialog.id==='flow7analytics')await tap('#fa7close');
 else if(dialog.id==='dialog'&&q('#m7cancel'))await tap('#m7cancel');
 else if(dialog.oncancel)dialog.oncancel({target:dialog,preventDefault(){}});
 else dialog.close();
 await pause();ok(!q('dialog[open]'),'dialog close '+dialog.id);
}
// Invoke the map's own pointer handlers in the hidden WebView. Only pointer
// capture is stubbed, as synthetic events cannot acquire native capture.
function mark(x,y,id='',delta=0){
 const svg=q('#network'),t=cart.access7(),node=id&&t.base.nodes.get(id.toUpperCase());
 const target=node?svg.querySelector('[data-i="'+node.i+'"]'):svg;
 const {left,top}=svg.getBoundingClientRect(),[px,py]=t.transform().to(node?.center||[x,y]);
 const point={target,pointerId:1,button:0,clientX:left+px,clientY:top+py};
 const old=svg.setPointerCapture;
 try{
   svg.setPointerCapture=()=>{};svg.onpointerdown(point);
   if(delta){point.clientX+=delta;svg.onpointermove(point)}
   svg.onpointerup(point)
 }finally{svg.setPointerCapture=old}
}
async function undoPractice(n=1){
 for(let j=0;j<n;j++)await historyStep(true);
 ok(source===samples[1].text&&!dirty,'practice restored');
}
async function sketch(k){
 if(k===5){
    mark(55,235);mark(120,250);mark(55,175);await tap('#closePoly');
    ok(model.rows('SUBCATCHMENTS').length===13&&model.rows('SUBCATCHMENTS').at(-1)[1]==='RG1','polygon rain gage');
    await undoPractice();
 }else if(k===6){
    mark(59,224);cart.tool('select');await tap('#tool-JUNCTIONS');mark(103,195);
    ok(model.rows('JUNCTIONS').length===13,'two junctions');
 }else if(k===7){
    const [[a],[b]]=model.rows('JUNCTIONS').slice(-2);
    mark(0,0,a);mark(90,218);mark(0,0,b);
    const last=model.rows('CONDUITS').at(-1);
    ok(last[1]===a&&last[2]===b&&model.rows('VERTICES').at(-1)[0]===last[0],'link with bend');
    await undoPractice(3);
 }else if(k===8){
    mark(95,114);cart.tool('select');
    ok(model.rows('RAINGAGES').length===2&&model.rows('SUBCATCHMENTS')[0][1]==='RG1','extra gage');
    await undoPractice();
 }else if(k===9){
    mark(0,0,'J3',9);
    ok(+model.rows('COORDINATES').find(r=>r[0]==='J3')[1]>252,'move J3');
    await undoPractice();
    mark(0,0,'J3');const depth=q('[data-edit=JUNCTIONS][data-idx="2"]');
    ok(depth&&+depth.value===3,'J3 depth');depth.value='3.1';depth.dispatchEvent(new Event('input',{bubbles:true}));await tap('#applyProps');
    ok(+model.rows('JUNCTIONS').find(r=>r[0]==='J3')[2]===3.1,'change J3 depth');await undoPractice();
 }
}
async function cycle(l){
 lang=l;document.documentElement.lang=l;
 applyData(samples[1]);
 for(step=1;step<=30;step++){
   Flow7.open('tutorial7');await pause();
   await tap('.f7view [data-act=lesson71]');
   await change('#l71step',step-1);
   const v=q('#lesson71'),title=q('#lesson71 h3').textContent;
   ok(q('#l71step').options.length===30,'30 headings');
   ok(!v.textContent.match(/undefined|NaN|\uFFFD/),'encoding');
   ok(l==='zh'?/[一-鿿]/.test(title):!/[一-鿿]/.test(title),'language');
   ok(v.scrollWidth<=v.clientWidth+3,'overflow');
   if([15,21,28].includes(step))ok(!q('#lesson71 [data-act=simulate]'),'hide wrong-model shortcut');
   if(step===1){
     await change('#l71step',15);
     ok(!q('#lesson71 [data-act=simulate]')&&q('#lesson71 small').textContent.includes(l==='zh'?'名称':'name'),'another project warning');
     await tap('#lesson71 [data-l71=sample]');ok(q('#l71step').value==='14','kinematic setup');
     await change('#l71step',0);
     await tap('#l71done');await tap('[data-l71=next]');ok(q('#l71step').value==='1','next');
     await tap('[data-l71=prev]');ok(q('#l71step').value==='0'&&q('#l71done').checked===(l==='zh'),'progress');
   }
   if([1,15,21,29].includes(step))await capture('lesson'+step);
   seen.push([l,step,title,q('#lesson71 .go')?.dataset.act||q('#lesson71 .go')?.dataset.l71]);
   const previous=dataEpoch;
   if(step===22)caseID='quality';
   await tap('#lesson71 .go');
   if([1,15,21,22,28].includes(step)){
     await wait(()=>!switchingModel,'example load');
     caseID=({1:'kin',15:'kin',21:'dyn',22:'quality',28:'twice'})[step];
     ok(name===({1:'Brookside.inp',15:'Brookside-KINWAVE.inp',21:'Brookside-DYNWAVE.inp',22:'WaterQuality.inp',28:'Brookside-TwoStorms.inp'})[step],'project '+name);
     if([15,21,28].includes(step)){
        await simulate();ok(dataEpoch>previous&&meta?.n===(step===28?288:47),'actual engine variants');
     }
   }
   if(step===2)ok(q('.f7view').textContent.includes('29.0428'),'area');
   if(step===3)ok(q('#opt7'),'options');
   if(step===4)ok(q('#dialog.m7[open]'),'map style');
   if(step>=5&&step<=9)ok(q('#tool-'+['SUBCATCHMENTS','JUNCTIONS','CONDUITS','RAINGAGES','select'][step-5]).classList.contains('active'),'drawing tool');
   if(step>=5&&step<=9)await sketch(step);
   if(step===10)ok(page==='audit','audit');
   if(step===11)ok(page==='model'&&activeView.section==='SUBCATCHMENTS','subcatchments');
   if([12,20].includes(step))ok(q('#flow7plots .rs-start'),'profile');
   if(step===13)ok(q('#fe7'),'series editor');
   if(step===14)ok(name==='Lesson.inp','isolated save');
   if(step===16)await wait(()=>q('.rs-content tbody tr'),'saved data');
   if(step===17)ok(q('.rs-content pre').textContent.includes('3170.17'),'RPT peak');
   if(step===18)ok(q('#timeSlider'),'map time');
   if(step===19||step===30)await wait(()=>q('#flow7plots .rs-chart svg'),'line');
   if(step>=23&&step<=26)ok(q('#advanced7'),'water quality '+step);
   if(step===27){await wait(()=>!running,'quality run');ok(dataEpoch>previous&&runData.report.includes('752.111'),'quality report')}
   if(step===29){
     await change('#fa7kind','sys');await change('#fa7var',4);await change('#fa7period','event');await change('#fa7metric','peak');
     await change('#fa7gap',1);await change('#fa7threshold',1000);
     await tap('#fa7apply');await tap('#flow7analytics [data-view=table]');
     await wait(()=>q('#fa7table tbody'),'events');ok(document.querySelectorAll('#fa7table tbody tr').length===2,'two storms');
     const first=q('#fa7table tbody tr').textContent;
     ok(first.includes('17:00:00')&&first.includes('4047.7249')&&q('#fa7table tbody tr').cells[2].textContent.trim()==='50','event peak + frequency');
     await capture('events');await tap('#flow7analytics [data-view=freq]');ok(q('#fa7plot svg'),'exceedance');
   }
   await closeDialogs();
 }
 // A dirty project must still get the original unsaved-work prompt.
 const original=source;
 edit(source+'\n;unsaved draft\n');
 const copy=source;
 Flow7.open('lesson71');await change('#l71step',14);await tap('#lesson71 .go');
 await wait(()=>q('#guard74'),'unsaved guard');
 await tap('#abort');await wait(()=>!switchingModel,'kept current project');
 ok(source===copy&&dirty,'cancel keeps original draft');
 await historyStep(true);ok(source===original&&!dirty,'revert draft');
}
window.execute=preview=>{
 window.preview=preview;
 (async()=>{init();await cycle('zh');await cycle('en');return {count,seen,dataEpoch}})()
 .then(output=>window.finished=output).catch(e=>window.finished={count,error:e.message,stack:e.stack,step,notes,issues,seen:seen.at(-1)});
};
})();
