"""Exercise menu dispatch in the actual Flowline WebView. Never print, quit, or open a system file picker."""
from pathlib import Path
import json,time,sys
def verify(window,app):
    ev=window.evaluate_js
    def wait(expr,timeout=2):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            if ev('Boolean('+expr+')'):return True
            time.sleep(.035)
        return False
    if not wait('!running && !!meta',15):raise AssertionError('No demo')
    ev('''(()=>{window.routeErrors=[];window.addEventListener("error",e=>routeErrors.push(e.message));window.addEventListener("unhandledrejection",e=>routeErrors.push(String(e.reason)));window.res7source=source;return true})()''')
    import System
    form=window.native
    def present():
        form.Location=System.Drawing.Point(-15000,0)
        form.Opacity=0.01
        form.Show()
    if not form.Visible:form.Invoke(System.Action(present))
    language='en' if '--en7' in sys.argv else 'zh'
    if ev("lang")!=language:
        ev("$('#lang').click()")
        assert wait("lang==="+json.dumps(language))
    first=ev('Flow7Catalog')
    cases=[]
    for i,(group,key,title,cn,route) in enumerate(first,1):
        op,_,arg=route.partition(':')
        entry=dict(n=i,key=key,route=route,lang=language,status='skip')
        cases.append(entry)
        if op=='group':entry['status']='group';continue
        if i in (36,37,40):entry['reason']='在临时副本上测试底图';continue
        if op in ('exit','open','new','as','save','rpt','guide','background','svg','delete','learn'):
            entry['reason']='需要系统交互、教学窗口或单独的文件夹测试';continue
        try:
            ev("""(()=>{routeErrors.length=0;navigate('map');Flow7.open('library');return true})()""")
            if op=='auto' and arg=='on' and not ev('!!Flow7Map.units(model).ratio'):
                entry['reason']='缺少明确地图单位';continue
            button=f"$$('#f7 .f7item')[{i-1}].querySelector('button')"
            if ev(button+'.dataset.act')!=route:raise RuntimeError('Unexpected lookup')
            ev(button+'.click()')
            timeout=2
            if op=='map7':
                expect="page==='map'&&!$('#f7[open]')&&!!$('#network')"
                if i in (26,27,31,32,34,38,39,45,60,61,62,88,134,143,144,148,158,159,165,167,172,175,192):expect+="&&!!$('#m7tabstyle,#m7tabextent,dialog[open]:not(#f7)')"
                if i in (103,104):expect+="&&cart.autoLength==="+('true' if i==103 else 'false')
            elif op=='bar':expect="!$('#f7[open]')"
            elif op=='choice':expect="!!$('#f7 #p7commit')"
            elif op=='editor':expect="!!$('#fe7[open]')"
            elif i==169:expect="!!$('#lidGroup7[open]')"
            elif i==93:expect="!$('#flow7plots[open]')&&!$('#f7[open]')"
            elif i in (95,96,99):expect="!!$('#f7 .f7view input,#f7 .f7view details,#f7 .f7view #p7demo')"
            elif op in ('cart','carttab','opts','channel','arch','mapout','analytics','plots','print','combine','adv'):
                expect="$('dialog[open]:not(#f7)')?.innerText.length>10"
                if op=='adv':expect="$('#advanced7 [data-tab][aria-pressed=true]')?.dataset.tab==="+json.dumps(arg)
            elif op=='tab':expect="$('.rs-tabs [aria-pressed=true]')?.dataset.tab==="+json.dumps(arg.split(':')[0])
            elif op=='data':expect="page==='model' && activeView.section==="+json.dumps(arg)
            elif op=='browser':expect="page==='model' && activeView.section==='*'"
            elif op=='grid':expect="page==='model' && !!$('.ie')"
            elif op=='auto':expect="cart.autoLength==="+('true' if arg=='on' else 'false')
            elif op=='simulate':
                expect="!!meta && !running && page==='map' && !$('#f7[open]')";timeout=25
            elif op in ('layer','map','fit','animation','zoomIn','zoomOut','legend','removebg','pan'):
                expect="page==='map'&&!$('#f7[open]')&&!!$('#network')"
            else:expect="$('#f7[open] .f7view')?.innerText.length>2 && !$('#f7search[placeholder*=LID]') && !$('#f7 .f7msg.problem')"
            if not wait(expect,timeout):raise RuntimeError(str(ev("[$('#f7 .f7msg')?.textContent, page, activeView?.section, routeErrors]"))[:275])
            if op=='grid' and arg=='paste':
                ev("document.querySelector('.ie [data-do=cancel]')?.click()")
            if not ev('source===res7source && !routeErrors.length'):raise AssertionError(str(ev('routeErrors')))
            entry['status']='opened'
        except Exception as ex:entry['status']='failed';entry['reason']=str(ex)[:250]
        finally:
            ev("""(()=>{for(let d of $$('dialog[open]').reverse()){for(let attempt=0;d.open&&d.oncancel&&attempt<3;attempt++)d.dispatchEvent(new Event('cancel',{cancelable:true}));if(d.open)d.close();if(d.id==='advanced7')d.remove()}return true})()""")
            time.sleep(.065)
            Path('routes7.json').write_text(json.dumps(cases,ensure_ascii=False,indent=1),'utf8')
    failed=[r for r in cases if r['status']=='failed']
    if failed:raise AssertionError(failed[:4])

