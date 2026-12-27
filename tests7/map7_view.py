"""Local component smoke test using our own hidden WebView2 control and sample.
No remote control, external pages, desktop UI, engine, or actual document operations.
The WebView test profile and optional preview stay under tests7/map-view-*.local.
"""
import os,sys,traceback,tempfile,json,re
from pathlib import Path
import clr,webview
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app'
UI=APP/'ui'
LIB=Path(webview.__file__).parent/'lib'
for assembly in ('System.Windows.Forms','System.Drawing',*(str(LIB/('Microsoft.Web.WebView2.'+k+'.dll')) for k in ('Core','WinForms'))):
    clr.AddReference(assembly)
from System.Drawing import Size
from System.Threading import Thread,ThreadStart,ApartmentState
from System.Windows.Forms import Form,DockStyle,Application,Timer
from Microsoft.Web.WebView2.WinForms import WebView2,CoreWebView2CreationProperties
from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
from System.IO import MemoryStream

def read(path):
    return path.read_text('utf8')
def make_page():
    template=read(UI/'index.html')
    # Keep the app's own top-level layout, CSP and all CSS to catch selector conflicts.
    template=template.split('<script>')[0]
    template=re.sub(r'<!--file:([^<>]+\.css)-->',lambda m:read(UI/m[1]),template)
    if '#dialog.m7' not in template:
        template=template.replace('</style>',read(UI/'cartography7.css')+'</style>')
    shim="""window.problem=[];window.addEventListener('error',ev=>problem.push(ev.message+' @ '+ev.lineno));
window.addEventListener('unhandledrejection',ev=>problem.push(String(ev.reason)));
window.FlowLearn={open(){},openBook:''};window.Workbench={open(){},busy(){return false}};
window.ProjectBook={busy(){return false}};window.Outside={busy(){return false}};
window.sample="""+json.dumps(read(APP/'examples/Brookside.inp'))+';'
    pages=[shim,*(read(UI/(s+'.js')) for s in ('icons','inp','map','cartography7','pro7','main')),CHECK]
    return template+''.join('<script>'+s+'</script>'for s in pages)+'</body></html>'

