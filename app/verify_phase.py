"""Private desktop acceptance using the included exercise only."""
from pathlib import Path
import hashlib,json,tempfile,time,types

def check(window,app,home):
    root=Path(tempfile.mkdtemp(dir=Path.cwd(),prefix='phase-'))
    ev=window.evaluate_js
    app._wd=root
    app._pref=root/'demo_settings.json'
    app._window=types.SimpleNamespace(create_file_dialog=lambda *args,**kw:[str(root)])
    def wait(expr,limit=20):
        deadline=time.monotonic()+limit
        while time.monotonic()<deadline:
            if ev(expr):return
            time.sleep(.14)
        raise AssertionError((expr,ev('document.body.innerText.slice(-580)')))
    def click(id):
        window.run_js("document.getElementById("+json.dumps(id)+").click()")
    wait("!running && !!meta?.job")
    if ev('lang')=='en':click('lang')
    wait("lang==='zh'")
    window.run_js('example(2);void 0')
    wait("name==='RainGarden.inp'&&!meta&&!running")
    original=ev('source')
    click('run')
    wait('!running && !!meta?.job')
    job=ev('meta.job')
    click('nav-atlas')
    wait("!!document.querySelector('#axpreview') && !document.querySelector('#axpaint')?.disabled")
    click('axpaint')
    wait("!!document.querySelector('#paintDemo')")
    window.run_js("document.querySelector('#pfstrength').value='60'")
    click('paintDemo')
    wait("!!document.querySelector('#phaseStart')")
    click('pfpin');click('phaseStart')
    wait("document.querySelectorAll('.phase-grid tbody tr').length===6")
    def setvalue(key,v):
        window.run_js("(()=>{const el=document.getElementById('phase"+key+"');el.value='"+v+"';el.dispatchEvent(new Event('input'))})()")
    setvalue('Cap','4300');setvalue('Aim','3')
    window.run_js("document.querySelector('[data-share=\"50\"] button').click()")
    setvalue('Vol','2')
    wait("document.querySelector('#phasePick').disabled && guideForTask().figure==='readphnonet75'")
    setvalue('Vol','')
    wait("!document.querySelector('#phasePick').disabled && guideForTask().figure==='readphgoalt75'")
    click('phaseSave')
    wait("document.querySelector('#phaseStatus')?.textContent.includes(' 项')&&!document.querySelector('.phase-study').inert",60)
    out,=root.glob('Flowline_Phases_*')
    proof=json.loads((out/'Phases.json').read_bytes())
    assert proof['selected']==50 and proof['runs']==6
    assert [s['screen']for s in proof['rows']]==['base','peak','least','area','area','area']
    assert all(hashlib.sha256((out/f).read_bytes()).hexdigest()==h for f,h in proof['files'].items())
    click('phasePick')
    wait("guideForTask().figure==='readphpreviewt75'&&!document.querySelector('#pfpin')?.checked")
    assert ev('source')==original and ev('meta.job')==job
    click('pvsample')
    wait("document.querySelector('.pv-dialog')?.innerText.includes('4,152')")
    click('pvt-done');wait("!document.querySelector('.pv-dialog')&&!document.querySelector('#dialog').inert")
    click('ok');wait('dirty&&!meta')
    assert ev('source')==(out/'Selected.inp').read_text('utf8')
    click('run');wait("!running&&!!meta?.job")
    peak=max(app._out.series('sys','System',4))
    assert peak==3144.9033203125==proof['rows'][2]['peak']
    (root/'native.json').write_text(json.dumps(dict(peak=peak,selected=50,runs=6,files=len(proof['files']),
        folder=out.name,original=job,changed=ev('meta.job'))),'utf8')
