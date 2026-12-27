"""Flowline source UI + desktop bridge + offline Blender edits + native reissue.

Run in work/env. No last-* pointers or application files are changed.
"""
from pathlib import Path
import sys
import os
import json
import tempfile
import subprocess
import hashlib
import argparse

HERE=Path(__file__).resolve().parent
WORK=HERE.parent
APP=WORK/'app'
BLENDER=Path(os.environ['BLENDER_EXE'])
SKP=Path(os.environ['SKETCHUP_API'])
ENGINE='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
sys.dont_write_bytecode=True


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def load(file):return json.loads(file.read_text(encoding='utf-8-sig'))


def save(file,value):
    with file.open('x',encoding='utf8') as f:
        json.dump(value,f,indent=2,ensure_ascii=False,allow_nan=False)


def inventory(folder):
    return {q.relative_to(folder).as_posix():sha(q) for q in folder.rglob('*') if q.is_file()}


def validate_switch(states,before,after):
    """Reject a correct map accompanied by stale placement readings."""
    for tag,expected in [('revised',after),('original',before),('revised_back',after)]:
        shown=states[tag]
        status='原位' if tag=='original' else '改绘'
        assert status in shown['title'].split('·')[-1],(tag,shown)
        clearance=format(expected['clearance_m'],'.2f')
        assert 'S6' in shown['map'] and clearance in shown['map'],(tag,shown,clearance)
        for field in ('min_z','max_z','clearance_m','max_slope_pct'):
            value=format(expected[field],'.2f')
            assert value in shown['readout'],(tag,field,value,shown)
    assert states['revised']['readout']==states['revised_back']['readout']
    assert states['revised']['readout']!=states['original']['readout']
    return True


def offline(job):
    sys.path[:0]=[str(APP)]
    sys.argv[0]=str(Path(__file__).resolve())
    profile=job/'private'
    profile.mkdir()
    tempfile.tempdir=str(profile)
    os.environ.update(TEMP=str(profile),TMP=str(profile),TMPDIR=str(profile),
                      BLENDER_USER_RESOURCES=str(profile),PYTHONDONTWRITEBYTECODE='1')
    os.chdir(job)


def native(job,issued,selected,mode):
    model=issued/'Choices.blend'
    before=sha(model)
    cmd=[str(BLENDER),'--background','--offline-mode','--factory-startup','--disable-autoexec',
         '--python-exit-code','3','--python',str(HERE/'native_probe.py'),'--',
         str(job),str(model),selected,mode]
    with (job/(mode+'-native.log')).open('xb') as fp:
        cp=subprocess.run(cmd,cwd=job,stdin=subprocess.DEVNULL,stdout=fp,stderr=subprocess.STDOUT,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=240)
    if cp.returncode:
        raise AssertionError((job/(mode+'-native.log')).read_text('utf8',errors='replace')[-1700:])
    assert sha(model)==before


