"""Fail closed if a teaching example was carried forward from a different export."""
from pathlib import Path
import hashlib,json
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def data(f):return json.loads(f.read_text('utf-8-sig'))
def manifest(folder,label,expected):
    doc=data(folder/label)
    assert {f.name for f in folder.iterdir()}==expected|{label},folder
    assert set(doc['files'])==expected and all(sha(folder/k)==v for k,v in doc['files'].items()),folder
    return doc
def check(design,paint,returns,placement):
    for root in (returns,placement):
        assert {p.name for p in root.iterdir()}=={'Cross','Shift'},root
    orig=data(design/'Link.json')
    bmp='09-Landscape-FL_DESEAL.psd'
    for name,peak,removed in [('Cross',3009.89355,7774.75993),('Shift',2993.25293,8304.77486)]:
        r=returns/name
        before=manifest(r,'Manifest.json',{name+'.skp',name+'.blend',bmp,'Proposal.json','Revised.inp','Revised.rpt'})
        assert before['name']==name and before['schema']=='Flowline.return-example/1' and before['hosts_equal']
        assert abs(before['peak_after']['value']-peak)<.001 and abs(before['peak_before']['value']-3244.71533)<.001
        assert ('S3' in before['after'])==(name=='Cross')
        draw=manifest(placement/name,'Return.json',{bmp,'Zones.csv'}|{'Flowline-Move-ZH.'+e for e in ('png','pdf','svg','psd')})
        assert draw['schema']=='Flowline.return/1' and draw['require_new_run'] and draw['sheet_values']=='baseline'
        assert draw['totals']['changed']==len(before['after']) and abs(draw['totals']['removed_m2']-removed)<.001
        assert draw['input_sha256']==before['input_sha256']==orig['input_sha256']
        assert draw['link_sha256']==before['link_sha256']==sha(design/'Link.json')
        assert draw['comparison_sha256']==before['paint_sha256']==sha(paint/'Paint.json')
        doc=data(r/'Proposal.json')
        assert draw['edit_sha256']==doc['edit_sha256']==sha(r/(name+'.skp'))
        assert doc['blend_sha256']==sha(r/(name+'.blend'))
        assert draw['model_sha256']==doc['source_sha256']==before['source_sha256']==sha(design/'Analysis.skp')
        assert doc['blend_source_sha256']==before['blend_source_sha256']==sha(design/'Landscape.blend')
if __name__=='__main__':
    import sys
    s=Path(sys.argv[1])
    check(*(s/n for n in ('Design','Paint','Return','Placement')))
