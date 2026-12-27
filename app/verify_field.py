"""Run the field workflows in a hidden, local verification session only."""
import hashlib, json, tempfile, time, types
from pathlib import Path

def check(window,app,home):
    root=Path(tempfile.mkdtemp(dir=Path.cwd(),prefix='field-'))
    ev=window.evaluate_js
    app._wd=root;app._pref=root/'scratch.json'
    import sys
    models='--verify-yard-models' in sys.argv
    if models:assert app._blender and app._skp
    else:app._blender=app._skp=None
    app._window=types.SimpleNamespace(create_file_dialog=lambda *args,**kw:[str(root)])
    app._ask=lambda ext,*args,**kw:root/'复算.inp' if ext=='inp' else None
    def wait(code,limit=25):
        stop=time.monotonic()+limit
        while time.monotonic()<stop:
            if ev(code):return
            time.sleep(.12)
        raise AssertionError((code,ev('document.body.innerText.slice(-460)')))
    def click(selector):
        window.run_js('document.querySelector('+json.dumps(selector)+').click()')
    wait("!running && !!meta?.job")
    if ev('lang')=='en':click('#lang')
    wait("lang==='zh'")
    initial=ev('source')
    original=ev('[page,file,dirty,undo.length,redo.length,lang,meta.job]')
    click('#learn65')
    wait("document.querySelector('#flLearn[open] .lc-quiz')!==null")
    lecture=ev('[FLLessons.length,FLPractices.length,FLLabs.definitions.length,FLTasks.length]')
    assert lecture==[9,12,3,21],lecture
    click('#flLearn .lc-row[data-key="0"]')
    click('.lc-quiz button[data-key="2"]')
    wait("!!document.querySelector('.lc-quiz .is-wrong')")
    click('.lc-quiz button[data-key="1"]')
    wait("!!document.querySelector('.lc-quiz .is-right')")
    click('#flLearn [data-learn="goto"]')
    wait("!!document.getElementById('lab-A')")
    assert ev("document.querySelector('.lc-nums strong').textContent")=='30 m³'
    window.run_js("{const s=document.getElementById('lab-T');s.value=30;s.dispatchEvent(new Event('input',{bubbles:true}))}")
    assert ev("document.querySelector('.lc-nums div:nth-child(2) strong').textContent")=='60 mm/h'
    click('#flLearn nav [data-key="2"]')
    window.run_js("{const s=document.getElementById('lcOther');s.value='garden';s.dispatchEvent(new Event('change',{bubbles:true}))}")
    wait("document.querySelectorAll('.lc-open svg').length===2")
    click('#flLearn .lc-open')
    click('.lc-detail button')
    click('#flLearn [data-learn="lang"]')
    assert ev("document.querySelector('#flLearn h2').textContent")=='Bioretention cell'
    click('#flLearn nav [data-key="3"]')
    click('#flLearn .lc-row[data-key="11"]')
    for step,valid,measure in [(1,1,'0.000 m'),(2,0,'54.483 m'),(3,0,'58.573 m'),(4,1,'56.415 m'),(5,1,'59.752 m')]:
        click(f'#flLearn [data-learn=relay][data-key="{step}"]')
        assert measure in ev("document.querySelector('.lc-relayData').innerText")
        click(f'#flLearn [data-learn=judge][data-key="{valid}"]')
        assert 'Correct' in ev("document.querySelector('.lc-relayAsk [role=status]').textContent")
    click('#flLearn [data-learn=goto][data-tab="3"]')
    for step,valid,measure in [(0,0,'3262.117'),(2,1,'3222.759'),(3,1,'3222.691'),(5,1,'3264.961')]:
        click(f'#flLearn [data-learn=case68][data-key="{step}"]')
        assert measure in ev("document.querySelector('.lc-inflow .lc-relayData').innerText")
        click(f'#flLearn [data-learn=judge68][data-key="{valid}"]')
        assert 'Correct' in ev("document.querySelector('.lc-inflow .lc-relayAsk [role=status]').textContent")
    click('#flLearn [data-learn=terrain69]')
    wait("!!document.querySelector('.rg-class .rg-detail[open]')")
    click('[data-lesson="2"]')
    click('[data-answer="0"]')
    assert 'Correct' in ev("document.getElementById('rgReason').innerText")
    click('.rg-class [data-exit]')
    click('#flLearn [data-learn=section70]')
    wait("!!document.querySelector('#section70[open]')")
    click('[data-sc=metric][data-v="2"]')
    for i in (1,4,7):
        click(f'[data-sc=cell][data-v="{i}"]')
        assert '86.484' in ev("document.getElementById('scRead').innerText")
    click('[data-sc=answer][data-v="1"]')
    assert 'Correct' in ev("document.getElementById('scAnswer').innerText")
    click('[data-sc=close]')
    wait("!document.querySelector('#section70')")
    click('#flLearn [data-learn=folio71]')
    wait("document.querySelector('#folio71[open] img')?.naturalWidth>0")
    assert not ev("document.querySelector('#folio71 [data-folio=save]').offsetWidth")
    for i,k in enumerate([0,1,0,1,1,0]):
        click(f'[data-folio="{i+1}"]')
        click(f'#flQuiz [data-response="{k}"]')
    assert '28.7' in ev("document.querySelector('#flQuiz .fl-sum').textContent")
    click('[data-folio=back]')
    wait("!document.querySelector('#folio71')")
    assert ev('source')==initial
    click('#flLearn .lc-row[data-key="8"]')
    click('[data-learn=peak72]')
    wait("document.querySelectorAll('#pkGraph circle').length===4")
    click('[data-pk=report]')
    assert ev("document.querySelectorAll('#pkGraph circle').length")==244
    assert '148.684' in ev("document.querySelector('#pkFacts').innerText")
    click('[data-pk=exit]')
    wait("!document.querySelector('#peak72')")
    assert ev('source')==initial
    click('#flLearn .lc-row[data-key="15"]')
    assert 'Photoshop' in ev("document.querySelector('#flLearn h2').textContent")
    click('.yc-entry')
    wait("!!document.querySelector('#yard66[open] [data-y=sweep]')")
    click('#yard66 [data-y=sweep]')
    wait("document.querySelectorAll('#yard66 .yc-tr').length===3")
    assert '2.110' in ev("document.querySelector('#yard66 .yc-summary').textContent")
    click('#yard66 [data-y=preview]')
    wait("document.querySelector('.yc-sheet img')?.naturalWidth>0")
    click('.yc-sheet [data-y=back]')
    click('#yard66 [data-y=export]')
    if models:
        click('#ycNative')
        assert ev("document.querySelector('#ycNative').checked")
    click('.yc-pop [data-y=commit]')
    wait("!!document.querySelector('#yard66 [data-y=show]')",60)
    course=app._yard.last
    checks=(course/'Files.sha256').read_text('utf8').splitlines()
    for row in checks:
        h,k=row.split('  ')
        with (course/k).open('rb')as f:assert h==hashlib.file_digest(f,'sha256').hexdigest()
    assert len(checks)==(43 if models else 41) and (course/'Rates/Compare.csv').is_file()
    assert (course/'Yard.psd').read_bytes().count(b'8BIMTySh')>70
    origask=app._ask
    formats=['Yard-Edit.psd']+(['Yard.skp','Yard.blend']if models else [])
    for fname in formats:
        app._ask=lambda *a,**k:course/fname
        click('#yard66 [data-y=model]');click('.yc-pop [data-y=pick]')
        wait("!!document.querySelector('.yc-confirm [data-y=apply]')")
        assert 'X 6.000' in ev("document.querySelector('.yc-return>div:last-child span').textContent")
        click('.yc-confirm [data-y=apply]')
    native_paths=app._blender,app._skp
    app._blender=app._skp=None
    app._ask=origask
    assert '2.110' in ev("document.querySelector('#yard66 .yc-summary').textContent")
    click('#yard66 [data-param=area][data-num="20"]')
    assert ev("document.querySelector('#yard66 [data-y=export]').disabled && !document.querySelector('#yard66 .yc-summary')")
    click('#yard66 [data-y=exit]')
    summary=json.loads((course/'Summary.json').read_bytes())
    yard=dict(verified=formats,files=1+len(checks),peak=summary['design']['peak_lps'],volume=summary['design']['volume_m3'],capture=summary['capture'])
    click('#flLearn [data-learn="exit"]')
    wait("!document.querySelector('#flLearn')")
    assert ev('source')==initial and original==ev('[page,file,dirty,undo.length,redo.length,lang,meta.job]')
    window.run_js("navigate('results',{kind:'sub',id:'S1',var:4});void 0")
    wait("!!document.querySelector('.rs-experiment')")
    click('.rs-experiment')
    wait("document.querySelector('.rs-file-lead')?.innerText.includes('43 / 47')")
    click('.rs-file-apply')
    wait("!!document.querySelector('.rs-pair-sheet')")
    click('.rs-pair-sheet')
    wait("document.querySelector('.rs-field-paper img')?.naturalWidth===1680")
    click('.rs-save-sheet')
    wait("document.querySelector('.rs-field-plate [role=status]')?.innerText.includes('Flowline_Observations_')")
    obs,=root.glob('Flowline_Observations_*')
    paired=json.loads((obs/'Observation.json').read_bytes())
    assert paired['synthetic'] and paired['metrics']['n']==43 and paired['metrics']['lag']==-300
    assert '[FL1|sub|S1|4|Runoff%20rate|L%2Fs|T|H]' in (obs/'Pairs.csv').read_text('utf-8-sig').splitlines()[0]
    assert (obs/'Observation.psd').read_bytes().count(b'8BIMTySh')==99
    click('.rs-close-sheet')
    wait("!document.querySelector('.rs-field-plate')")
    click('#nav-site')
    wait("document.querySelector('.st-cover img')?.naturalWidth>0")
    click('[data-st=lesson]')
    wait("!!document.querySelector('#seRun:enabled')")
    assert ev("document.querySelectorAll('#seZones :checked').length")==2
    click('#seRun')
    wait("document.querySelectorAll('#adCards button').length===3",90)
    assert ev("source")== (home/'blender/FoldedVale/Reference.inp').read_text('utf8')
    search=app._concept
    proof=search.proof
    score=proof['options'][1]['score']
    assert proof['computed']==17 and len(proof['rejected'])==7
    click('#adCards [data-choice="1"]')
    click('[data-area="S12"]')
    click('#adMove')
    wait("!!document.querySelector('#mvReport > div') && !!document.querySelector('#mvDimension')")
    assert 'S12' in ev("document.querySelector('#mvIdentify').textContent")
    assert ev("document.querySelector('[data-move=save]').disabled")
    window.run_js("""{const x=document.querySelector('#mvDX'),y=document.querySelector('#mvDY')
        x.value='5';y.value='-6';y.dispatchEvent(new Event('input'))}""")
    wait("!!document.querySelector('#mvReport.good') && !!document.querySelector('[data-move=relief]:enabled')")
    click('[data-move=relief]')
    wait("document.querySelector('.mv-full img')?.naturalWidth>0")
    click('[data-move=back]')
    click('[data-move=save]')
    assert ev("document.querySelector('#mvGround').checked")
    click('[data-move=confirm]')
    wait("document.querySelector('#mvMessage')?.textContent.includes('Flowline_Shift_')",45)
    revision=app._concept_output
    report=json.loads((revision/'Shift.json').read_bytes())
    assert report['terrain'] and len(report['files'])==14
    assert report['simulation']=='unchanged' and report['design']==score['input_sha256']
    assert hashlib.sha256((revision/'Selected.inp').read_bytes()).hexdigest()==report['design']
    assert (revision/'Reference.inp').read_bytes()==search.source.encode('utf8')
    assert all(hashlib.sha256((revision/name).read_bytes()).hexdigest()==sig for name,sig in report['files'].items())
    plate=json.loads((revision/'Details.json').read_bytes())['plates'][0]['detail']
    assert plate['id']=='S12' and plate['dx']==5 and plate['dy']==-6
    shift=dict(files=len(report['files']),zone=plate['id'],distance=report['check']['distance'],
               old=plate['old']['min_z'],new=plate['new']['min_z'],shift_m=plate['shift_m'])
    app._blender,app._skp=native_paths
    click('[data-move=inflow]')
    wait("!!document.querySelector('#intake68[aria-busy=false] #iaX')")
    window.run_js("""{document.querySelector('#iaX').value=24;document.querySelector('#iaY').value=102}""")
    click('[data-intake=mark]')
    wait("!!document.querySelector('.ia-profile')")
    click('[data-intake=contour]')
    assert ev("document.querySelector('[data-intake=contour]').getAttribute('aria-pressed')")=='false'
    click('[data-intake=contour]')
    click('[data-intake=rim]')
    click('[data-rim="1"]')
    assert '16.206 m' in ev("document.getElementById('rgRead').innerText")
    click('[data-intake=back]')
    click('[data-intake=run]')
    wait("document.querySelectorAll('.ia-table button').length===5",65)
    assert '450.713' in ev("document.querySelector('.ia-table .ia-picked').innerText")
    click('[data-intake=garden]')
    assert '40.637' in ev("document.querySelector('.ia-table .ia-picked').innerText")
    click('[data-intake=preview]')
    wait("document.querySelector('.ia-full img')?.naturalWidth>0")
    click('[data-intake=back]')
    click('[data-intake=relief]')
    wait("document.querySelector('.rg-relief img')?.naturalWidth>0")
    click('[data-intake=back]')
    click('[data-intake=sections]')
    wait("!!document.querySelector('#section70[open]')")
    click('[data-sc=run]')
    wait("!!document.querySelector('#section70[aria-busy=false] [data-sc=cell]:enabled')",90)
    click('[data-sc=slot][data-v="0"]')
    click('[data-sc=cell][data-v="2"]')
    click('[data-sc=slot][data-v="1"]')
    click('[data-sc=cell][data-v="0"]')
    click('[data-sc=weather]')
    wait("!!document.querySelector('#rain72[aria-busy=false]')")
    click('[data-r72=all]')
    click('[data-r72=run]')
    wait("!!document.querySelector('#rain72[aria-busy=false] [data-r72=save]:enabled')",60)
    click('[data-r72=row-front]')
    click('[data-r72=detail]')
    wait("!!document.querySelector('#rain72[aria-busy=false] #rrRead .rr-info')",45)
    click('[data-r72=save]')
    wait("document.querySelector('#rrStatus')?.textContent.includes('Flowline_Review_')",70)
    new_set=app._concept_output
    weather=json.loads((new_set/'Review.json').read_bytes())
    assert len(weather['events'])==7 and len(weather['diagnostics'])==1 and not weather['failed']
    assert len(weather['files'])==31 and weather['summary']['count']==4
    assert all(hashlib.sha256((new_set/k).read_bytes()).hexdigest()==v for k,v in weather['files'].items())
    click('[data-r72=exit]')
    wait("!document.querySelector('#rain72') && !document.querySelector('[data-sc=folio]').disabled")
    click('[data-sc=folio]')
    wait("document.querySelector('#folio71[open] img')?.naturalWidth>0")
    assert 'S12' in ev("document.querySelector('.fl-index').innerText")
    click('[data-folio="4"]')
    click('[data-folio=lang]')
    wait("!!document.querySelector('#folio71[aria-busy=false]') && document.querySelector('#folio71 img').naturalWidth>0")
    assert ev("document.querySelector('#flEdit').offsetWidth>0")
    click('[data-folio=back]')
    wait("!document.querySelector('#folio71') && !document.querySelector('[data-sc=plate]').disabled")
    click('[data-sc=plate]')
    wait("document.querySelector('.sc-wide img')?.naturalWidth>0")
    click('[data-sc=back]')
    click('[data-sc=save]')
    if models:
        click('[data-solid=skp]')
        click('[data-solid=blend]')
    click('[data-sc=confirm]')
    wait("document.querySelector('#scMsg')?.textContent.includes('Flowline_Section_')",75)
    details=app._concept_output
    log=json.loads((details/'Section.json').read_bytes())
    assert log['picks']==[4,2,0] and len(log['files'])==(18 if models else 16)
    assert all(hashlib.sha256((details/k).read_bytes()).hexdigest()==v for k,v in log['files'].items())
    assert log['info']['zone']=='S12' and log['all_runs'][2]['surface_m3']==0
    assert (details/'Section.inp').read_bytes()==(details/'Models/03.inp').read_bytes()
    if models:assert (details/'Section.blend').is_file() and (details/'Section.skp').is_file()
    section=dict(zone=log['zone'],picks=log['picks'],files=len(log['files']),ref=log['source'],peak=log['runs'][1]['peak_lps'])
    click('[data-sc=close]')
    wait("!document.querySelector('#section70') && !!document.querySelector('#intake68[aria-busy=false]')")
    click('[data-intake=save]')
    assert ev("document.getElementById('iaBundle').checked")
    if models:
        click('#intake68 [data-format=blend]')
        click('#intake68 [data-format=skp]')
    assert ev("document.querySelectorAll('#intake68 [data-format]:checked').length")==2*models
    click('[data-intake=confirm]')
    wait("document.querySelector('#iaMsg')?.textContent.includes('Flowline_Intake_')",45)
    study=app._concept_output
    result=json.loads((study/'Intake.json').read_bytes())
    assert (result['zone'],result['dx'],result['dy'])==('S12',5,-6)
    assert result['line']['kind']=='downhill' and not result['routing']
    assert all(v['flood_m3']is None and v['flooded']is None for v in result['all_runs'])
    assert all(hashlib.sha256((study/k).read_bytes()).hexdigest()==v for k,v in result['files'].items())
    assert (study/'Trial.inp').read_bytes()==(study/'Models/02-trial.inp').read_bytes()
    assert (study/'Models/04-original.inp').read_bytes()==(revision/'Selected.inp').read_bytes()
    intake=dict(zone=result['zone'],fall=result['line']['fall_m'],files=len(result['files']),
                peak=result['runs'][1]['peak_lps'],volume=result['runs'][1]['runoff_m3'],pct=result['runs'][1]['pct'])
    geo=json.loads((study/'Relief.json').read_bytes())
    assert len(geo['triangles'])==4 and len(geo['relief']['contours'])==14
    assert round(geo['rim']['min_z'],3)==16.206 and round(geo['rim']['length_m'],2)==45.71
    native=['Relief.skp','Relief.blend'] if models else []
    for n in native+['Relief.dxf','Relief.obj','Relief.png','Relief.psd','GardenEdge.csv']:
        assert (study/n).stat().st_size>100,n
    intake.update(contours=len(geo['relief']['contours']),rim=geo['rim']['length_m'],native=native)
    click('[data-intake=close]')
    wait("!document.querySelector('#intake68') && !!document.querySelector('[data-move=exit]:enabled')")
    click('[data-move=exit]')
    wait("!document.querySelector('#move67')")
    assert ev('source')==search.source and app._concept is search
    click('#adGroundView')
    wait("document.querySelector('#adReading')?.textContent.includes('占地内')")
    click('#adSeeCut')
    assert '14.751' in ev("document.querySelector('#adReading').textContent")
    click('#adBookDone');click('#adSave')
    wait("!!document.querySelector('#adReveal')",80)
    folder=app._concept_output
    assert (folder/'Terrain/Ground.pdf').is_file() and (folder/'Terrain/Ground-01.psd').read_bytes().count(b'8BIMTySh')>60
    click('#adAdopt')
    wait("!!document.querySelector('#adYes')")
    click('#adYes')
    wait("page==='compare'&&meta?.job&&!running",40)
    text=ev('source')
    assert hashlib.sha256(text.encode()).hexdigest()==score['input_sha256'] and app._model is None
    ev('save(true)');wait('!!file')
    assert (root/'复算.inp').read_text('utf8')==text
    ev('historyStep(true)');wait('!file&&!changingBranch')
    assert app._model is None and ev('source')==search.source
    ev('historyStep(true)');wait('!changingBranch')
    assert ev('source')==initial
    assert 'rain' in json.loads(app._pref.read_bytes())['tutorial']
    assert section['ref']==result['runs'][1]['input_sha256']
    evidence=dict(weather=dict(inputs=len(weather['events'])*3+len(weather['diagnostics'])*3,files=len(weather['files'])+1,review=weather['review_sha256']),section=section,intake=intake,shift=shift,yard=yard,learning=lecture,folder=root.name,source=proof['source_sha256'],candidate=score['input_sha256'],
                  peak=score['design']['peak'],volume=score['design']['volume_m3'],paired=43,lag=-300)
    Path('field64.json').write_text(json.dumps(evidence,indent=2),'utf8')