def exercise(job,design):
    from playwright.sync_api import sync_playwright
    import main
    assert sha(main.ENGINE)==main.HASH==ENGINE
    assert SKP.is_file() and BLENDER.is_file()
    source_digest=load(design/'Link.json')['input_sha256']
    assert source_digest.startswith('44268b9822')
    wrapper=main.Studio()
    wrapper._pref=job/'private'/'preferences.json'
    wrapper._blender=str(BLENDER)
    wrapper._skp=str(SKP)
    dialogs=[]
    events=[]
    errors=[]
    class Picker:
        def create_file_dialog(self,*args,**kw):
            assert dialogs,('Unexpected file chooser',args)
            pick=dialogs.pop(0)
            assert pick==design or pick.resolve().is_relative_to(job)
            events.append(dict(dialog=pick.name))
            return [str(pick)]
    wrapper._window=Picker()
    def call(method,args):
        ret=wrapper.call(method,args)
        if method=='concept' and args.get('op') in ('models','readModel'):
            events.append(dict(op=args['op'],result=ret))
        return ret
    docs=dict(design=design.relative_to(WORK).as_posix(),original=source_digest,
              ui='work/app/main.html() via local Studio.call and headless offline Microsoft Edge',
              scripts={f.name:sha(f) for f in (APP/'main.py',APP/'choice_models.py',APP/'choice_site.py',
                   APP/'choice_blend.py',APP/'choice_skp.py',APP/'ui'/'concept.js',APP/'ui'/'choice_models.js')})
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',headless=True,args=['--disable-background-networking'])
        docs['browser']=browser.version
        page=browser.new_page(viewport={'width':1440,'height':910},offline=True)
        page.route('**/*',lambda req:req.abort())
        page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_default_timeout(25000)
        page.expose_function('proxy',call)
        page.evaluate('window.pywebview={api:{call:window.proxy}}')
        page.set_content(main.html())
        page.wait_for_selector('#run')
        def click(q):
            page.locator(q).first.click()
        def snap(name):
            page.mouse.move(3,3)
            page.evaluate('()=>new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)))')
            page.screenshot(path=job/(name+'.png'))
            overflow=page.evaluate("""()=>Array.from(document.querySelectorAll('#adNote,#adFooter,.ad-move,#adBody,.ad-left,.ad-dialog .actions'))
              .filter(n=>n.offsetWidth&&n.scrollWidth>n.clientWidth+2).map(n=>[n.id||n.className,n.clientWidth,n.scrollWidth])""")
            assert not overflow,(name,overflow)
            assert not errors,errors
        def completed(fail=False):
            page.wait_for_function("""!AutoDesign.busy() &&
                (document.querySelector('#adReveal') || document.querySelector('#adNote.ad-warn'))""",timeout=180000)
            message=page.inner_text('#adNote')
            assert not dialogs,('Unused picker responses',dialogs,message)
            if fail:
                assert page.locator('#adNote.ad-warn').is_visible() and '超出分区' in message,message
            else:
                assert page.locator('#adReveal').is_visible(),message
            return message
        def readout():
            return dict(title=page.inner_text('#adNote .ad-move>div>b'),
                        readout=page.inner_text('#adNote .ad-move>div>p'),
                        map=page.inner_text('#adMap .cm54-info'))
        def dialog(read=False):
            click('#adModels')
            page.wait_for_selector('#adRead3D' if read else '#adTo3D')
            if not read:page.select_option('#adOrigin','folder')
            for control in ('#adBlend','#adSkp'):
                page.check(control)
                assert page.is_checked(control)
        try:
            if page.evaluate('lang')!='zh':click('#lang')
            initial=page.evaluate('source')
            assert hashlib.sha256(initial.encode('utf8')).hexdigest()==source_digest
            click('#concept')
            page.wait_for_selector('#adZone')
            page.select_option('#adZone','S1')
            page.check('#adLock')
            page.fill('#adBudget','800')
            page.select_option('#adZone','S2')
            page.fill('#adCap','50')
            click('#adStart')
            page.wait_for_selector('[data-choice="1"]',timeout=75000)
            click('[data-choice="1"]')
            dialog()
            snap('01-controls')
            dialogs.extend([design,job])
            click('#adTo3D')
            docs['issued_message']=completed()
            issued=wrapper._choice_binding['folder']
            assert issued.parent==job
            docs['issued']=issued.name
            snap('02-issued')
            click('#adNo')
            issued_files=inventory(issued)
            choice=load(issued/'ChoiceSite.json')
            candidate=choice['options'][1]
            assert candidate['kind']=='rg' and len(candidate['rows'])==1
            sid=candidate['id'];r=candidate['rows'][0]
            assert r['id']=='S6' and r['units']==6 and len(r['parts'])==1
            docs['selected']=sid
            assert '60.30 m' in docs['issued_message']
            print('Issued',issued.name,sid,flush=True)
            native(job,issued,sid,'issue')
            assert sha(job/'Moved.blend')==load(job/'Moved.json')['sha256']
            assert sha(job/'Outside.blend')==load(job/'Outside.json')['sha256']
            # A rejected edit cannot advance to the destination picker or change the binding.
            dialog(True)
            dialogs.extend([job/'Outside.blend'])
            click('#adRead3D')
            docs['outside_message']=completed(True)
            snap('03-outside')
            assert not list(job.glob('Flowline_Revised_*'))
            assert wrapper._choice_binding['folder']==issued and wrapper._concept_output==issued
            assert inventory(issued)==issued_files
            assert page.evaluate('source')==initial and not page.evaluate('dirty')
            print('Rejected outside proposal',docs['outside_message'],flush=True)
            dialog(True)
            dialogs.extend([job/'Moved.blend',job])
            click('#adRead3D')
            docs['revision_message']=completed()
            revised=wrapper._concept_output
            assert revised.parent==job and revised!=issued
            docs['revised']=revised.name
            snap('04-revised')
            docs['switch']={'revised':readout()}
            click('#adToggleXY')
            assert '原位' in page.inner_text('#adNote')
            snap('05-original')
            docs['switch']['original']=readout()
            click('#adToggleXY')
            snap('06-revised-back')
            docs['switch']['revised_back']=readout()
            save(job/'switch.json',docs['switch'])
            before=r['parts'][0]
            after=load(revised/'ChoiceSite.json')['options'][1]['rows'][0]['parts'][0]
            validate_switch(docs['switch'],before,after)
            click('#adNo')
            assert page.evaluate('source')==initial and not page.evaluate('dirty')
            assert sha(job/'Moved.blend')==load(job/'Moved.json')['sha256']
            assert sha(job/'Outside.blend')==load(job/'Outside.json')['sha256']
            assert inventory(issued)==issued_files
            assert not errors
            print('Revised',revised.name,docs['revision_message'],flush=True)
            docs['events']=events
            docs['unchanged']=['original_INP','issued_folder','Moved.blend','Outside.blend']
            docs['page_errors']=errors
            save(job/'ui.json',docs)
        except Exception:
            page.screenshot(path=job/'problem.png')
            print('UI diagnostics',page.locator('#adNote,#notices').all_text_contents(),events[-2:],errors,flush=True)
            raise
        finally:
            browser.close()
    native(job,revised,sid,'review')
    return docs


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--design',type=Path,help='A Brookside Design folder with a verified Link.json.')
    ap.add_argument('--ui-only',action='store_true')
    ap.add_argument('--expect-detail',action='store_true',help='Require a second A3 drawing with editable text')
    opts=ap.parse_args()
    design=(opts.design or Path((WORK/'last-base55.txt').read_text('utf-8-sig').strip())).resolve()
    assert design.is_relative_to(WORK) and design.is_dir()
    before=inventory(design)
    job=Path(tempfile.mkdtemp(prefix='loop-',dir=HERE))
    print('Local evidence',job.name,flush=True)
    offline(job)
    docs=exercise(job,design)
    assert inventory(design)==before
    save(job/'source-inventory.json',before)
    if not opts.ui_only:
        subprocess.run([sys.executable,'-B','-X','utf8',str(HERE/'verify_files.py'),str(job)]
                       +(['--expect-detail'] if opts.expect_detail else []),cwd=job,check=True)
    print('UI proof complete',job.name,flush=True)


if __name__=='__main__':main()
