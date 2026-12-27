"""Check the native section exporters in a local extracted copy, without installing."""
import json,os,sys,shutil,tempfile,subprocess,importlib.util
from pathlib import Path
from check_models53 import check,sha

def test(root):
    studio=root/'Studio'
    check(studio)
    sheet=studio/'Study/Study.json'
    data=json.loads(sheet.read_bytes())
    desktop=root/'Flowline'
    exe=desktop/'Flowline.exe'
    worker=desktop/'_internal/story_blend.py'
    assert sha(worker)==sha(Path(__file__).resolve().parent/'app/story_blend.py')
    api=Path(os.environ['SKETCHUP_API']).resolve(strict=True)
    bl=Path(os.environ['BLENDER_PATH']).resolve(strict=True)
    assert api.name.lower()=='sketchupapi.dll' and bl.name.lower()=='blender.exe'
    spec=importlib.util.spec_from_file_location('section_copy',worker)
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    dst=Path(tempfile.mkdtemp(prefix='frozen-section-',dir=Path(__file__).resolve().parent))
    print(dst,flush=True)
    for side in ('A','B','Reject'):
        folder=dst/side
        folder.mkdir()
        base=studio/('Revision/Design' if side=='B' else 'Design')
        validated=side!='Reject'
        for name in (('Analysis.skp','Landscape.blend') if validated else ('Analysis.skp',)):
            src=folder/name
            shutil.copyfile(base/name,src)
            doc=dict(schema='Flowline.route/1',units='m',side=side if validated else 'B',source_sha256=sha(src),
                     section=data['section'],measures=data['values']['measures'],inputs=data['proof']['inputs'],
                     lang='en',study_sha256=sha(sheet))
            path=folder/('Route-'+src.suffix[1:]+'.json')
            path.write_text(json.dumps(doc),'utf8')
            result=folder/('Section'+src.suffix)
            if name.endswith('.skp'):
                env=dict(os.environ,TEMP=str(folder),TMP=str(folder),TMPDIR=str(folder),PYTHONDONTWRITEBYTECODE='1')
                p=subprocess.run([exe,'--skp-worker','section',api,path,result],cwd=folder,timeout=180,env=env,
                                 capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
                if not validated:
                    assert p.returncode==1 and (folder/'error.txt').is_file() and not result.exists()
                    print('Rejected wrong side',flush=True)
                    continue
                assert p.returncode==0 and result.exists(),(folder/'error.txt').read_text('utf8')
                info=json.loads((folder/'checked.json').read_bytes())
                assert info['copyHash']==sha(result) and info['verified'] and info['layer']=='FL_SECTION'
            else:
                info=mod.generate(bl,src,path,result)
                assert info['collection']=='FL_SECTION' and info['study_sha256']==sha(sheet) and not info['online']
            assert info['segments']==17 and info['report']==13 and info['side']==side and sha(src)==sha(base/name)
            print(side,name,'OK',flush=True)
if __name__=='__main__':
    sys.dont_write_bytecode=True
    test(Path(sys.argv[1]).resolve(strict=True))