CHECK=r"""
window.testMap=async function(language,show='query'){
 let count=0;
 const assert=(x,k='')=>{if(!x||problem.length)throw Error([count,k,problem.join(' '),$('#m7status')?.textContent,$('#notices').textContent].join(' '));count++};
 const tick=()=>new Promise(r=>setTimeout(r,30));
 const get=id=>document.getElementById('m7'+id);
 const click=id=>{const el=get(id);assert(el&&!el.disabled,'click '+id);el.click()};
 const change=(id,v)=>{const el=get(id);assert(el&&!el.disabled,id);el.value=v;assert(el.value===String(v),id+' '+v);el.dispatchEvent(new Event('input',{bubbles:true}))};
 const layout=()=>{for(const s of ['#dialog.m7','.m7body','.m7map','#m7side','.m7tools','#dialog.m7 header','#dialog.m7 footer']){
   const el=$(s);assert(el&&el.clientWidth>0&&el.scrollWidth<=el.clientWidth+3,s+' '+el?.scrollWidth+'/'+el?.clientWidth)
 }};
 const open=()=>{$('#layers').click();const b=$('#pop button');assert(b.textContent.includes(lang==='zh'?'地图工作台':'Map studio'),'Layers menu');b.click();assert($('#dialog').open,'open');layout()};
 const close=()=>{click('cancel');assert(!$('#dialog').open&&$('#mapView #network'),'cancel')};
 const out=[];
 const canvas=document.createElement('canvas');canvas.width=20;canvas.height=30;
 window.api=async(method,args)=>{out.push({method,args});if(method==='background')return canvas.toDataURL();if(method==='slice')return {S1:0,S2:3.5,S3:null,S7:6.25};return null};
 lang=language;applyData({text:sample,name:'Brookside.inp',path:''});
 await tick();
 open();change('column',4);change('test','gt');change('value','60');
 const ids=model.rows('SUBCATCHMENTS').filter(r=>Number(r[4])>60).map(r=>r[0]);
 assert($$('#m7rows tbody tr').length===ids.length,'hits');
 get('edit').open=true;await tick();change('op','mul');change('arg','0.9');click('preview');layout();
 assert(get('rows').querySelectorAll('tbody td:nth-child(3)').length===ids.length,'changes');
 click('commit');assert(!$('#dialog').open&&source!==sample,'commit');assert(+model.rows('SUBCATCHMENTS').find(r=>r[0]==='S6')[4]===70.2,'new value');
 assert(undo.length===1,'undo stack');await historyStep(true);assert(source===sample,'undo');
 open();click('tabstyle');change('cuts','20 30 50 70 80');change('fill','cross');change('cmap','1');change('radius',8);
 assert($('#network defs pattern')&&$('#network .pick .hot[r="8"]'),'thematic marks');layout();
 click('apply');assert(!$('#dialog').open&&$('#network defs pattern'),'apply style');
 open();click('tabimage');click('load');await tick();assert(cart.access7().bg?.px===20,'load');
 get('world').value='2 0 0 -2 101 499';click('align');layout();
 assert(cart.access7().bg?.world?.[4]===100,'world pixel centre');
 assert($('#network image').getAttribute('transform').startsWith('matrix('),'affine');click('apply');
 cart.export();await tick();
 const result=out.find(x=>x.method==='saveText').args.text;
 assert(result.includes('matrix(')&&result.includes('data:image/png'),'SVG export');
 open();click('tabextent');change('b0','-20');layout();click('writeBox');
 assert(model.rows('MAP').find(r=>r[0]==='DIMENSIONS')[1]==='-20','extent');
 await historyStep(true);assert(source===sample,'undo map');
 open();click('tablabel');change('noteText','S8 inlet');change('lx',400);change('ly',210);layout();click('writeNote');
 assert(model.rows('LABELS').some(r=>r[2]==='"S8 inlet"'),'label');
 await historyStep(true);open();change('group','CONDUITS');change('column','node');change('test','is');change('value','J1');assert(get('rows').textContent.includes('P1'),'adjacency');close();
 runData={report:''};meta={start:'2024-07-16T08:05:00',n:2,step:300,vars:{sub:[{zh:'径流',en:'Runoff',unit:'L/s'}]},ids:{sub:['S1','S2','S3','S7'],node:[],link:[]}};
 cart.index=1;cart.variable=0;navigate('map');await tick();open();change('column','v0');change('test','gt');change('value',3);await tick();
 assert(get('result').textContent.includes('08:10:00'),'saved time');assert($$('#m7rows tbody tr').length===2,'saved output filtering');
 click('csv');await tick();assert(out.some(o=>o.method==='saveText'&&o.args.ext==='csv'&&o.args.text.includes('S7')&&!o.args.text.includes('S3')),'export');
 close();applyData({text:sample,name:'Brookside.inp',path:''});open();change('column',4);change('test','ge');change('value',55);
 if(show==='style'){click('tabstyle');change('cmap',3);change('fill','diagonal')}
 if(show==='edit'){get('edit').open=true;await tick();change('op','add');change('arg','-8');click('preview')}
 await tick();layout();assert(!problem.length,'errors');
 window.results7={count,lang,width:innerWidth,height:innerHeight,show};
}
"""
results=[]
def run(*,prefix='map-view-',cases=None,source_factory=make_page,bind=None):
    try:
        profile=Path(tempfile.mkdtemp(prefix=prefix,suffix='.local',dir=ROOT))
        os.environ['WEBVIEW2_USER_DATA_FOLDER']=str(profile)
        os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS']='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"'
        os.environ['PATH']=str(LIB/'runtimes/win-x64/native')+os.pathsep+os.environ['PATH']
        form=Form()
        form.Text='Map component test'
        form.ShowInTaskbar=False
        form.Opacity=0.0
        view=WebView2()
        view.Dock=DockStyle.Fill
        storage=CoreWebView2CreationProperties()
        storage.UserDataFolder=str(profile)
        view.CreationProperties=storage
        form.Controls.Add(view)
        page=source_factory()
        if bind:bind(view,profile)
        if cases is None:cases=[('zh',1360,810,'query'),('en',980,660,'edit'),('zh',1100,730,'style')]
        form.ClientSize=Size(*cases[0][1:3])
        task=[None];step=[0,0];timer=Timer();timer.Interval=100
        stream=[None]
        def start(*args):task[0]=view.EnsureCoreWebView2Async(None)
        def done(problem=None):
            if problem:results.append({'error':problem})
            timer.Stop();form.Close()
        def tick(*args):
            try:
                step[1]+=1
                if step[1]>270:return done('timeout at '+str(step[0]))
                job=task[0]
                if job is None or not job.IsCompleted:return
                if job.IsFaulted:raise RuntimeError(str(job.Exception))
                language,w,h,tab=cases[0]
                if step[0]==0:
                    form.ClientSize=Size(w,h);view.NavigateToString(page);step[:]=[1,0]
                elif step[0]==1:
                    if step[1]<9:return
                    task[0]=view.ExecuteScriptAsync("if(window.testMap)window.testMap('%s','%s').catch(e=>window.results7={error:e.message,stack:e.stack});else window.results7={error:'load failed '+window.problem}"%(language,tab))
                    step[0]=2
                elif step[0]==2:
                    task[0]=view.ExecuteScriptAsync("window.results7||null");step[0]=3
                elif step[0]==3:
                    result=json.loads(job.Result)
                    if result is None:step[0]=2;return
                    results.append(result)
                    if '--preview' in sys.argv:
                        stream[0]=MemoryStream()
                        task[0]=view.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream[0])
                        step[0]=4
                    else:step[0]=5
                elif step[0]==4:
                    filename=profile/(language+'-'+tab+'.png')
                    filename.write_bytes(bytes(stream[0].ToArray()))
                    results[-1]['preview']=filename.relative_to(ROOT).as_posix()
                    stream[0].Dispose();step[0]=5
                elif step[0]==5:
                    cases.pop(0)
                    if not cases or results[-1].get('error'):return done()
                    step[0]=0
            except Exception:done(traceback.format_exc())
        form.Shown+=start;timer.Tick+=tick
        timer.Start();Application.Run(form)
        view.Dispose();form.Dispose()
    except Exception:results.append({'error':traceback.format_exc()})
def test(n=3,**kwargs):
    thread=Thread(ThreadStart(lambda:run(**kwargs)));thread.SetApartmentState(ApartmentState.STA)
    thread.Start();thread.Join(95000)
    print(json.dumps(results,ensure_ascii=True))
    if len(results)!=n or any('error' in r for r in results):sys.exit(1)
if __name__=='__main__':test()