def extra(window,app,home,examples):
    import webview,shutil,threading,types,tempfile
    from PIL import Image
    root=Path(tempfile.mkdtemp(prefix='qaFiles-',dir=Path.cwd()))
    ev=window.evaluate_js
    cases=json.loads(Path('routes7.json').read_text('utf8'))
    def wait(expr,time_limit=4):
        deadline=time.monotonic()+time_limit
        while time.monotonic()<deadline:
            if (expr() if callable(expr) else ev("Boolean("+expr+")")):return
            time.sleep(.05)
        raise AssertionError((str(expr),ev("[page,name,routeErrors,document.body.innerText.slice(-260)]")))
    def act(i):
        ev("""(()=>{routeErrors.length=0;Flow7.open('library');return true})()""")
        button=f"$$('#f7 .f7item')[{i-1}].querySelector('button')"
        assert ev(button+'.dataset.act')==cases[i-1]['route']
        ev(button+'.click()')
    def done(i,msg='真实桌面控件和临时工程，系统文件选择器由固定测试路径替代'):
        assert not ev('routeErrors.length'),ev('routeErrors')
        cases[i-1].update(status='checked',reason=msg)
        Path('routes7.json').write_text(json.dumps(cases,ensure_ascii=False,indent=1),'utf8')
    ev("navigate('map')")
    old_ask=app._ask
    old_api=app._window
    closed=threading.Event()
    guide_windows=[]
    create=webview.create_window
    sample=examples/'Brookside.inp'
    stage=root/'原始 工程.inp';shutil.copyfile(sample,stage)
    def manual(*args,**kwargs):
        kwargs.update(hidden=True)
        w=create(*args,**kwargs);guide_windows.append(w);return w
    try:
        # Protect all file system effects by using the QA directory only.
        target=root/'report.rpt'
        app._ask=lambda *args,**kwargs:target
        act(16);wait(target.exists)
        assert '5.1.010' in target.read_text('utf8',errors='replace');done(16)
        for i in [14,173]:
            if cases[i-1]['route']!='svg':continue
            target=root/f'Map-{i}.svg';act(i);wait(target.exists);assert '<svg' in target.read_text('utf8');done(i)
        target=root/'底图.png';Image.new('RGB',(14,9),'white').save(target)
        act(36);wait("$('#dialog[open] #bg0')")
        ev("$('#ok').click()");wait("!!cart.access7().bg")
        done(36)
        act(40);wait("cart.access7().bg.watermark===true");done(40,'切换底图水印后验证状态')
        act(37);wait("!cart.access7().bg");done(37,'卸载临时底图并验证已移除')
        for i in [30,117]:
            ev("cart.access7().select(cart.access7().base.by.CONDUITS[0],true)")
            act(i);wait("$('#removeModelObject')");ev("$('#ok').click()")
            wait("model.rows('CONDUITS').length===10 && dirty")
            ev("historyStep(true)");wait("source===res7source && !dirty")
            done(i,'删除教学副本的 P1 并撤销，模型文本恢复一致。')
        act(8);wait("model.rows('CONDUITS').length===0 && !switchingModel")
        assert ev("model.rows('OPTIONS').some(r=>r[0]==='FLOW_UNITS'&&r[1]==='LPS')")
        done(8,'新建空白工程，检查流量单位及空管段表。')
        target=stage;act(9);wait("name==='原始 工程.inp' && !switchingModel")
        done(9)
        ev("edit(source+'\\n;QA7\\n',true)");act(11);wait("!dirty && !savingInp")
        assert 'QA7' in stage.read_text('utf8');done(11,'仅保存一次性测试文件，核对磁盘内容。')
        target=root/'副本.inp';act(12);wait(target.exists);wait('!savingInp')
        assert target.read_bytes()==stage.read_bytes();done(12)
        app._window=types.SimpleNamespace(destroy=closed.set)
        ev("window.confirm=()=>true")
        act(21);assert closed.wait(3);done(21,'只核对关闭请求到达窗口边界。真实关闭由测试框架执行，未验证系统关机流程。')
    finally:
        webview.create_window=create
        app._ask=old_ask
        app._window=old_api
