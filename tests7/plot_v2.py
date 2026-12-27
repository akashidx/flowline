"""Offline hidden WebView2 test of the multi-view module.
python -B -X utf8 tests7/plot_view.py <flowline-check-xx> --preview
Uses only the Brookside OUT verified by source_check.py.
"""
import argparse,hashlib,json,os,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app'
sys.path.insert(0,str(APP))
from results import Out
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('checks',type=Path)
parser.add_argument('--width',type=int,default=1300)
parser.add_argument('--preview',action='store_true')
args=parser.parse_args()
folder=Path(tempfile.mkdtemp(dir=ROOT,prefix='plot-run-',suffix='.local'))
print('Evidence:',folder,flush=True)
os.environ.update(TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder),WEBVIEW2_USER_DATA_FOLDER=str(folder/'wv'),
 WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"')
from results_webview import execute
expected=json.loads((APP.parent/'reference/comparisons.json').read_bytes())['Brookside.inp']
path=args.checks/'Brookside'
inp=(APP/'examples/Brookside.inp').read_bytes()
assert hashlib.sha256(inp).hexdigest()==expected['input_sha256']
assert hashlib.sha256((path/'model.out').read_bytes()).hexdigest()==expected['sha256']
m=Out(path/'model.out')
data={k:{id:[m.series(k,id,i) for i in range(len(m.meta['vars'][k]))] for id in m.meta['ids'][k]} for k in m.meta['ids']}
def u(file):return (APP/'ui'/file).read_text('utf8')
sample=dict(source=inp.decode('utf-8-sig'),meta=m.meta,data=data,runData={'report':(path/'model.rpt').read_text('cp1252')})
script='''<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'; img-src data:"><style>'''
script+=u('main.css')+u('results.css')+u('plots7.css')+u('figures7.css')+'</style></head><body><div id="workspace"></div><script>\n'
script+='let {source,meta,data,runData}='+json.dumps(sample,ensure_ascii=False).replace('<','\\u003c')+';\n'
script+=("addEventListener('error',e=>{window.finished={error:e.message,line:e.lineno,col:e.colno};window.execute??=()=>{};});</script><script>")+'\n'
script+=u('observations.js')+'\n;'+u('results.js')+'\n;'+u('figures7.js')+';'+u('plots7.js')+'\n'
script+=r"""
let lang='zh',running=false,progress=0,problem='',stage=[],sent=[],calls=0,sign='start';
function toast(text){throw Error(text)}
async function api(method,a){
 if(++calls>700)throw Error('request loop');
 if(method==='series')return data[a.kind][a.id][a.var];
 if(method==='slice')return Object.fromEntries(Object.entries(data[a.kind]).map(([id,d])=>[id,d[a.var][a.index]]));
 if(method==='saveText'){sent.push(a);return true}
 throw Error('unexpected '+method);
}
addEventListener('error',e=>problem=e.message+' @ '+e.lineno);
addEventListener('unhandledrejection',e=>problem=e.reason.message);
const get=(k,root=document)=>root.querySelector(k),panels=()=>[...document.querySelectorAll('.fp7panel')];
function ok(v,label){
 if(!v||problem)throw Error(sign+' #'+progress+' '+label+' '+problem+' '+(get('#fp7hint')?.textContent||''));
 progress++;
}
const tick=()=>new Promise(r=>setTimeout(r,55));
async function click(k,root=document){
 const b=get(k,root);ok(b&&!b.disabled,k+' missing');b.click();await tick();
}
async function press(k,root=document){await click('[data-p7="'+k+'"]',root)}
async function change(k,v,root=document){
 const o=get(k,root);ok(o,k+' missing');o.value=String(v);ok(o.value===String(v),'invalid value '+v);
 o.dispatchEvent(new Event('change',{bubbles:true}));await tick();
}
const capture=async k=>{
 for(const s of ['#flow7plots','.fp7head','.fp7time']){
  const d=get(s);ok(d.scrollWidth<=d.clientWidth+4,s+' overflow');
 }
 for(const svg of document.querySelectorAll('.rs-chart svg'))ok(!/NaN|[Ii]nfinity/.test(svg.innerHTML),'bad SVG');
 stage.push([k,progress,innerWidth,innerHeight]);
 if(!window.wantPreview)return;
 await new Promise(r=>{window.pending=k;window.advance=()=>{window.pending=null;r()}});
};
const add=async k=>{
 await change('#fp7type',k);await press('add');const p=panels().at(-1);
 ok(p.dataset.type===k,'expected '+k);await press('edit',p);return p;
};
async function start(){
 ok(Flow7Plots.open(),'opened');await tick();Flow7Plots.open();
 ok(panels().length===2,'initial');
 const [line,variable]=panels();ok(get('.rs-chart svg',line),'line');
 ok(get('tbody',variable).rows.length===47,'variable table');
 await capture('zh-pair');
 await click('tr[data-at="13"] td button',variable);
 ok(get('#fp7index').value==='14','select time');
 ok(get('.fp7read',line).textContent.includes('09:10:00'),'selected time');
 await press('edit',variable);await click('[data-move="1"]',variable);await click('[data-key=elapsed]',variable);
 ok(get('th:nth-child(2)',variable).textContent.includes('S2'),'column order');
 await press('csv',variable);
 ok(sent.at(-1).text.includes('0.08333333333333333'),'elapsed starts at saved period');
 await change('.fp7choose','object',variable);
 ok(get('tbody',variable).rows.length===47,'object table');
 await press('edit',variable);
 sign='profile';
 const profile=await add('profile');
 ok(get('.rs-chart svg',profile),'profile');
 ok(get('.rs-clock',profile).value==='13','profile clock');
 await press('pin',profile);await press('next');
 ok(get('.rs-clock',profile).value==='13','pinned profile');
 await press('pin',profile);ok(get('.rs-clock',profile).value==='14','relink profile');
 await press('edit',profile);await click('.rs-before',profile);
 ok(get('#fp7index').value==='14'&&get('.rs-clock',profile).value==='13','shared back');
 await change('.rs-clock',8,profile);
 ok(get('#fp7index').value==='9'&&get('tr.fp7picked',variable).dataset.at==='8','clock changes');
 await press('edit',profile);
 sign='scatter';
 const scatter=await add('scatter');
 const dot=get('.rs-chart circle',scatter);
 ok(dot,'scatter');
 const r=dot.getBoundingClientRect();
 dot.dispatchEvent(new MouseEvent('click',{clientX:r.left+r.width/2,clientY:r.top+r.height/2,bubbles:true}));
 await tick();ok(get('#fp7index').value==='1','scatter click '+JSON.stringify([get('#fp7index').value,r,get('.rs-chart',scatter).getBoundingClientRect(),dot.outerHTML,get('.rs-pop',scatter)?.innerText]));
 await change('#fp7index',14);ok(get('.rs-cross',scatter).getAttribute('d')?.includes('a6'),'highlight');
 await capture('zh-four');
 await press('sheet');
 ok(sent.at(-1).text.includes('09:10:00')&&!sent.at(-1).text.includes('<script')&&sent.at(-1).text.includes('187.4303'),'print snapshot');
 await press('cascade');await press('max',profile);
 ok(line.hidden&&get('.fp7panel:not([hidden])')===profile,'max');
 await press('max',profile);ok(!line.hidden,'restore');
 await press('tile');await press('rows');await press('columns');
 await press('close',scatter);ok(panels().length===3,'single close');
 await press('all');ok(!panels().length,'close all');
 sign='report';
 const report=await add('report');
 ok(get('.rs-content pre',report).textContent.includes('STORM WATER MANAGEMENT MODEL'),'report text');
 await click('.rs-report-tables',report);ok(get('.rs-scr table',report),'summary table');
 await press('exit');ok(!get('#flow7plots'),'cleanup');
 lang='en';Flow7Plots.open({focus:{kind:'node',id:'J1',var:0}});await tick();
 const first=panels()[0],second=panels()[1];
 await press('edit',first);await change('.fp7choose','profile',first);await press('edit',first);
 await change('#fp7index',13);
 ok(get('.rs-clock',first).value==='12','profile cursor');
 await press('edit',second);await change('.fp7choose','snapshot',second);await press('edit',second);
 ok(get('.rs-scr tr',second),'snapshot');
 await capture('en-profile');
 await press('exit');
 Flow7Plots.open('object');await tick();ok(panels().length===1&&panels()[0].dataset.type==='object','direct by object');await press('exit');
 Flow7Plots.open('customize');await tick();ok(panels()[0].classList.contains('fp7setup'),'customize');
 await change('.fp7color','#1e42ab',panels()[0]);ok(get('path[stroke="#1e42ab"]',panels()[0]),'series colour');
 await click('.fp7elap',panels()[0]);ok(get('.rs-chart svg',panels()[0]).textContent.includes('Elapsed'),'graph elapsed');
 await press('exit');
 Flow7Plots.open('profile');await tick();
 const single=panels()[0];
 await change('.fp7profiles input','Path 1',single);await press('store',single);
 ok(get('.fp7routes',single).options.length===2,'saved profile');
 await change('.fp7profiles input','Path 2',single);await press('store',single);
 ok(get('.fp7routes',single).value==='Path 2'&&get('.fp7routes',single).options.length===2,'rename');
 await press('exit');
 Flow7Plots.open('profile');await tick();
 const repeat=panels()[0];
 await change('.fp7routes','Path 2',repeat);
 ok(get('.rs-start',repeat).value==='J1','profile reload');
 await capture('en-routes');
 await press('forget',repeat);ok(get('.fp7routes',repeat).options.length===1,'detach');
 await change('.fp7profiles input','Only this run',repeat);await press('store',repeat);
 await press('exit');
 meta={...meta};Flow7Plots.open('profile');await tick();
 ok(get('.fp7routes',panels()[0]).options.length===1,'new job excludes old names');
 await press('exit');
 return {progress,stage,calls,outputs:sent.map(s=>[s.name,s.text.length])};
}
window.execute=run=>{
 window.wantPreview=run;
 start().then(data=>window.finished=data).catch(e=>window.finished={error:e.message,stack:e.stack,stage,progress,problem});
}
</script></body></html>
"""
(folder/'fixture.html').write_text(script,'utf8')
execute(script,args,folder)
