"""Offline provenance check. Does not need either modelling application."""
import json,hashlib,sys
from pathlib import Path
def sha(p):
    assert p.is_file() and not p.is_symlink()
    return hashlib.sha256(p.read_bytes()).hexdigest()

def check(studio,*,folder=None,study=None):
    folder=folder or studio/'Sections'
    study=study or studio/'Study'
    sheet=study/'Study.json'
    model=json.loads((folder/'Models.json').read_bytes())
    idx=json.loads(sheet.read_bytes())
    assert model['schema']=='Flowline.section-models/1' and model['units']=='m' and model['layer']=='FL_SECTION'
    assert model['study_sha256']==sha(sheet) and model['packages']==idx['packages'] and model['report']==idx['values']['measures']['report']
    expected=set()
    for i,base in enumerate([studio/'Design',studio/'Revision/Design']):
        link=base/'Link.json'
        assert sha(link)==model['packages'][i]
        original=json.loads(link.read_bytes())
        for ext,source in [('blend','Landscape.blend'),('skp','Analysis.skp')]:
            side='AB'[i]
            name=f'Section-{side}.{ext}'
            expected.add(name)
            f=folder/name
            v=model['files'][name]
            assert v['side']==side and v['source_sha256']==sha(base/source)==original['files'][source]
            assert v['sha256']==sha(f)!=v['source_sha256'] and f.stat().st_size==v['bytes']
            audit=v['check']
            assert audit['segments']==len(idx['section']['segments']) and audit['gaps']==len(idx['section']['gaps'])
            if ext=='skp':
                assert audit['lift_m']==.04 and audit['labels']==3 and audit['verified'] and audit['visible']
                assert f.read_bytes()[:3]==bytes([255,254,255])
            else:
                assert audit['frame']==model['report']+1 and audit['max_error_m']<1.e-4
                assert f.read_bytes()[:7]==b'BLENDER' or f.read_bytes()[:4]==b'\x28\xb5\x2f\xfd'
    assert set(model['files'])==expected and {p.name for p in folder.iterdir()}==expected|{'Models.json'}
    print('Verified sections',model['report'],len(expected),idx['section']['zone_id'],flush=True)
if __name__=='__main__':check(Path(sys.argv[1]))
