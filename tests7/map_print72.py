"""Bilingual page setup + map acceptance, only with the isolated WebView2 component.
../py7/Scripts/python.exe -B -X utf8 tests7/map_print72.py --preview
Files stay in a fresh tests7/map-print72-*.local test profile. The only actions
forwarded to the print backend are preview and PDF. No printer call is made.
"""
import csv,hashlib,json,sys
from pathlib import Path
import map7_view as host
from map7_view import ROOT,UI,APP,read
sys.path.insert(0,str(APP))
from PIL import Image
import print7,map_io7
WORK=ROOT.parents[1]
TARGET=WORK/'map72.json'
TITLES={int(r[0]):r[2] for r in csv.reader((ROOT.parent/'reference/review51.csv').read_text('utf8').splitlines())if r[0].isdigit()}
WINDOWS=[19,182,46,177,88,175,143,144,158,159,167,191]
CHECK=r"""
window.testMap=async function(language,show){
 let step='load',checks=0,clicks=0,changes=0,flags=[],windows={},controls={},requests={},seq=0,printer=[],pdfs=[],files=[],lastSpec;
 const A=(x,name='')=>{checks++;if(!x||problem.length)throw Error([checks,step,name,problem.join(' '),$('#m7status')?.textContent,$('#fp7message')?.textContent,$('#notices').lastElementChild?.textContent].join(' '))};
 const tick=(ms=25)=>new Promise(r=>setTimeout(r,ms)),until=async(fn,k)=>{for(let i=0;i<145;i++){if(fn())return;await tick()}A(false,k)};
 const click=b=>{if(typeof b==='string')b=$(b);A(b&&!b.disabled&&b.getClientRects().length,'inactive '+(b?.id||'button'));b.scrollIntoView({block:'nearest'});b.click();clicks++};
 const set=(b,v)=>{if(typeof b==='string')b=$(b);A(b&&!b.disabled&&b.getClientRects().length,'missing '+b?.id);b.scrollIntoView({block:'nearest'});
   if(b.type==='checkbox'){if(v!==b.checked)click(b);A(b.checked===v);return}
   b.value=v;A(b.value===String(v),'value '+b.id);b.dispatchEvent(new Event('input',{bubbles:true}));changes++};
 const load=(text=sample)=>applyData({text,name:'Brookside.inp',path:''});
 const undoFresh=async(t=sample)=>{click('#undo');await tick();A(source===t&&!dirty&&!undo.length,'undo exact')};
 const m=k=>$('#m7'+k),p=k=>$('#fp7'+k),K=Flow7Map.kit,state=()=>cart.access7();
 const go=async n=>{
   step='#'+n;click('#commands7');
   if(n<100){const row=Flow7Catalog.find(r=>r[1]===records[n]);A(row,'catalog');
     const section=row[2].split(' → ')[0];click('#f7 [data-menu="'+section+'"]');
     const pos=Flow7Catalog.filter(r=>r[0]==='main'&&r[2].startsWith(section+' → ')&&r[4]!=='group').indexOf(row);
     const target=$$('#f7 .p7commands [data-act]')[pos];A(target&&target.dataset.act===row[4],'menu '+n);click(target);
   }else{
     click('#f7 .f7nav [data-act="library"]');set('#f7search',records[n]);A($$('#f7 .f7items [data-act]').length===1,'index '+n);click('#f7 .f7items [data-act]')
   }
   await tick()
 };
 const done=(n,t)=>{A(!windows[n]);windows[n]=t};
 const ui=()=>{for(let s of ['#dialog.fp7','.fp7body','#fp7controls','.fp7main','#dialog.fp7 header','#dialog.fp7 footer']){let el=$(s);A(el&&el.clientWidth>0&&el.scrollWidth<=el.clientWidth+3,'overflow '+s+' '+el?.scrollWidth)}};
 const ready=async()=>{await until(()=>!(p('ok')||p('save'))?.disabled&&p('paperView')?.querySelector('svg'),'preview');ui()};
 const close=async()=>{click(p('close'));await tick();A(!$('#dialog').open)};
 const back=async(apply=false)=>{click(m(apply?'apply':'cancel'));await tick();A(!K.D&&!$('#dialog').open)};
 chrome.webview.addEventListener('message',e=>{const {id,result,error}=e.data;
    const q=requests[id];if(!q)return;delete requests[id];if(error)q.reject(Error(error));else q.resolve(result)});
 const ask=(method,a)=>new Promise((resolve,reject)=>{const id=++seq;requests[id]={resolve,reject};chrome.webview.postMessage({id,method,a})});
 window.api=async(method,a={})=>{
   if(method==='dirty')return true;
   if(method==='prefs7')return {};
   if(method==='mapio7'){let q=await ask(method,a);if(a.op==='save')files.push(q.name);return q}
   if(method==='print7'){
     if(a.op==='printer'){printer.push(a);return null} // inspect parameters only, never cross native bridge
     if(a.op==='deviceList')return ['Test-only virtual device'];
     if(a.op==='deviceInfo')return {papers:['A3','A4'],duplex:true};
     if(a.op==='preview')lastSpec=a;
     A(a.op==='save'||a.op==='preview');const q=await ask(method,a);if(a.op==='save')pdfs.push(q);return q
   }
   throw Error('Unexpected API '+method)
 };
 lang=language;await Flow7.init();load();await tick();
 const label=tr('第一组 · 溪畔','Brookside · One'),foot='July 2024',unit='Test-only virtual device';
 const inputs=Object.entries({paper:'A3',orient:'portrait',left:21,top:15,right:19,bottom:16,frame:true,scale:88,headPos:'c',footPos:'r',numbers:'bl',header:label,footer:foot});
 const expect=()=>{for(const [id,v]of inputs)A(typeof v==='boolean'?p(id).checked===v:p(id).value===String(v),'committed '+id+'='+p(id).value);A(p('device').value===unit,'device')};
 await go(18);await ready();A(p('ok')&&!p('printer')&&!p('save')&&p('paper').value==='A4');
 set(p('orient'),'portrait');set(p('left'),120);set(p('right'),120);await tick(300);
 A(p('ok').disabled&&p('message').classList.contains('bad'),'reject margins');click(p('reset'));await ready();
 A(+p('left').value===12&&p('orient').value==='landscape','restored defaults');
 for(const [id,v]of inputs)set(p(id),v);
 click(p('devices'));await tick();set(p('device'),unit);p('device').dispatchEvent(new Event('change'));await tick();await ready();
 A(p('deviceHelp').textContent.includes('A3'));expect();click(p('ok'));await tick();
 A(!$('#dialog').open&&source===sample&&!dirty);
 await go(178);await ready();expect();set(p('header'),'Do not keep');set(p('right'),4);set(p('frame'),false);await ready();await close();
 await go(19);await ready();expect();A(p('save')&&p('printer')&&p('paperView').querySelector('image'));
 A(p('dimensions').textContent.includes('297 × 420')&&p('paperView').textContent.includes(label),'A3 portrait header');
 controls[642]='文件 → 页面设置、功能索引 → 页面设置。超出纸宽的页边距禁止确定，恢复默认后改 A3 纵向、左上右下 21/15/19/16 mm、图形 88%、外框、页眉页脚与页码，确定后重新打开与预览逐项一致。设置只保留在当前工程会话，设备用测试列表隔离。';
 controls[643]='另开页面设置，改页眉、右边距和外框后取消，再次预览仍为上次确定值。另验 Esc 取消恢复；不改 INP、不写系统偏好。';
 click(p('grid'));A(p('paperView').classList.contains('guides'));const startZoom=p('zoom').textContent;
 click(p('width'));const wide=p('zoom').textContent;click(p('fit'));A(p('zoom').textContent===startZoom&&wide!==startZoom);
 click(p('plus'));A(p('zoom').textContent!==startZoom);click(p('minus'));click(p('grid'));A(!p('paperView').classList.contains('guides'));
 set(p('kind'),'inp');await ready();expect();A(lastSpec.kind==='inp'&&!lastSpec.landscape&&lastSpec.header===label);
 set(p('size'),15);await ready();A(+p('page').max>1);click(p('next'));await ready();A(+p('page').value===2);click(p('prev'));await ready();A(+p('page').value===1);
 set(p('pages'),'range');set(p('first'),2);set(p('last'),1);click(p('save'));await tick();A(!pdfs.length&&p('message').classList.contains('bad'));
 set(p('last'),2);click(p('save'));await until(()=>pdfs.length===1,'PDF output');A(pdfs[0].count===1&&pdfs[0].size>500);
 click(p('keep'));await close();
 done(19,'文件 → 打印预览。中英窗口均继承页面设置，实点整页、页宽、放缩、10 mm 网格。切换 INP 后保留纸张方向和页眉，错误页码范围被拒，选择第 2 页实际生成单页 PDF。');
 await go(182);await ready();expect();set(p('kind'),'inp');await ready();A(p('size').value==='15'&&p('pages').value==='all'&&p('page').value==='1');
 await close();await go(18);await ready();click(p('reset'));await ready();A(p('paper').value==='A4');
 $('#dialog').dispatchEvent(new Event('cancel',{cancelable:true}));await tick();A(!$('#dialog').open);
 await go(20);await ready();expect();click(p('printer'));await tick();
 const packet=printer[0];A(packet&&packet.paper==='A3'&&!packet.landscape&&packet.margins.join()==='21,15,19,16'&&packet.header===label&&packet.footer===foot&&packet.device===unit&&packet.scale===88&&packet.frame&&packet.numbers==='bl'&&packet.headerAlign==='c'&&packet.footerAlign==='r','print inheritance');
 await close();load();await go(182);await ready();
 A(p('paper').value==='A4'&&p('device').value===''&&p('header').value!==label&&p('footer').value!==foot,'project separation');await close();
 done(182,'功能索引 → Preview。验证上一页、下一页、关闭再开、页码范围恢复为全部。系统打印按钮生成的参数与已确认的纸张、边距、页眉页脚、设备一致，打印请求在测试页面内截获，未提交系统。重新打开项目清空临时设置。');
 await go(46);const mini=$('#m7overview svg');A(mini&&mini.querySelectorAll('polygon').length===12);
 const box=mini.getBoundingClientRect(),prev=state().view.x;
 mini.setPointerCapture=()=>{};mini.dispatchEvent(new PointerEvent('pointerdown',{clientX:box.x+53,clientY:box.y+30,bubbles:true}));
 A(state().view.x!==prev);const wheel=d=>mini.dispatchEvent(new WheelEvent('wheel',{bubbles:true,cancelable:true,deltaY:d}));
 const base={...state().view};for(let i=0;i<30;i++){wheel(-120);wheel(120)}
 A(Math.abs(base.zoom-state().view.zoom)<1e-9&&Math.abs(base.x-state().view.x)<1e-9&&Math.abs(base.y-state().view.y)<1e-9);
 await go(46);A(!$('#m7overview'));done(46,'视图 → 鹰眼图。缩略图显示 12 个面，点图改变主视口中心，30 次滚轮往返后中心与倍率误差小于 10⁻⁹，再次执行关闭。');
 await go(177);let panel=$('#m7overview'),header=panel.querySelector('header');const start=panel.offsetLeft;header.setPointerCapture=()=>{};
 for(let [k,x,y]of [['pointerdown',250,130],['pointermove',start>100?180:330,170],['pointerup',290,170]])header.dispatchEvent(new PointerEvent(k,{clientX:x,clientY:y,pointerId:2,bubbles:true}));
 A(panel.offsetLeft!==start&&panel.offsetTop>=0,'inset drag');click('#m7overview button');A(!$('#m7overview'));click('#fit');
 done(177,'功能索引 → Overview Map。拖动标题栏移动浮窗，检查边界约束，点关闭后返回主图全图。移动浮窗只改变界面。');
 await go(88);ckMore();set(m('notationZoom'),125);A(!$('#network g.pick text')&&m('zoom').textContent==='100%');set(m('notationZoom'),100);A($('#network g.pick text'));
 set(m('nodeSize'),true);set(m('linkSize'),true);A($$('#network circle.hot[transform]').length===11&&!$('#network [data-f7legend]'));
 set(m('fill'),'cross');await back(true);A($('#network pattern'));done(88,'工具 → 地图显示选项。编号起显 125%/100% 反复切换不改变实际倍率，关闭独立图例时按值缩放仍生效，网纹填充应用到主图。');
 function ckMore(){if(!m('more').open)click('#m7more summary')}
 await go(175);ckMore();A(m('linkSize').checked&&m('nodeSize').checked&&m('fill').value==='cross');
 set(m('customPaper'),'#e3eaf2');set(m('c0'),m('c1').value);
 A(new Set($$('#network pattern').map(e=>e.id)).size===$$('#network pattern').length);
 set(m('arrowZoom'),201);A(!$('#network .pick polyline.hot + path'));await back();A($('#network .pick polyline.hot + path'));
 done(175,'功能索引 → Map Options。独立缩放状态重开后保留。测试自定义纸色、同色网纹无重复 ID、箭头阈值 201% 与取消恢复。只作用于当前视图。');
 await go(167);set(m('axis7'),'imp');click(m('autos7'));let first=m('lim70').value;
 set(m('lim70'),500);click(m('apply'));A(K.D&&m('status').classList.contains('bad'));set(m('lim70'),first);set(m('ramp7'),3);set(m('frame7'),false);await back(true);
 A($('#network [data-f7legend=sub] rect').getAttribute('stroke')==='none');await go(167);A(m('lim70').value===first);await back();
 done(167,'功能索引 → Legend Editor。按不透水率自动分级，非递增阈值拦截，恢复有效值后应用赭黄色带和无框图例，复开核对首个阈值。');

 await go(144);click(m('link7'));await until(()=>state().bg?.token,'link');
 A(state().bg.relative&&state().bg.px===80&&state().bg.py===52);set(m('world'),'2\n0\n0\n0\n10\n10');click(m('align'));await tick();A(m('status').classList.contains('bad'));
 set(m('world'),'2\n0\n0\n-2\n11\n113');click(m('align'));await tick();
 const bounds=()=>K.bgBox(state().bg).join(',');A(bounds()==='10,10,170,114','world '+bounds());click(m('packSave'));await until(()=>files.length,'pack');
 await back(true);await go(144);click(m('drop'));A(!state().bg);click(m('packOpen'));await until(()=>state().bg?.world,'restore pack');A(bounds()==='10,10,170,114'&&source===sample);await back(true);
 done(144,'功能索引 → Backdrop Image Selector。正式后端读取隔离目录的 80 × 52 测试 PNG，退化变换被拒。按像素中心输入世界文件六参数，保存再打开 .flmap 得到相同边界 10,10 至 170,114。文件选择器仅指向自建测试目录。');
 await go(143);set(m('b0'),180);click(m('setBox'));A(m('status').classList.contains('bad')&&bounds()==='10,10,170,114');
 set(m('b0'),0);click(m('setBox'));A(bounds()==='0,10,170,114');click(m('box7'));A(bounds()==='0,0,1000,700');A(document.querySelectorAll('#m7resize7 table tbody tr').length===4,'applied XY rows');A(document.querySelectorAll('#m7resize7 table tbody td').length===8,'map and background XY columns');await back();A(bounds()==='10,10,170,114');
 done(143,'功能索引 → Backdrop Dimensions。无效角点顺序不能写入，矩形定位后切换底图适配地图，检查 1000 × 700 米外框，取消后恢复原世界定位。');
 const tagged=sample+'\n[TAGS]\nSUBCATCH S2 PLAZA\nNODE J1 EAST\n';
 load(tagged);await go(158);click(m('delnode'));set(m('matchnode'),'East');click(m('attach7'));
 A(K.D.hits.map(o=>o.id).sort().join()==='J1,P1');click(m('reviewDel'));A(!m('confirmDel')&&m('status').classList.contains('bad'));await back();A(source===tagged);
 done(158,'功能索引 → Group Deletion。按节点标签筛选 J1 并含相接 P1，保留分区仍引用时禁止确认。取消后原文一致。未操作用户数据。');
 await go(159);set(m('bfamily'),'SUBCATCHMENTS');click(m('blimit'));set(m('btag'),'plaza');set(m('bfield'),'SUBCATCHMENTS4');set(m('barg'),'115');click(m('bpreview'));A(m('bapply').disabled);
 set(m('barg'),'56');click(m('bpreview'));A(!m('bapply').disabled&&m('bdiff').textContent.includes('S2'));set(m('barg'),'59');A(m('bapply').disabled);
 click(m('bpreview'));click(m('bapply'));click(m('finish'));await tick();A(+model.rows('SUBCATCHMENTS').find(r=>r[0]==='S2')[4]===59);
 await undoFresh(tagged);done(159,'功能索引 → Group Editor。标签 PLAZA 仅命中 S2，115% 被拒，修改预览值使确认失效，重试后写入 59%，撤销逐字恢复。');
 load();await go(191);
 const inspect=async id=>{set('#f7search',id);let row=$$('#f7list .f7item').find(e=>e.querySelector('b').textContent===id);A(row,'find '+id);click(row.querySelector('[data-locate]'));await tick();A(state().sel.id===id)};
 const input=(s,i)=>$('#inspector input[data-edit="'+s+'"][data-idx="'+i+'"]');await inspect('S2');
 A(input('SUBCATCHMENTS',0).readOnly);for(const v of ['', '1 2','55;0','"','-1','101','NaN']){
    set(input('SUBCATCHMENTS',4),v);click('#applyProps');A(source===sample&&input('SUBCATCHMENTS',4).getAttribute('aria-invalid')==='true','block '+v)
 }
 set(input('SUBCATCHMENTS',4),54.5);set(input('SUBAREAS',1),.012);click('#applyProps');A(+model.rows('SUBCATCHMENTS')[1][4]===54.5&&+model.rows('SUBAREAS')[1][1]===.012);await undoFresh();
 await go(191);await inspect('P1');set(input('CONDUITS',3),0);click('#applyProps');A(source===sample);set(input('CONDUITS',3),201.5);set(input('XSECTIONS',2),.82);click('#applyProps');
 A(+model.rows('CONDUITS')[0][3]===201.5&&+model.rows('XSECTIONS')[0][2]===.82);await undoFresh();
 done(191,'功能索引 → Property Editor。筛选并定位 S2 和 P1，试空格拆列、空值、分号、残引号、越界率、非数值与零管长。合法写入 S2 54.5% 和子区糙率、P1 管长 201.5 与断面 0.82，分次完整撤销。属性框仅拦截基础错误，不代替模型诊断。');
 await go(18);set(p('header'),label);set(p('paper'),'A3');set(p('orient'),'portrait');await ready();
 A(!problem.length&&source===sample&&printer.length===1);window.results7={lang,checks,clicks,changes,controls,windows,files,pdfs};
}
"""
def make():
    html=host.make_page().split('<script>'+host.CHECK)[0]
    extra=['window.HelpDesk7={browse(){}};window.records='+json.dumps(TITLES)+';',*(read(UI/(k+'.js'))for k in ['catalog7','workspace7','mapstudio7','print7']),CHECK]
    return html+''.join('<script>'+s+'</script>'for s in extra)+'</body></html>'

