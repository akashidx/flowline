"""Run only with --smoke-test --verify7, against the embedded demo in a disposable session."""
import time,json,traceback
from pathlib import Path
def check(window,app,home):
    ev=window.evaluate_js
    run=window.run_js
    app._pref=Path.cwd()/'testprefs.json'
    record=[]
    def test(label,value):
        record.append([label,value])
        Path('desktop7.json').write_text(json.dumps(record,ensure_ascii=False,indent=1),'utf8')
        if not value:raise AssertionError((label,ev("document.body.innerText.slice(-500)"),ev("window.qaErrors")))
    def wait(s,deadline=5):
        for _ in range(int(deadline*20)):
            if ev('!!('+s+')'):return True
            time.sleep(.05)
        return False
    def click(s):
        ev('(()=>{let n=document.querySelector('+json.dumps(s)+');if(!n)throw Error('+json.dumps(s)+'); n.click();return true})()')
    def snap(key):
        if 'no-shots' in __import__('sys').argv:return
        import System
        from System.IO import MemoryStream
        from Microsoft.Web.WebView2.Core import CoreWebView2CapturePreviewImageFormat
        time.sleep(.24)
        form=window.native
        stream=MemoryStream()
        tasks=[]
        def capture():
            tasks.append(form.browser.webview.CoreWebView2.CapturePreviewAsync(CoreWebView2CapturePreviewImageFormat.Png,stream))
        form.Invoke(System.Action(capture))
        task=tasks[0]
        if task.Wait(2400):System.IO.File.WriteAllBytes(str(Path('screen-'+key+'.png').resolve()),stream.ToArray())
        stream.Dispose()
    def start():
        click('#pro7')
        assert wait("$('#f7[open] .f7tile')")
    def close():
        ev("(()=>{for(let d of $$('dialog[open]')){             if(d.oncancel)d.dispatchEvent(new Event('cancel',{cancelable:true}));             if(d.open)d.close();             if(d.id==='advanced7')d.remove()         }return true})()")
        time.sleep(.09)
    def act(k):
        click('#f7 [data-act="'+k+'"]')
    test('SWMM 5.1.010 · Brookside',wait("!!meta?.job && !running && $('#timeSlider')"))
    run("window.qaErrors=[];window.addEventListener('error',e=>qaErrors.push(e.message));window.addEventListener('unhandledrejection',e=>qaErrors.push('Promise '+String(e.reason)))")
    test('Browser viewport',ev("[innerWidth,innerHeight,document.body.scrollWidth]"))
    # An off-desktop WebView renders frames and modal close events even
    # when the shell started in hidden smoke-test mode.
    import System,ctypes
    form=window.native
    def present():
        form.Location=System.Drawing.Point(-15000,0)
        form.Opacity=0.01
        form.Show()
    form.Invoke(System.Action(present))
    snap('01-map')
    expected=ev('source')
    for l in ['zh','en']:
        if ev('lang')!=l:click('#lang')
        start()
        if l=='zh':snap('02-home')
        test(l+' shortcuts',ev("$$('.f7tile').length===12 && !$('.f7msg.problem')"))
        checks=dict(library='.f7item',summary='.f7stats',recent='.f7view > *',defaults='#f7store',prefs='#f7store',overview='.f7overview rect',vertices='#f7add',reverse='#f7change',convert='#f7change',hot='#f7hotrun',copy='#f7clip',units='.f7stats strong',topics='#p7topics')
        for j,(k,sel) in enumerate(checks.items(),3):
            act(k);test(l+' '+k,wait("$('#f7 "+sel+"') && !$('#f7 .problem')",2))
            test(l+' width '+k,ev("$('.f7pane').scrollWidth<=$('.f7pane').clientWidth+2"))
            if l=='zh':snap(f'{j:02}-{k}')
            if k=='library':
                test('All 212 definitions + model sections',ev("$$('.f7item').length===212+Inp.sections.length"))
                test('Find by original command',ev("(()=>{let s=$('#f7search');s.value='MnuReportStatistics';s.oninput();return $$('.f7item').length===1})()"))
            if k=='overview':test('Viewport coordinates',ev("Number($('.f7overview rect').getAttribute('width'))>0"))
        close()
        for j,(k,selector) in enumerate([('properties','#f7from'),('tools','#f7newtool'),('about','.f7card')],27):
            start();act(k)
            test(l+' '+k,wait("$('#f7 "+selector+"') && !$('#f7 .problem')",3))
            if k=='tools':
                click('#f7newtool')
                test(l+' macro editor',ev("$$('#f7 [data-macro]').length==6"))
            if l=='zh':snap(f'{j}-{k}')
            close()
        for j,k in enumerate(['adv:CONTROLS','adv:TREATMENT','adv:AQUIFERS','adv:HYDROGRAPHS','adv:ADJUSTMENTS','cart','adv:REPORT','analytics','plots','combine','print'],16):
            if ev("page")!='map':run("navigate('map')")
            start();act(k)
            test(l+' '+k,wait("document.querySelector('dialog[open]:not(#f7)')",3))
            test(l+' layout '+k,ev("(()=>{let d=$('dialog[open]');return d.innerText.length>12 && d.scrollWidth<=d.clientWidth+3})()"))
            if l=='zh':snap(f'{j:02}-'+k.replace(':','-'))
            close()
        for j,k in enumerate(['channel']+['adv:'+k for k in ev('Flow7.forms') if k not in ('CONTROLS','TREATMENT','AQUIFERS','HYDROGRAPHS','ADJUSTMENTS','REPORT')],30):
            start();act('library')
            key="$('#f7 [data-act="+json.dumps(k)+"]')"
            test(l+' indexed '+k,ev('!!'+key))
            act(k)
            test(l+' '+k,wait("document.querySelector('dialog[open]:not(#f7)')",3))
            if k.startswith('adv:'):test(l+' correct form '+k,ev("$('#advanced7 [data-tab][aria-pressed=true]').dataset.tab==="+json.dumps(k[4:])+""))
            if l=='zh':snap(f'{j:02}-'+k.replace(':','-'))
            close()
        for j,(k,sel) in enumerate([('messages','#f7hits'),('objects','#f7list'),('create','.f7cols'),('status7','.f7stats')],48):
            start();act(k)
            test(l+' direct '+k,wait("$('#f7 "+sel+"')"))
            if k=='messages':
                test('Search all messages',ev("$$('#f7 .f7item').length===114"))
                ev("(()=>{let x=$('#f7search');x.value='ERROR 113';x.oninput()})()")
                test('Find 113',ev("$$('#f7 .f7item').length==1"))
            if l=='zh':snap(f'{j}-{k}')
            close()
        for j,k in enumerate(['arch'],52):
            start();act(k)
            test(l+' '+k,wait("document.querySelector('dialog[open]:not(#f7)')",3))
            if l=='zh':snap(f'{j}-{k}')
            close()
        for j,sub in enumerate(['GENERAL','DATES','STEPS','DYNAMIC','FILES'],53):
            run('Flow7Options.open('+json.dumps(sub)+')')
            test(l+' opt '+sub,wait("$('#opt7[open]') && $('#opt7').innerText.length>90"))
            if l=='zh':snap(f'{j}-opt-{sub}')
            close()
        start();act('mapout')
        test(l+' vector export',wait("$('#dialog[open] #ex7save')"))
        if l=='zh':snap('58-export')
        close()
        click('#rewind7')
        test('rewind',wait('cart.index===0'))
        ev("$('#speed7').value='100';$('#speed7').onchange({target:$('#speed7')})")
        click('#back7')
        test('backwards',wait('cart.index>40',1.5))
        click('#play')
        test(l+' preserved input',expected==ev('source'))
    click('#lang')
    test('runtime JS errors',ev('!qaErrors.length'))
    for route in ['tab:line','tab:scatter','tab:profile','tab:table','tab:report']:
        run('Flow7.go('+json.dumps(route)+')')
        test(route,wait("$('.rs-tabs [aria-pressed=true]')?.dataset.tab==="+json.dumps(route[4:])))
    run("Flow7.go('tab:profile')")
    test('Manual profile',wait("$('.rs-manual7')"))
    click('.rs-manual7')
    click('.rs-append7')
    test('Manual conduit',wait("JSON.parse($('.rs-manual7').dataset.path).length===1 && $('.rs-profile')"))
    run("navigate('map')")
    for k in ['reverse','convert','vertices']:
        start();act(k)
        if k=='vertices':
            click('#f7add');click('#f7write')
            test('Reject incomplete vertex',ev("!!$('#f7 .problem') && !dirty"))
            ev("$$('#f7 [data-drop]').at(-1).click()")
            click('#f7 [data-insert]');click('#f7write')
        else:click('#f7change')
        test('Edited '+k,wait('dirty&&!meta && !$("#f7[open]")'))
        test('No old results after '+k,ev('!runData && !meta'))
        run('historyStep(true)')
        test('Undo '+k,expected==ev('source'))
    start();act('cart')
    test('remove safeguards',wait("!!$('#m7remove7')"))
    click('#m7remove7')
    test('prompt to remove',wait("!!$('#m7erase7')",2))
    click('#m7erase7')
    test('remove selected group',wait("dirty && !model.rows('SUBCATCHMENTS').length"))
    run('historyStep(true)')
    test('Undo group removal',expected==ev('source'))
    ev("window.resBefore7=source;true")
    start();act('objects')
    ev("(()=>{let q=$('#f7search');q.value='JUNCTIONS';q.oninput();$('#f7all').click();$('#f7dropobjects').click()})()")
    test('Protect connected nodes',ev("!!$('#f7 .problem') && !$('#f7confirmObjects') && source===resBefore7"))
    click('#f7none')
    ev("(()=>{let q=$('#f7search');for(let k of ['CONDUITS','SUBCATCHMENTS']){q.value=k;q.oninput();$('#f7all').click()}$('#f7dropobjects').click()})()")
    test('Cross-type confirmation',wait("$('#f7confirmObjects')"))
    click('#f7confirmObjects')
    test('Cross-type removal',wait("!model.rows('CONDUITS').length&&!model.rows('SUBCATCHMENTS').length && page==='audit'"))
    run('historyStep(true)')
    test('Undo across groups',expected==ev('source'))
    run("navigate('map')")
    test('all console checks',ev('!qaErrors.length'))
    click('#run')
    test('SWMM rerun',wait('!!meta && !running && meta.n===47',25))
