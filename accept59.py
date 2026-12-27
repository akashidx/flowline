"""Check local calendar inputs and re-created design sheets for the shipping demonstration."""
from pathlib import Path
import hashlib,sys,csv,json
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w/'app'))
import hour_set,storm25
def check(studio):
    lesson=studio/'HourlyStudy';base=lesson/'StormChecks'
    read=lambda name:json.loads((base/name).read_bytes())
    grid=read('Source.json')
    s=read('Checks.json')
    text=(lesson/'00-Reference.inp').read_text('utf8')
    cfg=hour_set.metadata(text)
    assert cfg==grid['selection']==dict(lon=120.25,lat=30.25,span=24,tail=12,starts=[2415,6536])
    assert hour_set.events(text)==s['events']
    assert s['completed']==48 and len(s['rows'])==24 and all(z['eligible'] for z in s['rows'])
    assert s['goal']=={'peak_pct':0,'volume_pct':0} and len(s['inputs'])==6
    assert s['frontier']==['98f9420723ba63a7','68e09761bd468c24','2c72bffb9a7a5834']
    assert [(p['id'],p['role']) for p in s['options']]==[('98f9420723ba63a7','peak'),('2c72bffb9a7a5834','least_area')]
    assert [(round(q['worst_peak_pct'],5),round(q['worst_lower_pct'],5))for q in s['options']]==[(6.0213,5.35117),(1.50492,1.24224)]
    assert sorted(p.name for p in lesson.glob('*.inp'))==['00-Reference.inp','01-peak.inp','02-least_area.inp']
    assert len(list(base.glob('*/*.inp')))==6
    for entry,sha in read('Manifest.json').items():
        assert hashlib.sha256((base/entry).read_bytes()).hexdigest()==sha
    q=storm25.get(cfg)
    for i,e in enumerate(s['events']):
        f=base/('%02d-'%(i+1)+e['code'])
        assert (f/'Calendar.csv').read_bytes()==storm25.table(q,e['grid']).encode('utf-8-sig')
        for j,p in enumerate([lesson/'00-Reference.inp']+sorted(lesson.glob('0[1-3]-*.inp'))):
            dest=f/('%02d-'%j+('Selected' if j else 'Reference')+'.inp')
            assert hour_set.apply(p.read_text('utf8'),e).encode()==dest.read_bytes()
    records=list(csv.DictReader((lesson/'Measures.csv').read_text('utf-8-sig').splitlines()))
    assert [(z['catchment'],float(z['area_m2']),int(z['new_RG_units']))for z in records]==[('S6',800,6),('S6',200,2)]
    assert (studio/'Study-Guide-ZH.pdf').stat().st_size>300000
    print('24 layouts, 2 original calendars, 6 paired files, 3 on the frontier, 2 representative layouts.')
if __name__=='__main__':check(Path(sys.argv[1]))