def bind(view,profile):
    image=profile/'View.png'
    Image.new('RGB',(80,52),'#e1eadc').save(image)
    class Sink:
        _model=profile/'Brookside.inp'
        _printing=False
        pack=None
        class _window:
            @staticmethod
            def create_file_dialog(*a,**k):
                return [str(image)]
        def _ask(self,ext,label,name=None):
            if ext=='flmap' and name is None:return self.pack
            if ext not in ('flmap','pdf') or not name or Path(name).name!=name:raise RuntimeError('invalid target')
            target=profile/name
            for i in range(1,10):
                if not target.exists():break
                target=profile/(str(i)+'-'+name)
            if ext=='flmap':self.pack=target
            return target
    obj=Sink()
    def message(sender,e):
        d=json.loads(e.WebMessageAsJson)
        try:
            args=d['a']
            if d['method']=='print7' and args['op'] in ('preview','save'):
                v=print7.dispatch(obj,args)
                if args['op']=='save':
                    b=(profile/v['file']).read_bytes()
                    assert b.startswith(b'%PDF-') and b'%%EOF' in b and v['sha256']==hashlib.sha256(b).hexdigest()
            elif d['method']=='mapio7' and args['op'] in ('save','open','image'):
                v=map_io7.dispatch(obj,args)
            else:raise ValueError('method blocked')
            reply={'id':d['id'],'result':v}
        except Exception as ex:reply={'id':d['id'],'error':str(ex)}
        view.CoreWebView2.PostWebMessageAsJson(json.dumps(reply))
    def init(sender,args):
        if args.IsSuccess:view.CoreWebView2.WebMessageReceived+=message
    view.CoreWebView2InitializationCompleted+=init

def main():
    cases=[('zh',1450,880,'setup'),('en',1024,738,'setup')]
    thr=host.Thread(host.ThreadStart(lambda:host.run(prefix='map-print72-',cases=cases,source_factory=make,bind=bind)))
    thr.SetApartmentState(host.ApartmentState.STA);thr.Start();thr.Join(95000)
    print(json.dumps([{k:v for k,v in d.items() if k not in ('controls','windows')}for d in host.results],ensure_ascii=False))
    if len(host.results)!=2 or any('error'in d for d in host.results):sys.exit(1)
    a,b=host.results
    assert a['controls']==b['controls'] and a['windows']==b['windows']
    assert set(map(int,a['windows']))==set(WINDOWS) and sorted(a['controls'])==['642','643']
    doc={k:a[k] for k in ('controls','windows')}
    TARGET.write_text(json.dumps(doc,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(TARGET.name,'OK')
if __name__=='__main__':main()
