"""Offline WebView2 self-check. The real INP editor receives isolated file-dialog and edit callbacks."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='curves71-',suffix='.local',dir=HERE))
example=(APP/'examples/Brookside.inp').read_text('utf8')
lib = Path(webview.__file__).parent / 'lib'
for dll in ('System.Windows.Forms', 'System.Drawing', *[str(lib / ('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms')]):
    clr.AddReference(dll)
from System.Drawing import Size
from System.Threading import Thread, ThreadStart, ApartmentState
from System.Windows.Forms import Form, DockStyle, Application, Timer
from Microsoft.Web.WebView2.WinForms import WebView2, CoreWebView2CreationProperties

def ui(name):
    return (APP/'ui'/name).read_text('utf8')

html = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'"><style>"""
html += ui('main.css') + ui('inp.css') + ui('editor7.css')+ui('arch7.css')+ui('channel7.css')+ui('advanced7.css')+ui('figures7.css') + '</style></head><body><dialog id="dialog"></dialog><script>'
html += 'const original=' + json.dumps(example).replace('<',r'\u003c') + ';'
for name in ['inp.js','arch7.js','channel7.js','opt7.js','editor7.js','advanced7.js','figures7.js']:
    html+='\n;'+ui(name)+'\n;'
html += r"""
// Reproduces the plotting cases in the controlled 5.1.010 GUI study.
const curves=[
 ['PumpA','PUMP1',[[0,0],[1,1],[2,2]]],
 ['PumpC','PUMP2',[[0,0],[1,1],[2,2]]],
 ['PumpD','PUMP4',[[0,1],[1,2],[2,3]]],
 ['PumpB','PUMP3',[[0,5],[1,3],[2,1]]],
 ['RatingA','RATING',[[0,0],[1,0.1],[2,0.3]]],
 ['StoreA','STORAGE',[[0,0],[1,10],[2,40]]],
 ['ShapeA','SHAPE',[[0,0.5],[1,1]]],
 ['GateA','CONTROL',[[0,0.2],[1,0.6]]],
 ['TD','DIVERSION',[[0,0],[1,0.5],[2,1]]],
 ['TideA','TIDAL',[[0,0],[12,1],[24,0]]]
]
const fixture='\n[CURVES]\n'+curves.map(([id,k,pts])=>pts.map(([a,b],i)=>[id,i?'':k,a,b].join(' ')).join('\n')).join('\n')+'\n'
const images={},proof={}
let lang='zh',source,model,page='model',running=false,n=0,calls=[],clip=''
Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async v=>{clip=v}}})
const ok=(x,hint='')=>{if(!x)throw Error(n+' '+hint+' '+q('#f7preview section')?.textContent);n++},q=s=>document.querySelector(s)
async function api(m,a){
 ok(m==='print7'&&a.op==='preview','safe preview only')
 calls.push({...a})
 return {page:1,total:1,width:842,height:594,image:[8,8,800,362],lines:[],dpi:300,size:8}
}
const wait=async fn=>{for(let i=0;i<200;i++){if(fn())return;await new Promise(r=>setTimeout(r,10))}ok(false,'wait timeout')}
const click=s=>{ok(q(s),s);q(s).click()}
async function run(){
 for(lang of ['zh','en'])for(const [id,k,all] of curves){
  source=(lang==='en'?original.replace('FLOW_UNITS           LPS','FLOW_UNITS           CFS'):original)+fixture
  const before=source
  model=Inp.parse(source);ok(Flow7Editor.open('CURVES',id),id)
  const svg=q('#fe7 .fe-art svg')
  ok(svg?.querySelector('[data-curve='+k+']')&&!/Infinity|NaN/.test(svg.innerHTML),id+' plot')
  const pts=[...svg.querySelectorAll('circle')].map(c=>[+c.getAttribute('cx'),+c.getAttribute('cy')])
  const [xl,yl]=[...svg.querySelectorAll('text')].slice(-2).map(e=>e.textContent)
  const script=lang==='zh',flow=script?'LPS':'CFS',L=script?'m':'ft'
  if(k==='PUMP1'||k==='PUMP2'){
    ok(xl.includes(L+(k==='PUMP1'?'³':''))&&yl.includes(flow),id+' units')
    ok(pts.length===5&&pts[0][0]===pts[1][0]&&pts[1][1]===pts[2][1]&&pts[2][0]===pts[3][0]&&pts[3][1]===pts[4][1],'steps')
    ok(pts[0][1]>pts[1][1]&&pts[1][1]>pts[3][1],id+' direction')
  }else if(k==='PUMP3'){
    ok(xl.includes(flow)&&yl.includes(L)&&yl.includes(script?'水头差':'Head'),id+' units')
    ok(pts[0][0]>pts[1][0]&&pts[1][0]>pts[2][0]&&pts[0][1]>pts[1][1]&&pts[1][1]>pts[2][1],'Q decreases head rises')
  }else if(k==='SHAPE'){
    const [a,b,c,d]=pts
    ok(pts.length===4&&a[1]===d[1]&&b[1]===c[1]&&d[0]-a[0]===2*(c[0]-b[0])&&d[0]-a[0]===c[1]-d[1],'symmetric trapezoid')
    ok(svg.querySelector('[data-curve]').getAttribute('d').endsWith('Z')&&xl.includes(script?'横距':'Offset'),'closed')
  }else if(k==='STORAGE'){
    const [a,b,c,d,e]=pts
    ok(pts.length===5&&a[1]===e[1]&&b[1]===d[1]&&e[0]-a[0]===2*(d[0]-b[0])&&c[0]===(a[0]+e[0])/2,'storage sqrt')
    ok(xl.includes('√')&&yl.includes(L)&&!svg.querySelector('[data-curve]').getAttribute('d').endsWith('Z'),'open top')
  }else{
    ok(pts.length===all.length&&pts.slice(1).every((p,i)=>p[0]>pts[i][0]),id+' point order')
    if(k==='PUMP4')ok(xl.includes(L)&&yl.includes(flow),id+' units')
  }
  click('#fe7 [data-act=zoom]')
  ok(q('.fe-zoom svg').innerHTML===svg.innerHTML,'zoom identical')
  click('.fe-zoom [data-act=return]');await wait(()=>!q('.fe-zoom'))
  click('#fe7 [data-act=figure]');await wait(()=>q('#f7paper svg image'))
  const info=calls.at(-1)
  ok(info.kind==='chart'&&info.width>3000&&Math.abs(info.width/info.height-420/238)<0.01,'print aspect')
  ok(q('#f7preview header').textContent.includes(xl+' → '+yl),'axes in title')
  const img=q('#f7paper svg image').getAttribute('href')
  ok(img?.startsWith('data:image/png;base64,'),'png')
  const snap=new Image();snap.src=img;await snap.decode()
  const canvas=document.createElement('canvas');canvas.width=630;canvas.height=357
  canvas.getContext('2d').drawImage(snap,0,0,630,357)
  images[lang+'-'+k]=canvas.toDataURL().split(',')[1]
  const mode=q('#f7preview [data-mode]');mode.value='rpt';mode.dispatchEvent(new Event('change',{bubbles:true}))
  await wait(()=>calls.at(-1)?.kind==='rpt')
  const raw=calls.at(-1).text.split(/\r?\n/)
  ok(raw.length===all.length+1&&all.every((p,i)=>raw[i+1].trim().split(/\s+/).map(Number).join()===p.join()),id+' raw report order')
  if(k==='PUMP3')ok(raw[0].indexOf(L)<raw[0].indexOf(flow)&&raw[0].includes(script?'水头差':'Head'),'raw header')
  clip='';click('#f7preview [data-text]');await wait(()=>clip)
  ok(clip.split(/\r?\n/).slice(1).join('\n')===all.map(p=>p.join('\t')).join('\n'),id+' copied TSV')
  proof[lang+'-'+k]={id,xl,yl,pts,raw,clip,width:info.width,height:info.height}
  click('#f7preview [data-close]');await wait(()=>!q('#f7preview'))
  ok(q('#fe7[open]')&&source===before)
  click('#fe7 [data-act=close]');await wait(()=>!q('#fe7'))
 }
 return {n,images,proof,width:innerWidth}
}
run().then(x=>window.out=x).catch(e=>window.out={error:e.message,trace:e.stack})
</script></body></html>"""
results = []
def run():
    try:
        os.environ['WEBVIEW2_USER_DATA_FOLDER'] = str(wd)
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = '--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"'
        os.environ['PATH'] = str(lib/'runtimes/win-x64/native')+os.pathsep+os.environ['PATH']
        form = Form()
        form.ShowInTaskbar=False
        form.Opacity=0.0
        form.ClientSize=Size(840,617) if '--small' in sys.argv else Size(1280,785)
        view=WebView2()
        view.Dock=DockStyle.Fill
        conf=CoreWebView2CreationProperties()
        conf.UserDataFolder=str(wd)
        view.CreationProperties=conf
        form.Controls.Add(view)
        state=[None,0]
        timer=Timer()
        timer.Interval=120
        def start(sender,args):
            state[0]=view.EnsureCoreWebView2Async(None)
        def done(obj):
            results.append(obj)
            timer.Stop()
            form.Close()
        def tick(sender,event):
            try:
                job,n=state
                if not job or not job.IsCompleted:return
                if job.IsFaulted:raise Exception(str(job.Exception))
                if n==0:
                    view.NavigateToString(html)
                elif n>200:
                    return done({'error':'timeout'})
                else:
                    result=json.loads(job.Result)
                    if result:return done(result)
                state[:]=[view.ExecuteScriptAsync('window.out || null'),n+1]
            except Exception:return done({'error':traceback.format_exc()})
        form.Shown+=start
        timer.Tick+=tick
        timer.Start()
        Application.Run(form)
        view.Dispose()
        form.Dispose()
    except Exception:results.append({'error':traceback.format_exc()})
thread=Thread(ThreadStart(run))
thread.SetApartmentState(ApartmentState.STA)
thread.Start()
thread.Join(30000)
if results and 'proof' in results[0]:
    import base64
    data=results[0]
    for k,v in data.pop('images').items():(wd/(k+'.png')).write_bytes(base64.b64decode(v))
    (wd/'proof.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(wd.name,data['n'],data['width'],len(data['proof']))
else:print(json.dumps(results))
if not results or results[0].get('error'):sys.exit(1)
