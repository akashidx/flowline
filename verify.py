"""Run from work, with the portable folder as argument. Reference executable is the extracted CLI."""
import hashlib, subprocess, json, os, sys, re, shutil, tempfile
from pathlib import Path
work=Path(__file__).resolve().parent
target=Path(sys.argv[1]).resolve()
sha=lambda x:hashlib.sha256(x).hexdigest()
ref=work/'orig/swmm5.exe'
assert sha(ref.read_bytes())=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
wd=Path(tempfile.mkdtemp(dir=work,prefix='simulation-check-'))
print(wd)
env=os.environ.copy()
if '--without-tools' in sys.argv:
    for k in ('BLENDER_PATH','SKETCHUP_API','PYTHONHOME','PYTHONPATH','VIRTUAL_ENV','CONDA_PREFIX','PYTHONSTARTUP','NODE_PATH'):
        env.pop(k,None)
    # Keep Windows and actual WebView2 installation discovery intact. Flowline
    # must not depend on invoking any executable supplied by a developer PATH.
    system=Path(os.environ['SystemRoot'])
    env.update(PATH=os.pathsep.join(map(str,(system/'System32',system))),TMP=str(wd),TEMP=str(wd),PYTHONNOUSERSITE='1')
    assert not any(shutil.which(v,path=env['PATH']) for v in ('python','pip','node','blender','SketchUp','swmm5'))
    print('Restricted system PATH; no developer or 3D application environment overrides',flush=True)
place='--verify-placement' in sys.argv
subprocess.run([str(target/'Flowline.exe'),'--smoke-test','--verify-demos']+(['--verify-placement'] if place else []),cwd=wd,env=env,check=True,timeout=550 if place else 120)
if (wd/'smoke-error.txt').is_file():raise Exception((wd/'smoke-error.txt').read_text(encoding='utf8'))
assert json.loads((wd/'smoke.json').read_text('utf8'))[-1]==47
cells,fine,when=json.loads((wd/'fine.json').read_text('utf8'))
assert cells==49 and fine['typ']=='chm' and fine['code']=='CHM-122-482' and fine['period']==7 and '06-30 20:00' in when
if (target.parent/'Studio/FocusStudy/Exercise.json').is_file():
    assert json.loads((wd/'study61.json').read_bytes())==dict(unchanged=True,check=[20.376,20.635,174.46])
    print('Study 05, linked profile and pair check verified in the offline reader.')
if place:
    renewed=json.loads((wd/'placement61.json').read_bytes())
    assert renewed['count']==172 and renewed['data']['order']==[4,7]
    assert renewed['data']['detail_count']==1 and renewed['data']['review']['changed']==1
    for name in ('Detail-01.png','Detail-01.psd','Focus.png','Sections.csv'):
        issued=target.parent/'Studio/FocusStudy/Revised'/name
        actual=wd/renewed['folder']/name
        assert actual.is_file()
        if name.endswith(('.png','.psd')):assert sha(issued.read_bytes())==sha(actual.read_bytes()),name
    print('Fresh 172-run node study, supplied Blender edit, 3D handoff and terrain PSD verified.')
    matched=json.loads((wd/'placement.json').read_text('utf8'))
    assert matched['count']==3 and abs(matched['placement']['clearance']-60.30469)<.0001
    fixed=json.loads((wd/'edited.json').read_bytes())
    assert fixed['issue']==matched['folder'] and fixed['review']['detail_count']==1
    assert abs(fixed['review']['prior']['clearance']-60.30469)<.0001
    assert abs(fixed['review']['placement']['clearance']-49.73585)<.0001
    assert abs(fixed['section']['length_m']-115.5081136)<.00001
    combo=json.loads((wd/'combined.json').read_bytes())
    assert combo['review']['detail_count']==2 and combo['computed']==24 and len(combo['frontier'])==9
    assert [(r['id'],r['method']) for r in combo['score']['plan']['rows']]==[('S3','deseal'),('S6','rg')]
    assert abs(combo['score']['design']['peak']-3264.96118)<.002 and combo['score']['design']['volume_m3']==9960
    storms=json.loads((wd/'storms.json').read_bytes())
    assert storms['n']==168 and storms['passed']==3 and storms['first']=='b7f8883f7ec29a6a'
    assert (wd/storms['folder']/'StormChecks/Matrix.psd').is_file()
    print('Rechecked 168 pairs with 7 storms, 3 passing layouts, selected S3 + S4. Matrix export included.')
    hour=json.loads((wd/'hours59.json').read_bytes())
    assert hour['paired']==40 and hour['minimum']==10 and len(hour['removed'])==4 and hour['options']==['98f9420723ba63a7','2c72bffb9a7a5834']
    print('Real calendar pair, area floor 10 m²: 4 excluded, 40 matched comparisons, 2 cards. Undo detached.')
    node=json.loads((wd/'node60.json').read_bytes())
    assert node['passed']==0 and node['deltas']==[.71,.71,-.36,-.2] and node['scenario']=='52fd8bd113e438e9'
    assert (wd/node['folder']/'Station.psd').is_file()
    assert json.loads((wd/'node-max.json').read_bytes())[4]=='1.010838'
    subprocess.run([sys.executable,'-X','utf8','-B',str(work/'qanode60/check.py'),str(wd/node['folder'])],check=True)
    print('Verified the diagnostic pair, saved vs solver depth and 14 matched storm records.')
    print('Combined shortlist reproduced. Reopened edited S3 and S6 and produced separate details.')
    print('Reopened SKP and reissued BLEND, SKP, editable PSD and a 115.508 m ground section.')
