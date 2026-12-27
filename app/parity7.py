"""Behaviour regression in a real Flowline window, using scratch projects and file targets."""
import json,sys,time,tempfile,shutil,hashlib,threading,os,re
from pathlib import Path

def verify(window,app,home,examples):
    import System
    from System.IO import MemoryStream
    from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
    form=window.native
    def present():
        form.Location=System.Drawing.Point(-15000,0);form.Opacity=.01;form.Show()
    if not form.Visible:form.Invoke(System.Action(present))
    root=Path(tempfile.mkdtemp(prefix='test-native-',dir=Path.cwd()))
    app._pref=root/'prefs.json'
    old_ask=app._ask
    target=None;events=[];rounds=[]
    def ask(*a,**kw):
        assert target and target.parent==root
        return target
    ev=window.evaluate_js
    def run(s):
        return ev('(()=>{'+s+';return true})()')
    def wait(s,seconds=4):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            if (s() if callable(s) else ev('!!('+s+')')):return True
            time.sleep(.055)
        raise AssertionError((str(s),ev('[page,$(".f7msg")?.innerText,document.body.innerText.slice(-420),window.parityIssues]')))
    def shot(k):
        if language!='zh' or '--noshots7' in sys.argv:return
        time.sleep(.16);stream=MemoryStream();tasks=[]
        def capture():tasks.append(form.browser.webview.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream))
        form.Invoke(System.Action(capture))
        if tasks[0].Wait(3200):System.IO.File.WriteAllBytes(str(Path('extra-'+k+'.png').resolve()),stream.ToArray())
        stream.Dispose()
    def hit(selector):
        wait('$('+json.dumps(selector)+') && !$('+json.dumps(selector)+').disabled')
        run('$('+json.dumps(selector)+').click()')
    def close():
        run("for(const d of $$('dialog[open]').reverse()){if(d.oncancel)d.dispatchEvent(new Event('cancel',{cancelable:true}));if(d.open)d.close()}")
        time.sleep(.10)
    def check(idx,label,s):
        ok=bool(ev('!!('+s+')') if isinstance(s,str) else s)
        errors=ev('parityIssues')
        events.append(dict(ids=idx if isinstance(idx,list) else [idx],lang=language,behavior=label,passed=ok and not errors,errors=errors))
        Path('behaviors7.json').write_text(json.dumps(events,indent=1,ensure_ascii=False),'utf8')
        if not ok or errors:raise AssertionError((label,s,errors))
    def menu(i):
        wait("!$('dialog[open]')&&!running")
        run("Flow7.open('library')")
        hit('#f7 .f7items > .f7item:nth-child('+str(i)+') button')
    def file(s):
        nonlocal target
        target=root/(language+'-'+s)
    def stored():
        wait(lambda:target.is_file() and target.stat().st_size>0,15)
        time.sleep(.19)
        return target.read_bytes()
    def revert():
        wait("dirty && !meta && !$('dialog[open]')")
        run('historyStep(true)');wait('source===p7source&&!dirty')
    def input7(sel,val):
        run('const b=$('+json.dumps(sel)+');if(!b)throw Error('+json.dumps(sel)+');b.value='+json.dumps(val)+';b.dispatchEvent(new Event("input",{bubbles:true}));b.dispatchEvent(new Event("change",{bubbles:true}))')
    def rerun():
        menu(73);wait("meta?.n===47&&!running&&!!meta.job",25)
    wait("meta?.n===47&&!running")
    run("""window.parityIssues=[];window.p7source=source;window.addEventListener('error',e=>parityIssues.push(e.message));window.addEventListener('unhandledrejection',e=>parityIssues.push(String(e.reason)))""")
    app._ask=ask
    try:
        for language in ['zh','en']:
            if ev('lang')!=language:hit('#lang')
            if not ev('!!meta'):rerun()
            check(73,'Brookside 12 catchments, 11 pipes, 47 report periods',"meta.ids.link.length===11&&meta.ids.sub.length===12&&meta.n===47")
            hit('#commands7');wait("$$('#f7 [data-menu]').length===8")
            k=0
            for j in range(8):
                run("$$('#f7 [data-menu]')["+str(j)+"].click()")
                k+=ev("$$('#f7 .p7commands button').length")
            check(171,'8 menu headings and full set of executable items',k==ev("Flow7Catalog.filter(x=>x[0]==='main'&&x[4]!=='group').length"))
            shot('menus');close()
            for i in [64,65,66]:
                k=['showStandard','showMap','showObjects'][i-64]
                for _ in range(2):
                    old=ev("Flow7.config()."+k);menu(i);wait("!$('#f7[open]')")
                    check(i,'toolbar toggled and persisted',ev("Flow7.config()."+k)!=old and json.loads((root/'flowline7-ui.json').read_text())[k]!=old)
            menu(87)
            hit('[data-p7=blink]');hit('[data-p7=backup]');hit('[data-p7=tabs]')
            input7('[data-p7=d_node_0]','6');input7('[data-p7=theme]','marine');hit('#f7store')
            wait("Pro7.digits('node',0)===6&&document.body.dataset.theme7==='marine'&&!$('.f7main').inert")
            check([87,181],'theme, backup and result precision', "Pro7.config().backup&&Pro7.config().tabs&&Pro7.config().blink")
            shot('preferences');close()
            for i in [95,96,97,98,99,100,138,196]:
                menu(i)
                if i==95:
                    input7('#p7topics','Aquifer')
                    check(i,'topic search and editor link',"$$('#p7matches .f7item').length===1 && !!$('#p7matches [data-act]')")
                if i==96:
                    hit('.p7group summary')
                    check(i,'expand instructions and linked action',"$('.p7group').open&&!!$('.p7group [data-act]')")
                if i==97:
                    input7('#p7measure','1');input7('#p7base','5');input7('#p7number','1')
                    check(i,'ft to metres',"$$('.f7stats strong')[2].innerText==='0.3048'")
                    run("$('#p7number').dispatchEvent(new KeyboardEvent('keydown',{key:'PageUp'}))")
                    check(211,'step up by ten ticks',"$('#p7number').valueAsNumber===2")
                    input7('#p7measure','9');input7('#p7base','1');input7('#p7number','32')
                    check(i,'Fahrenheit to Celsius',"$$('.f7stats strong')[0].innerText==='0'")
                if i==98:
                    input7('#f7search','ERROR 205');check(i,'error filter',"$$('.f7item').length===1")
                if i==99:check(i,'nine linked exercises',"$$('.f7view .f7card').length===9 && !!$('#p7demo')")
                if i in [100,138]:check(i,'version & engine in about',"$('.f7view').innerText.includes('5.1.010')")
                if i==196:
                    check(i,'runoff and hydraulic balances read from RPT', "Flow7.balances7(runData.report).filter(o=>o.values.length).length>=2 && $$('#balance7 strong').length===5")
                    check(i,'report counts', "$('.f7stats strong').innerText==='47'&&$('.f7view pre').innerText.includes('5.1.010')")
                if i in (100,138):
                    hit('[data-info72="1"]')
                    check(i,'Disclaimer, publisher and postal code', "!$('#info72-1').hidden && $('#info72-0').hidden && $('.f7view').innerText.includes('Cincinnati, Ohio 45268')")
                    if i==100:hit('[data-info72="0"]')
                    check(i,'selected tab is visible', "!$('#info72-"+str(int(i==138))+"').hidden")
                shot('help'+str(i))
                if i in (100,138,196):
                    hit('#run72ok' if i==196 else '#info72ok')
                    check(i,'explicit OK returns to workspace',"!$('#f7[open]')")
                close()
            for i in [68,190]:
                menu(i)
                check(i,'12 nodes, 11 links, Horton and DYNWAVE', "['12','11','HORTON','DYNWAVE'].every(k=>$$('.f7stats strong').some(e=>e.innerText===k))")
                check(i,'twelve subcatchments; one series counted by ID', "$$('.f7cols')[0].innerText.includes('12')&&model.rows('TIMESERIES').length===13")
                close()
            for i in [69,189]:
                menu(i);hit('.ie [data-section=TIMESERIES]')
                wait("activeView.section==='TIMESERIES'")
                check(i,'data category displays the sample 08:00 / 08:10 values', "$('.ie [data-r=\"0\"][data-c=\"3\"]').value==='4'&&$('.ie [data-r=\"1\"][data-c=\"3\"]').value==='9'")
            run("navigate('map')")
            menu(152);hit('#p7apply');input7('[data-p7=prefixRAINGAGES]','RefRG');hit('#f7store')
            wait("!$('.f7main').inert");close();menu(70)
            check([70,152],'reopened project ID prefix', "$('[data-p7=prefixRAINGAGES]').value==='RefRG'&&!$('#p7global').checked")
            hit('#p7apply');input7('[data-p7=prefixRAINGAGES]','RG');hit('#f7store')
            wait("!$('.f7main').inert");close()
            menu(95);hit('#f7 [data-act=helpIndex]')
            check(95,'304 topic directory with local navigation',"$$('#h7items details').length===304&&Flow7HelpIndex.every(r=>!!HelpDesk7.entry(r[0])[0])")
            input7('#h7query','Aquifer');hit('#h7items summary')
            check(95,'aquifer topic and editor',"$$('#h7items details').length===2&&$('#h7items details[open] button').dataset.act==='adv:AQUIFERS'")
            shot('directory')
            run("document.dispatchEvent(new KeyboardEvent('keydown',{key:'F1',bubbles:true,cancelable:true}))");wait("$('#h7context[open]')")
            hit('#h7context .go');check(95,'F1 help preserves current topic and search',"$('#h7query').value==='Aquifer'&&!!$('#h7items details[open]')")
            run("Flow7.go('tables:196')");wait("$('.ht7find input')")
            input7('.ht7find input','#79')
            check(97,'arch table #79',"$('.f7view').innerText.includes('2845')&&$('.f7view').innerText.includes('4039')")
            shot('reference');close()
            if ev("!!window.Lesson71"):
                menu(99);hit('.f7view [data-act=lesson71]');wait("$('.f7view').innerText.length>80")
                check(99,'workshop loaded in the desktop window',"!$('.f7msg.problem')&&!!$('.f7view button')");shot('course');close()
            menu(196);file('Saved.flrun');previous_job=ev('meta.job')
            hit('[data-act=saveResults]');wait(lambda:target.is_file() and target.stat().st_size>0);wait("!$('.f7main').inert")
            check([196,87],'saved OUT, RPT and model-bound index',target.with_suffix('.out').read_bytes()==Path(app._out.path).read_bytes() and target.with_suffix('.rpt').is_file())
            hit('[data-act=loadResults]');wait("!!runData.restored&&!!meta.job&&!$('.f7main').inert")
            check([196,87],'reload paired results without a rerun',previous_job!=ev('meta.job') and ev("meta.n===47"))
            cached=app._out
            try:app._call('pro7',{'op':'loadResults','text':ev('source')+';changed'})
            except ValueError:pass
            else:raise AssertionError('mismatch accepted')
            check(196,'mismatched input rejected, previous job preserved',cached is app._out);close()
            # Exercise the live progress form against the real pinned solver.
            # Hourly reports keep disk usage low even if the stop is delayed.
            extended=re.sub(r'(?m)^END_DATE\s+\S+', 'END_DATE 07/16/2026',ev('p7source'))
            extended=re.sub(r'(?m)^REPORT_STEP\s+\S+', 'REPORT_STEP 01:00:00',extended)
            run("applyData({name:'Progress.inp',path:'',text:"+json.dumps(extended)+"})")
            menu(73);wait(lambda:app._proc is not None and app._proc.poll() is None,8)
            worker=app._proc
            hit('#mini7');check([196,73],'minimized while running',"running&&$('#runProgress7').classList.contains('mini')")
            hit('#mini7');check(196,'expand progress',"running&&!$('#runProgress7').classList.contains('mini')")
            hit('#stop7');wait('!running&&!meta&&!runData&&!$("#runProgress7")',12)
            check(196,'cancel reached the solver; no stale results',worker.poll() is not None and app._cancel and app._out is None)
            run("applyData({name:'Brookside.inp',path:'',text:p7source})");rerun()
            check(73,'solver usable after cancellation',"meta.n===47")
            for i in [68,190]:
                menu(i);check(i,'network inventory and area', "!!$('.f7stats')&&$$('.f7stats strong')[2].innerText==='11'&&$('.f7stats strong').innerText.includes('ha')")
                hit('.f7view [data-act="data:JUNCTIONS"]');wait("page==='model'&&activeView.section==='JUNCTIONS'")
                run("navigate('map')")
            for i in [69,189]:
                menu(i);check(i,'full input contains coordinates and time series',"page==='model'&&activeView.section==='*'&&Array.from(document.querySelectorAll('textarea')).some(b=>b.value.includes('[COORDINATES]')&&b.value.includes('[TIMESERIES]'))");run("navigate('map')")
            for i,ext in [(14,'map'),(173,'svg'),(14,'dxf'),(173,'emf'),(173,'png')]:
                file('Map.'+ext);menu(i)
                hit('[data-fmt="'+ext+'"]')
                wait("!$('#ex7save').disabled",12);hit('#ex7save');buf=stored()
                check(i,'map export '+ext,len(buf)>120 and {'map':b'[COORDINATES]' in buf,'dxf':b'ENTITIES' in buf,'svg':b'<svg' in buf,'png':buf[:4]==b'\x89PNG','emf':buf[40:44]==b' EMF'}[ext])
                hit('#ex7close')
            for i,ext in [(23,'png'),(150,'bmp'),(23,'emf'),(150,'svg')]:
                file('Copy.'+ext);menu(i);input7('#p7format',ext);hit('#f7text');buf=stored()
                wait("!$('.f7main').inert")
                check(i,'copy active view '+ext,len(buf)>128 and {'bmp':buf[:2]==b'BM','svg':b'<svg' in buf,'png':buf[:4]==b'\x89PNG','emf':buf[40:44]==b' EMF'}[ext])
                close()
            copies=[]
            file("copy72.inp");menu(23)
            hit("input[name=copy72][value=file]");hit("#copy72no")
            check([23,150],"cancel does not write a file",not target.exists())
            menu(150);run("let s=$('#p7dest');s.value=[...s.options].find(o=>o.text==='INP').value;s.onchange()")
            hit("input[name=copy72][value=file]");hit("#copy72yes");content=stored().decode('utf-8-sig')
            check([23,150],"File via OK exports full INP",content.split()==ev('source').split())
            wait("!$('#f7[open]')")
            def receive(kind,value):
                if kind=='emf':copies.append(('emf',value[40:44]==b' EMF'))
                elif kind=='Bitmap':copies.append(('Bitmap',value.Width>0 and value.Height>0))
                else:copies.append((kind,'中文' in str(value)))
            app._clipboardTest7=receive
            try:
                for ext in ['png','bmp','emf']:
                    menu(150);input7('#p7format',ext);hit('#f7clip');wait("!$('.f7main').inert")
                    check([23,150],ext+' native clipboard object',copies[-1]==('emf' if ext=='emf' else 'Bitmap',True));close()
                run("api('pro7',{op:'copyText',value:'中文 123'})")
                wait(lambda:len(copies)==4)
                check([1,2,23],'Unicode clipboard object',copies[-1]==('UnicodeText',True))
            finally:del app._clipboardTest7
            for i in [18,19,20,178,182,188]:
                menu(i);wait("!!$('#fp7save,#fp7ok')&&!$('#fp7save,#fp7ok').disabled",10)
                input7('#fp7header','流域 7 '+language)
                hit('#fp7grid')
                wait("!$('#fp7save,#fp7ok').disabled&&!!$('#fp7paperView.guides')",10)
                check(i,'preview guides, custom header and enabled action',"!$('#fp7printer,#fp7ok').disabled&&$('#fp7header').value.includes('7')")
                if i in (18,178):
                    hit('#fp7devices');wait("!$('#fp7device').hidden",10)
                    check(i,'printer list on demand, no print command',"$('#fp7device').value===''&&$('#fp7device').options.length>=1")
                    if ev("Array.from($('#fp7device').options).some(x=>x.value==='Microsoft Print to PDF')"):
                        input7('#fp7device','Microsoft Print to PDF')
                        wait("$('#fp7deviceHelp').textContent.includes('A4')",8)
                        check(i,'A4, A3, Letter and Legal supported by local PDF printer',"['A3','A4','Letter','Legal'].every(x=>$('#fp7deviceHelp').textContent.includes(x))")
                        shot('printerSetup')
                        input7('#fp7device','')
                        check(i,'clear printer choice, keep current page',"$('#fp7device').value===''&&$('#fp7header').value.includes('7')&&!$('#fp7save,#fp7ok').disabled")
                if i in (19,182):
                    file('Preview'+str(i)+'.pdf');hit('#fp7save');buf=stored()
                    check(i,'PDF bytes',buf.startswith(b'%PDF-') and b'%%EOF' in buf)
                hit('#fp7close')
            menu(15)
            for n in [1,12,47]:
                file('Time'+str(n)+'.hsf');input7('#p7frame',str(n));hit('#p7hot')
                buf=stored();wait("!$('.f7main').inert")
                check(15,'hot start report period '+str(n),len(buf)==359 and buf.startswith(b'SWMM5-HOTSTART2'))
            shot('hot');close()
            menu(17)
            for side,q in [('A',2),('B',3)]:
                file('part'+side+'.dat')
                target.write_text('SWMM5 Interface File\nTest\n300\n1\nFLOW LPS\n1\nJ1\nNode Year Mon Day Hr Min Sec FLOW\nJ1 2024 03 01 00 00 00 '+str(q)+'\nJ1 2024 03 01 00 05 00 '+str(2*q)+'\n','utf8')
                hit('#combine7 [data-pick='+side+']')
                wait(lambda:bool(getattr(app,'_combine7',None)) and side in app._combine7[1]);time.sleep(.15)
            if ev("!$('#combine7 .c7-ack').hidden"):hit('#combine7 .c7-ack input')
            file('combined.dat');hit('#combine7 [data-save]')
            combined=stored().decode('utf8')
            check([17,153],'routing interface 2 + 3 and 4 + 6', [float(s.split()[-1]) for s in combined.splitlines() if s.strip().startswith('J1 ')][-2:]==[5,10])
            hit('#combine7 [data-close]');time.sleep(.12)
            menu(89);wait("$('#f7newtool')");hit('#f7newtool');hit('[data-macro="$RPTFILE"]')
            hit('#tw7');hit('#tr7')
            check([89,206,207],'tool editor, macro insertion & wait/review flags',"$('#ta7').value.includes('$RPTFILE')&&$('#tw7').checked&&$('#tr7').checked")
            hit('#tx7');check(206,'cancel tool addition leaves no record',"!$('#ta7')&&!$('[data-tool]')");close()
            from types import SimpleNamespace
            unitexe=Path(__file__).parent/'engine/swmm5.exe'
            assert hashlib.sha256(unitexe.read_bytes()).hexdigest()=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
            original=app._window
            def select_app(*args):
                assert args[0]=='exe'
                return unitexe
            def confirm(title,message):
                return str(unitexe) in message and '$INPFILE' in message and 'followup.rpt' in message
            try:
                app._window=SimpleNamespace(create_confirmation_dialog=confirm,create_file_dialog=lambda *a:[str(root)])
                app._ask=select_app
                menu(207);hit('#f7newtool');hit('[data-browse=program]');wait("$('#tprogram7').value.endsWith('swmm5.exe')&&!$('.f7main').inert")
                hit('[data-browse=directory]');wait("!$('.f7main').inert&&!!$('#tdirectory7').value")
                check(207,'work folder selection',ev("$('#tdirectory7').value")==str(root))
                hit('[data-foldermacro="$SWMMDIR"]');check(207,'working directory engine macro',"$('#tdirectory7').value==='$SWMMDIR'")
                hit('[data-foldermacro="$PROJDIR"]');check(207,'working directory project macro',"$('#tdirectory7').value==='$PROJDIR'")
                input7('#tn7','SWMM-'+language);input7('#ta7','$INPFILE\nfollowup.rpt\nfollowup.out');hit('#tw7');hit('#tok7')
                wait("!$('.f7main').inert&&!!$('#f7tools [data-op=run]')")
                hit('#f7tools [data-op=edit]');input7('#tn7','Checked-'+language);hit('#tok7')
                wait("!$('.f7main').inert&&!!$('#f7tools [data-op=run]')")
                check(206,'edit and retain selected exe',"$('#f7tools').innerText.includes('Checked-')")
                hit('#f7tools [data-op=run]');wait("!$('.f7main').inert&&$('.f7msg').innerText.includes('Exit 0')",14)
                folder=app._bridge7.current['path'].parent
                check([89,206,207],'registered verified solver, resolved input macro, exit 0, byte-exact OUT', (folder/'followup.out').read_bytes()==Path(app._out.path).read_bytes())
                hit('#f7tools [data-op=delete]');wait("!$('.f7main').inert&&!$('#f7tools [data-op=delete]')");close()
            finally:
                app._window=original;app._ask=ask
            menu(70);input7('[data-p7=prefixCONDUITS]','Main');input7('[data-p7=increment]','5')
            input7('[data-p7=roughness]','0.017');hit('#p7apply');hit('#f7store');wait("Pro7.project().increment==='5'&&!$('.f7main').inert")
            check([70,152],'project scope ID prefix/step and Manning n',"Pro7.newId('CONDUITS',[])==='Main5'&&+Pro7.newRow('CONDUITS',['a','b',1,.01])[3]===.017&&source===p7source")
            close()
            for i in range(105,111):
                unit='CFS GPM MGD CMS LPS MLD'.split()[i-105]
                menu(i);hit('#p7commit');wait("!$('dialog[open]')")
                check(i,'unit '+unit,ev("model.rows('OPTIONS').find(r=>r[0]==='FLOW_UNITS')[1]")==unit)
                if unit!='LPS':revert()
            menu(112);shot('offset');hit('#p7commit')
            check(112,'convert both ends to absolute elevations', "model.rows('CONDUITS').every(r=>[1,2].every(j=>Math.abs(+r[j+4]-Number([...model.rows('JUNCTIONS'),...model.rows('OUTFALLS')].find(n=>n[0]===r[j])[1]))<1e-7))")
            menu(111);hit('#p7commit')
            check(111,'round trip elevations to depths',"model.rows('CONDUITS').every(r=>+r[5]===0&&+r[6]===0)")
            run('historyStep(true)');revert()
            for i in [28,29,121,154,191]:
                menu(i);input7('#f7search','J3')
                check(i,'search by model identifier',"$$('#f7list .f7item').length===1")
                hit('[data-locate="0"]')
                check(i,'bind selected object to property fields',"cart.access7().sel.id==='J3'&&!!$('#applyProps')")
                if i in [29,121,191]:
                    input7('[data-edit=JUNCTIONS][data-idx="2"]','9.123');hit('#applyProps')
                    check(i,'change max depth and undo',"model.rows('JUNCTIONS').find(r=>r[0]==='J3')[2]==='9.123'")
                    revert()
            for i,x in [(115,'S1'),(116,'S2')]:
                run("const a=cart.access7();a.select(a.base.by.SUBCATCHMENTS.find(o=>o.id==="+json.dumps(x)+"),true)")
                menu(i)
                if i==115:check(i,'copy selected object to private clipboard',"!$('#f7[open]')")
                else:
                    check(i,'clipboard offered for second object',"$('#f7from').value==='-1'&&!!$('#f7paste')");shot('properties');hit('#f7paste')
                    check(i,'transfer properties, preserve identity & outlet',"model.rows('SUBCATCHMENTS')[1][0]==='S2'&&model.rows('SUBCATCHMENTS')[1][2]==='J1'&&+model.rows('SUBCATCHMENTS')[1][4]===25");revert()
            run("const a=cart.access7();a.select(a.base.by.CONDUITS[0],true);window.p7link=model.rows('CONDUITS')[0]")
            menu(118);hit('#f7change');check(118,'swap endpoints',"model.rows('CONDUITS')[0][1]===p7link[2]&&model.rows('CONDUITS')[0][2]===p7link[1]");revert()
            run("const a=cart.access7();a.select(a.base.by.CONDUITS[0],true)")
            check(119,'preserve description, inline note and other records',"""(()=>{let m=Inp.parse('[CONDUITS]\\n;;Cols\\n;桥下\\nP1 A B ;local\\n;keep\\nP2 B C\\n');m.moveRow('CONDUITS',m.rows('CONDUITS')[0],'ORIFICES',['P1','A','B']);return m.text()==='[CONDUITS]\\n;;Cols\\n;keep\\nP2 B C\\n\\n[ORIFICES]\\n;桥下\\nP1\\tA\\tB ;local\\n'})()""")
            menu(119);input7('#f7target','ORIFICES');hit('#f7change');check(119,'convert to orifice, keep ID', "model.rows('ORIFICES')[0][0]===p7link[0]&&model.rows('CONDUITS').length===10");revert()
            menu(72);hit('[data-act="draw:JUNCTIONS"]');check(72,'select junction drawing mode',"$('#tool-JUNCTIONS').classList.contains('active')")
            run("cart.tool('select')")
            file('case.inp');shutil.copyfile(examples/'Brookside.inp',target);menu(9);wait('!switchingModel&&!!file')
            check([9,87],'.bak preserves input on open',target.with_suffix('.bak').read_bytes()==target.read_bytes())
            menu(10);wait("!!$('#f7 [data-recent]')");hit('[data-recent="0"]');wait("!switchingModel&&!!file")
            check(10,'reopen from recents',ev('name')==target.name)
            run("edit(source+'\\n; native-test\\n',true)");menu(11);wait('!savingInp&&!dirty')
            check(11,'save with tab-delimited data',b'FLOW_UNITS\tLPS' in target.read_bytes())
            menu(181);hit('#f7reset');hit('#f7store');wait("!Pro7.config().backup&&!$('.f7main').inert");close()
            probe='\n[TRANSECTS]\nNC 0.02 0.02 0.01\nX1 River 5 1 3 0 0 1 1 0\nGR 5 0 4 1 0 2 4 3 5 4\n[CURVES]\nLift PUMP3 0 5\nLift 1 3\nLift 2 1\nPipe SHAPE 0 0.5\nPipe 1 1\nPond STORAGE 0 0\nPond 1 10\nPond 2 40\n'
            run("applyData({name:'Viewers.inp',path:'',text:p7source+"+json.dumps(probe)+"})")
            wait("!meta&&!dirty&&model.rows('TRANSECTS').length===3")
            captured=[]
            def receive_view(kind,val):
                captured.append((kind,(val.Width,val.Height) if kind=='Bitmap' else str(val)))
            app._clipboardTest7=receive_view
            try:
                for ix,item in enumerate(['Storm','River','Lift','Pipe','Pond']):
                    number=183 if not ix else 203
                    menu(number)
                    if ix:
                        k=int(ix==1)
                        if ix==1:shot('inputPlot')
                        sel=f'#f7 [data-pick="{k}"]'
                        wait('$('+json.dumps(sel)+')?.options.length>0')
                        run('const t=$('+json.dumps(sel)+');t.selectedIndex=Array.from(t.options).findIndex(o=>o.text==='+json.dumps(item)+')')
                        hit(f'#f7 [data-input-plot="{k}"]')
                    channel=ix==1
                    wait("$('.ch7extra[open] svg')" if channel else "$('.fe-zoom[open] svg')")
                    shot('view-'+item)
                    hit('.ch7extra [data-ch-figure]' if channel else '.fe-zoom [data-act=figure]')
                    wait("$('#f7preview #f7paper image')",10)
                    check(number,item+' printable input graphic before simulation',ev("$('#f7preview header').innerText").find(item)>=0)
                    count=len(captured);hit('#f7preview [data-image]');wait(lambda:len(captured)>count)
                    wait("$('#f7preview section').innerText.match(/复制|copied/)")
                    check(number,item+' graphic to .NET data object',captured[-1][0]=='Bitmap' and min(captured[-1][1])>250)
                    hit('#f7preview [data-text]');wait(lambda:len(captured)>count+1)
                    wait("$('#f7preview section').innerText.match(/复制数据|Data copied/)")
                    check(number,item+' input table original values',captured[-1][0]=='UnicodeText' and ['08:10','1\t4','0\t5','0\t0.5','2\t40'][ix] in captured[-1][1])
                    file('viewer-'+item+'.pdf');hit('#f7preview [data-save]');pdf=stored()
                    check(number,item+' real PDF',pdf.startswith(b'%PDF') and len(pdf)>1000)
                    hit('#f7preview [data-close]');wait("!$('#f7preview')")
                    hit('.ch7extra [data-exit]' if channel else '.fe-zoom [data-act=return]')
                    hit('#ch7cancel' if channel else '#fe7 [data-act=close]')
                    wait("!$('dialog[open]')")
                    check(number,item+' no model change',"!dirty&&source===p7source+"+json.dumps(probe))
            finally:del app._clipboardTest7
            run("applyData({name:'Brookside.inp',path:'',text:p7source})");rerun()
    finally:
        app._ask=old_ask
