"""For the bundled example use SHA-verified original models, not a cached rendering."""
import json,sys,hashlib
from pathlib import Path
w=Path(__file__).resolve().parent
sys.path[:0]=[str(w/'nodeplate60'),str(w/'app')]
from check import verify,inspect
import node_plate,node_context
def run(base,lang='zh'):
    read=lambda n:(base/n).read_bytes()
    study=json.loads(read('Station.json'))
    src=read('01-Base/model.inp').decode('utf8')
    assert study['choice']=='52fd8bd113e438e9' and study['diagnostic'] and study['status']=='flip'
    refs=base.parent/'StormReview/StormChecks'
    if refs.is_dir():
        for event in study['events']:
            folder=refs/event['event']
            for side,file in [('base','00-Reference.inp'),('design','02-Diagnostic.inp')]:
                assert hashlib.sha256((folder/file).read_bytes()).hexdigest()==event[side]['sha256']
    assert study['rows'][0]['base']['saved']==0 and abs(study['rows'][0]['base']['saved_depth']-1.010838)<1e-6
    assert study['rows'][0]['base']['depth']==3 and study['rows'][0]['base']['peak']==148.56
    x=study['network']['base']['links'][0]
    assert x['id']=='P8' and x['adverse'] and abs(x['slope_pct']+.473933649289)<1.e-7
    assert x['negative_i']==357 and x['positive_i']==600
    for name,doc in [('Station',node_plate.overview(study,lang)),('Context',node_context.overview(study,lang,src))]:
        a=inspect(doc);assert a>50
        assert doc.svg().encode('utf8')==read(name+'.svg')
        print(name,a,verify(base,name))
    return True
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
