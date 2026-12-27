"""Click the print pane offline, use the actual Layout, and never invoke a printer or save a file."""
from pathlib import Path
import json, os, sys, tempfile, traceback
import webview, clr

HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
wd=Path(tempfile.mkdtemp(prefix='paper-',suffix='.local',dir=HERE))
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

html = """<!doctype html><html><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'none'"><style>"""
sys.path.insert(0,str(APP))
from print7 import Layout
html+=ui('main.css')+ui('print7.css')+'</style></head><body><dialog id="dialog"></dialog><script>'
html+='const source='+json.dumps(example).replace('<',r'\u003c')+';\n'+ui('print7.js')+'\n;'
html+=r"""
let issue='',lang,runData=null,running=false,page='model',model={},resolvers={},serial=0,n=0
const delays=ms=>new Promise(r=>setTimeout(r,ms))
const icon=()=>'',esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('"','&quot;')
const checks={zh:[],en:[]},calls=[]
const g=k=>document.getElementById('fp7'+k)
const ok=(v,k)=>{if(!v||issue)throw Error([k,lang,n,issue,g('message')?.innerText].join(' '));n++}
function toast(x){throw Error(x)}
window.addEventListener('error',e=>issue=e.message)
async function api(m,a){
 if(m!=='print7'||a.kind!=='inp')throw Error('only print preview for INP')
 const id=++serial
 calls.push(a)
 return new Promise((resolve,reject)=>{
  resolvers[id]={resolve,reject}
  chrome.webview.postMessage({id,a})
 })
}
chrome.webview.addEventListener('message',e=>{
 const {id,value,error}=e.data,reply=resolvers[id]
 if(error)reply.reject(Error(error));else reply.resolve(value)
 delete resolvers[id]
})
const set=(k,v)=>{g(k).value=v;ok(g(k).value===String(v),k);g(k).dispatchEvent(new Event('input',{bubbles:true}))}
const click=k=>{const x=g(k);ok(x&&x.isConnected&&x.getClientRects().length&&!x.closest('[inert],[hidden]')&&!x.disabled,k);x.click()}
async function wait(fn){
 for(let i=0;i<125;i++){if(fn())return;await delays(25)}
 throw Error('timeout '+n+' '+g('message')?.innerText)
}
const settled=()=>wait(()=>g('paperView')?.querySelector('svg')&&!g('save').disabled)
const line=s=>[...g('paperView').querySelectorAll('text')].find(el=>el.textContent===s)
const dims=()=>g('paperView').querySelector('svg').viewBox.baseVal
const certify=(items,message)=>{for(const id of items)checks[lang].push([id,message])}
async function run(){
 for(lang of ['zh','en']){
  ok(Flow7Print.open('inp'),'open');await settled()
  const original=calls.at(-1)
  ok(original.paper==='A4'&&g('page').max>1,'paged INP')
  const beforeWidth=g('viewport').clientWidth
  click('width');const w=parseFloat(g('paperView').style.width)
  ok(Math.abs(w-beforeWidth+48)<1,'page width '+w+' viewport '+beforeWidth)
  click('fit')
  ok(parseFloat(g('paperView').style.height)<=g('viewport').clientHeight-39&&parseFloat(g('paperView').style.width)<=w,'fit')
  certify([707,708],'点击页宽和整页，按真实视口核对纸面像素边界')
  click('next');await settled()
  ok(g('page').value==='2'&&!g('prev').disabled,'second')
  click('prev');await settled()
  ok(g('page').value==='1'&&g('prev').disabled,'first')
  certify([711,712],'第一页前进到 2，再返回 1，核对页码与上一页禁用')
  set('orient','landscape');set('left','22');set('top','24');set('right','12');set('bottom','20')
  set('numbers','none');set('header','HEAD');set('footer','FOOT')
  const mm=72/25.4
  for(let i=0;i<3;i++){
   const align='lcr'[i]
   set('headPos',align);set('footPos',align);await settled()
   ok(Math.abs(dims().width/mm-297)<.01&&Math.abs(dims().height/mm-210)<.01,'A4 landscape')
   ok(calls.at(-1).margins.join()==='22,24,12,20','four margins')
   for(const label of ['HEAD','FOOT']){
    const el=line(label)
    const width=+el.getAttribute('textLength')
    const expected=22*mm+(dims().width-34*mm-width)*(i/2)
    ok(Math.abs(+el.getAttribute('x')-expected)<.01,'alignment '+align)
   }
   certify([659+i,665+i],'页眉和页脚选择 '+align+'，按纸张、左右边距和文字宽度验证 SVG 起点')
  }
  certify([644,648,655],'切换 A4 横向并改四边距，验证纸面 297 × 210 mm 与页眉页脚输入')
  click('hOn');await settled();ok(!line('HEAD')&&line('FOOT'),'header off')
  click('hOn');click('fOn');await settled();ok(line('HEAD')&&!line('FOOT'),'footer off')
  certify([662,668],'分别关闭页眉及页脚，在真实排版预览核对另一端保留')
  click('printer')
  await wait(()=>calls.at(-1).op==='printer'&&g('message').innerText.includes(lang==='zh'?'未完成打印':'Print not completed'))
  ok(calls.at(-1).footer===''&&calls.at(-1).header==='HEAD','print request')
  certify([709],'实际点击打印，传给隔离接收器的页眉正确，返回取消后显示未完成。未启动设备')
  click('save')
  await wait(()=>calls.at(-1).op==='save'&&g('message').innerText.includes('proof.pdf'))
  ok(calls.at(-1).landscape&&calls.at(-1).footer==='','save')
  certify([642],'确认途径为直接导出。内存 PDF 渲染使用横向和最终页眉参数，无单独页面设置确认窗')
  set('right','44');await settled()
  const used=calls.length;click('close')
  ok(!document.querySelector('dialog[open]')&&calls.length===used,'closed without another save')
  ok(Flow7Print.open('inp'),'again');await settled()
  ok(calls.at(-1).margins.join()===original.margins.join()&&!calls.at(-1).landscape,'discard edits')
  click('close')
  certify([643,710],'改右边距后关闭且无再导出，重开恢复纸张方向和边距。页面设置与预览合一')
 }
 return {...checks,n,width:innerWidth}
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
                    def receive(sender,args):
                        packet=json.loads(args.WebMessageAsJson)
                        data=packet['a']
                        try:
                            if data.get('kind')!='inp' or data.get('text')!=example:raise ValueError('Unexpected content')
                            layout=Layout(data)
                            if data['op']=='preview':value=layout.page(data['page'])
                            elif data['op']=='save':
                                raw=layout.pdf(data)
                                if not raw.startswith(b'%PDF-')or b'%%EOF' not in raw:raise ValueError('PDF')
                                value={'file':'proof.pdf','count':layout.count}
                            elif data['op']=='printer':value=None
                            else:raise ValueError('operation')
                            result={'id':packet['id'],'value':value}
                        except Exception as ex:result={'id':packet['id'],'error':str(ex)}
                        sender.PostWebMessageAsJson(json.dumps(result))
                    view.CoreWebView2.WebMessageReceived+=receive
                    view.NavigateToString(html)
                elif n>250:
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
thread.Join(45000)
if not results or results[0].get('error'):
    print(json.dumps(results,ensure_ascii=False));sys.exit(1)
result=results[0]
assert result['zh']==result['en'] and len(result['zh'])>0
with (wd/'controls.json').open('x',encoding='utf8')as f:
    json.dump(result,f,indent=2,ensure_ascii=False,sort_keys=True)
print(json.dumps({'run':wd.name,'controls':len(result['zh']),'width':result['width'],'checks':result['n']}))