studies=json.loads((wd/'studies.json').read_text('utf8'))
assert [s[1] for s in studies]==[47,47,720,1460]
print('Packaged WebView2 studies',studies,flush=True)
if (target.parent/'Studio/Revision/Design/Link.json').exists():
    picked=json.loads((wd/'handoff.json').read_text('utf8'))
    assert sorted(picked)==['S1','S2','S6']
    print('WebView2 inspected a revision and reviewed changes',picked,flush=True)
if (target.parent/'Studio/Comparison/Comparison.json').exists():
    a,b,c=json.loads((wd/'pair.json').read_text('utf8'))
    assert '8,304.77' in a and 'S2' in b and '50.914' in b and c==12
    if (target.parent/'Studio/Comparison/Hydrographs.csv').exists():
        frame,values=json.loads((wd/'linked.json').read_text('utf8'))
        assert frame=='#14 / 47' and '162.96' in values and '187.43' in values
        print('WebView2 round trip from S6 at report 13 to S1 at report 14',values,flush=True)
    print('WebView2 verified A/B 3D layers, S2 and all 12 zones',flush=True)
if (target/'Works.json').is_file():
    pages,model=json.loads((wd/'folio.json').read_text('utf8'))
    if (target.parent/'Studio/Study/Study.json').exists():
        zone,report,runoff=json.loads((wd/'study.json').read_text('utf8'))
        if (target.parent/'Studio/Sections/Models.json').exists():
            probe=json.loads((wd/'transect.json').read_text('utf8'))
            assert probe[:3]==['S6','235.83','19.92'] and '296.88' in probe[3] and probe[4:]==['—',''],probe
        assert pages==23 and zone=='S6' and report=='13 / 47' and all(v in runoff for v in ('372.77','296.88'))
    else:assert pages==20
    assert model.startswith('2400 × ')
    print('Installed library through WebView2:',pages,'sheets and paint model',model,flush=True)
if (target.parent/'Studio/Return/Cross/Proposal.json').is_file():
    removed,focus=json.loads((wd/'redraw.json').read_text('utf8'))
    assert '7,774.76' in removed and focus=='S3',(removed,focus)
    print('Returned SKP footprint to desktop PSD for',focus,removed,flush=True)
view,status,changed=json.loads((wd/'concept.json').read_text('utf8'))
assert '16 / 16' in status and not changed and all(n in view for n in ('S6','9,880.0','180.00')),view
print('Offline desktop design search verified: S6, 800 m², 16 trials.',flush=True)
records=json.loads((wd/'verification.json').read_text('utf8'))
for f,r in records.items():
 source=target/'examples'/f
 shutil.copyfile(source,wd/f)
 subprocess.run([str(ref),f,f+'.rpt',f+'.out'],cwd=wd,check=True,timeout=60,stdout=subprocess.PIPE)
 out=(wd/(f+'.out')).read_bytes()
 rpt=(wd/(f+'.rpt')).read_text(encoding='utf8').split('Analysis begun on:')[0].strip()
 r.update(input_sha256=sha(source.read_bytes()),original_sha256=sha(out),original_report=sha(rpt.encode()),identical=(sha(out)==r['sha256']),report_matches=(sha(rpt.encode())==r['report']))
 print(f,len(out),r['periods'],r['subcatchments'],r['continuity'],r['identical'],r['report_matches'])
 assert r['identical'] and r['report_matches'] and r['subcatchments']>0
assert len(records)==8
(work/'comparisons.json').write_text(json.dumps(records,indent=2),encoding='utf8')

