"""Exercise our own invisible WinForms WebView2 and backend, with an isolated file picker."""
import json
import sys
from pathlib import Path
import map7_view as harness
from map7_view import UI, APP, ROOT, read
sys.path.insert(0,str(APP))
import exportmap7
CHECK = r"""
window.testMap=async function(language,kind){
 const g=k=>document.getElementById('ex7'+k);
 const button=k=>document.querySelector('[data-fmt="'+k+'"]');
 const wait=ms=>new Promise(r=>setTimeout(r,ms));
 let count=0,seq=0,pending={},files=[];
 const assert=(v,k='')=>{if(!v||problem.length)throw Error([count,k,g('status')?.textContent,g('wait')?.textContent,...problem].join('  '));count++};
 const ask=a=>new Promise((resolve,reject)=>{
    const id=++seq;pending[id]={resolve,reject};chrome.webview.postMessage({id,args:a});
 });
 chrome.webview.addEventListener('message',e=>{
    const {id,result,error}=e.data;if(!pending[id])return;
    if(error)pending[id].reject(Error(error));else pending[id].resolve(result);delete pending[id]
 });
 window.api=async(method,args)=>{
    if(method!=='exportmap7')return null;
    const res=await ask(args);if(args.op==='save')files.push(res.file);return res;
 };
 lang=language;
 const project=sample+(kind==='missing'?'\n[JUNCTIONS]\nBad 0 1\n':'')+'\n[LABELS]\n100 650 "雨水花园 / Garden" "" "Arial" 10 0 0\n';
 applyData({text:project,name:'Brookside.inp',path:''});
 await wait(60);
 async function ready(){
  for(let i=0;i<150;i++){
    if(g('image')&&!g('image').hidden&&g('image').naturalWidth>0&&g('image').complete)return;
    await wait(28)
  }
  assert(false,'preview timeout')
 }
 function layout(){
  for(const key of ['#dialog.ex7','.ex7body','.ex7 aside','.ex7preview','.ex7 header','.ex7 footer']){
   let el=document.querySelector(key);assert(el&&el.scrollWidth<=el.clientWidth+1,key+' · '+el?.scrollWidth+'/'+el?.clientWidth)
  }
 }
 async function save(){
    const prev=files.length;
    assert(!g('save').disabled,'enabled');
    g('save').click();
    for(let i=0;i<120;i++){
     if(files.length===prev+1&&!g('save').disabled)return;
     await wait(30);
    }
    assert(false,'saving')
 }
 Flow7MapExport.open();await ready();layout();
 if(kind==='missing'){
   assert(g('save').disabled&&!g('ack').hidden,'check incomplete geometry');
   g('accept').click();assert(!g('save').disabled);
   button('svg').click();await ready();assert(g('save').disabled&&!g('accept').checked);
   g('accept').click();await save();
 }else{
   assert(g('ack').hidden&&!g('save').disabled,'complete');
   assert(g('nnodes').textContent==='12 / 12'&&g('nareas').textContent==='12 / 12');
   if(kind==='dxf'){
     for(const layer of document.querySelectorAll('.ex7layers input'))layer.click();
     assert(g('save').disabled);button('map').click();await ready();
     assert(document.querySelector('.ex7layers input').checked&&g('layerSet').disabled);
     button('svg').click();assert(!document.querySelector('.ex7layers input').checked);
     for(const layer of document.querySelectorAll('.ex7layers input'))layer.click();
     button('png').click();button('dxf').click();await ready();
     g('symbol').value='square';g('symbol').dispatchEvent(new Event('change'));await ready();
   }else button(kind).click();
   await ready();
   if(kind!=='map'){g('ids').click();await ready()}
   await save();
 }
 layout();
 assert(files.length===1&&files[0].endsWith('.'+(kind==='missing'?'svg':kind)));
 assert(source===project&&!dirty,'no edits');
 const state={count,files,kind,lang};
 g('close').click();assert(!document.querySelector('dialog[open]'),'close');
 Flow7MapExport.open();button(kind==='missing'?'svg':kind).click();
 if(kind!=='map'&&kind!=='missing')g('ids').click();
 await ready();layout();
 state.count=count;window.results7=state;
}
"""

def make():
    base=harness.make_page().split('<script>'+harness.CHECK)[0]
    if '#dialog.ex7' not in base:base=base.replace('</style>',read(UI/'exportmap7.css')+'</style>')
    return base+'<script>'+read(UI/'exportmap7.js')+'</script><script>'+CHECK+'</script></body></html>'

def bind(view,profile):
    class Sink:
        n=0
        def _ask(self,ext,label,name):
            assert ext in exportmap7.FORMATS and Path(name).name==name
            self.n+=1
            return profile/(str(self.n)+'-'+name)
    sink=Sink()
    def message(sender,event):
        data=json.loads(event.WebMessageAsJson)
        try:
            result=exportmap7.dispatch(sink,data['args'])
            if data['args']['op']=='save':
                assert result['size']==(profile/result['file']).stat().st_size
            reply={'id':data['id'],'result':result}
        except Exception as ex:reply={'id':data['id'],'error':str(ex)}
        view.CoreWebView2.PostWebMessageAsJson(json.dumps(reply))
    def init(sender,args):
        if args.IsSuccess:view.CoreWebView2.WebMessageReceived+=message
    view.CoreWebView2InitializationCompleted+=init

if __name__=='__main__':
    cases=[('zh',1360,820,'dxf'),('en',980,660,'map'),('zh',1120,730,'emf'),
           ('zh',1140,750,'png'),('en',960,680,'svg'),('zh',980,680,'missing')]
    harness.test(len(cases),prefix='exportmap-view-',cases=cases,source_factory=make,bind=bind)
