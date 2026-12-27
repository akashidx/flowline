"""End-to-end local print preview against the actual backend in the isolated WebView component.
The only destination is the newly created tests7/print-view-*.local profile, with no real file dialog.
"""
import json,sys,traceback,base64
from pathlib import Path
import map7_view as harness
from map7_view import UI,APP,ROOT,read
sys.path.insert(0,str(APP))
import print7
RPT=ROOT.parent/'offline-manual/docs/Yard-Check/050-design.rpt'
REPORT=RPT.read_text('latin1') if RPT.is_file() else 'Report pagination test\n'+('Test row   16.237 LPS\n'*260)
CHECK=r"""
window.testMap=async function(language,kind){
 let count=0,holds={},seq=0,saves=[];
 function ask(a){return new Promise((resolve,reject)=>{
    const id=++seq;holds[id]={resolve,reject};chrome.webview.postMessage({id,args:a});
 })}
 chrome.webview.addEventListener('message',e=>{
    const {id,result,error}=e.data;if(!holds[id])return;
    if(error)holds[id].reject(Error(error));else holds[id].resolve(result);delete holds[id]
 });
 const get=id=>document.getElementById('fp7'+id);
 const assert=(x,k='')=>{if(!x||problem.length)throw Error([count,k,problem.join(' '),get('message')?.textContent].join(' '));count++};
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 async function ready(){
   for(let i=0;i<100;i++){if(!get('save')?.disabled&&get('paperView')?.querySelector('svg'))return;await wait(36)}
   assert(false,'preview timeout')
 }
 const change=(id,v)=>{const el=get(id);assert(el,id);el.value=v;assert(String(v)===el.value,id+' value');el.dispatchEvent(new Event('input',{bubbles:true}))};
 const click=id=>{assert(get(id)&&!get(id).disabled,id);get(id).click()};
 const apiLog=[];
 window.api=async(method,args)=>{
   if(method==='slice')return {S1:10,S2:42,S3:2,S4:6,S5:0,S6:75,S7:1,S8:46,S9:31,S10:25,S11:8,S12:61};
   if(method!=='print7')return null;
   apiLog.push(args.op);const result=await ask(args);
   if(args.op==='save')saves.push(result);
   return result
 };
 lang=language;applyData({text:sample,name:'Brookside.inp',path:''});
 await wait(40);
 runData={report:example_report};
 if(kind==='map'){
  meta={start:'2024-07-16T08:05:00',n:2,step:300,vars:{sub:[{zh:'径流',en:'Runoff',unit:'L/s'}]},ids:{sub:model.rows('SUBCATCHMENTS').map(r=>r[0]),node:[],link:[]}};
  cart.index=1;cart.variable=0;navigate('map');await wait(55);
 }
 if(kind==='chart'){
   page='results';
   $('#workspace').innerHTML='<div class="rs-title">Chart fixture</div><small>L/s</small><div><span class="rs-key"><i class="rs-dot" style="background:#087e78"></i>S2</span></div><div class="rs-chart"><svg viewBox="0 0 600 320"><path d="M10 290L180 120L360 60L590 290" stroke="#123d45" stroke-width="4" fill="none"/><path class="rs-cross" d="M20 0V300"/></svg></div>';
 }
 if(kind==='atlas'){
   page='atlas';$('#workspace').innerHTML='<img id="axpreview">';
   $('#axpreview').src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" width="1680" height="1188" viewBox="0 0 1680 1188"><rect width="1680" height="1188" fill="#f6eeda"/><text x="40" y="120" font-size="64">Atlas fixture</text></svg>');
 }
 assert(Flow7Print.open(kind),'open');await ready();assert(get('kind').value===kind);
 if(kind==='rpt'){
   change('paper','A3');change('header','SWMM / Diagnosis');change('numbers','tc');change('orient','landscape');await ready();
   assert(Number(get('page').max)>1,'pagination');click('next');await ready();assert(Number(get('page').value)===2);
   change('pages','single')
 }else if(kind==='map'){
   change('paper','A3');change('scale',95);await ready();
   assert(get('paperView').querySelector('image'),'map graphic')
 }else if(kind==='inp'){
   change('paper','Letter');change('header','模型输入文件');await ready();
   change('left',120);change('right',120);await wait(250);assert(get('save').disabled,'reject invalid margins');
   change('left',12);change('right',12);await ready();click('grid')
 }
 click('width');click('fit');
 for(const selector of ['#dialog.fp7','.fp7body','#fp7controls','.fp7main','#dialog.fp7 header','#dialog.fp7 footer']){
   const el=$(selector);assert(el&&el.clientWidth>0&&el.scrollWidth<=el.clientWidth+3,selector+' '+el?.scrollWidth+'/'+el?.clientWidth)
 }
 click('save');
 for(let i=0;i<140&&saves.length===0;i++)await wait(40);
 assert(saves.length===1&&saves[0].size>500&&saves[0].file.endsWith('.pdf'),'save');
 if(kind==='rpt')assert(saves[0].count===1,'current page only');
 assert(!problem.length&&sample===source&&!dirty,'no edits');
 window.results7={count,lang,width:innerWidth,kind,pages:get('total').textContent,pdf:saves[0].file};
}
"""
def make():
    base=harness.make_page().split('<script>'+harness.CHECK)[0]
    if '#dialog.fp7' not in base:base=base.replace('</style>',read(UI/'print7.css')+'</style>')
    return base+'<script>'+read(UI/'print7.js')+'</script><script>window.example_report='+json.dumps(REPORT)+';'+CHECK+'</script></body></html>'
def bind(view,profile):
    class Sink:
        _printing=False
        def _ask(self,ext,label,name):
            assert ext=='pdf' and Path(name).name==name
            return profile/name
    sink=Sink()
    def message(sender,event):
        try:
            data=json.loads(event.WebMessageAsJson)
            result=print7.dispatch(sink,data['args'])
            if data['args']['op']=='save':
                content=(profile/result['file']).read_bytes()
                assert content.startswith(b'%PDF-') and b'%%EOF' in content
            reply={'id':data['id'],'result':result}
        except Exception as ex:reply={'id':data['id'],'error':str(ex)}
        view.CoreWebView2.PostWebMessageAsJson(json.dumps(reply))
    def init(sender,args):
        if args.IsSuccess:view.CoreWebView2.WebMessageReceived+=message
    view.CoreWebView2InitializationCompleted+=init

if __name__=='__main__':
    cases=[('zh',1360,810,'map'),('en',980,660,'rpt'),('zh',1100,730,'inp'),('zh',1152,740,'chart'),('en',1080,710,'atlas')]
    harness.test(len(cases),prefix='print-view-',cases=cases,source_factory=make,bind=bind)
