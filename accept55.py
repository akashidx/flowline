"""Check the bundled original, native redraw, and the two rain windows in an extracted edition."""
from pathlib import Path
import sys,hashlib,csv,datetime as dt,json,math,struct,subprocess,os,tempfile,re
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w/'app'))
from check_concept54 import check as check_study
from check_concept54 import lines
import choice_site, chm_reader, rain25

def sha(f):
    with f.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()

def manifest(p):
    m=json.loads(p.read_bytes())
    assert all(sha(p.parent/f)==expected for f,expected in m['files'].items())
    return m

def table(f):
    with f.open('r',encoding='utf-8-sig',newline='') as t:return list(csv.DictReader(t))

def placement(studio):
    initial=studio/'ChoiceModels'
    rev=studio/'ChoiceReview'
    base=studio/'ChoiceBase'
    check_study(initial/'Plans')
    b=manifest(base/'Link.json')
    given=choice_site.bind(initial/'Plans',base)
    returned=choice_site.review(initial/'Plans',base,json.loads((rev/'Edit.json').read_bytes()))
    points=[]
    for folder,packet,clear in [(initial,given,60.3046938),(rev,returned,49.73585)]:
        index=manifest(folder/'Placement.json')
        assert index['source']==b['inp'] and index['id']==packet['options'][1]['id']=='52fd8bd113e438e9'
        assert packet==json.loads((folder/'ChoiceSite.json').read_bytes())
        t=table(folder/'Terrain.csv')
        assert len(t)==4
        rg,=[x for x in t if x['method']=='rg']
        assert rg['id']=='S6' and rg['units']=='6'
        assert abs(float(rg['area_plan_m2'])-800)<.0001 and abs(float(rg['clearance_m'])-clear)<.0001
        assert 800<float(rg['surface_m2'])<801 and float(rg['min_z_m'])<float(rg['max_z_m'])
        assert (folder/'Choices.skp').stat().st_size>15000 and (folder/'Choices.blend').stat().st_size>100000
        c=folder if folder==rev else initial/'Plans'
        rings=lines(c/'Footprints.dxf')
        xy,=rings['FL_02_RG']
        assert xy==list(map(tuple,packet['options'][1]['rows'][0]['parts'][0]['xy']))
        points.append(xy)
    assert len(points[0])==len(points[1])==8
    for (x,y),(u,v) in zip(*points):assert abs(u-x-12)<1e-5 and abs(v-y-6)<1e-5
    assert returned['review']['changed']==1 and abs(returned['review']['area_delta_m2'])<.0001
    assert (rev/'Revised.psd').read_bytes().count(b'8BIMTySh')>=100
    check_details(studio,initial,rev,base,given,returned)
    print('3D placement: 2 native formats, 6 units, +12/+6 m, footprint 800 m², verified re-issue')

def check_details(studio,initial,rev,base,given,returned):
    import choice_detail_geo
    from xml.etree import ElementTree as ET
    doc=json.loads((rev/'Details.json').read_bytes())
    assert doc['source']==given['source_sha256'] and doc['original_swmm_reused']
    row,=doc['plates']
    d=row['detail']
    assert [d]==choice_detail_geo.build(initial/'Plans',base,given,returned,doc['option'])
    section=d['section']
    assert abs(d['shift_m']-math.sqrt(180))<1e-6 and abs(d['dx']-12)<1e-6
    assert d['units']==6 and d['new']['nearest']['kind']=='boundary'
    assert abs(section['length_m']-115.5081136)<1e-5
    assert abs(section['max_z']-20.36225086)<.00001 and abs(section['min_z']-18.91839944)<.00001
    deck=table(rev/'Sections.csv')
    last=0
    spans=[0.,0.]
    for i,seg in enumerate(deck,1):
        assert seg['zone']=='S6' and int(seg['segment'])==i
        a,b=[float(seg['station_'+side+'_m'])for side in ('start','end')]
        assert abs(a-last)<1e-7 and a<b
        last=b
        p,q=[(float(seg['x_'+side+'_m']),float(seg['y_'+side+'_m'])) for side in ('start','end')]
        assert abs(math.dist(p,q)-(b-a))<1e-7
        assert abs((float(seg['z_start_m'])-float(seg['z_end_m']))/(b-a)-.0125)<1e-6
        for j,k in enumerate(('in_original','in_revision')):
            assert seg[k] in ('0','1')
            spans[j]+=(b-a)*int(seg[k])
    assert abs(last-section['length_m'])<1e-6
    assert abs(spans[0]-19.40204)<1.e-4 and abs(spans[1]-34.13171)<1.e-4,spans
    svg=ET.parse(rev/'Detail-01.svg')
    labels=[v.text for v in svg.iter() if v.tag.endswith('text')]
    assert len(labels)==(rev/'Detail-01.psd').read_bytes().count(b'8BIMTySh')>=72
    assert '49.74' in labels and not any('…' in l for l in labels)
    assert (rev/'Detail-01.pdf').read_bytes().startswith(b'%PDF-')
    assert json.loads((rev/'Simulation.json').read_bytes())['source']==doc['source']
    assert all((studio/'ChoiceEdits'/('Move.'+ext)).stat().st_size>10000 for ext in ('skp','blend'))
    print('Detail-01: editable type',len(labels),'section segments',len(deck),'inside lengths',spans)

def lessons(path,db,solver=None):
    chm=db/'chm2025.sqlite3'
    info=chm_reader.info(chm)
    assert info['values']==35679480 and info['active_cells']==97752 and info['production']
    assert sha(chm)==chm_reader.DB_SHA256
    power=rain25.lookup(30.25,120.25,db=db/'rain25.sqlite3')
    s=chm_reader.lookup(30.25,120.25,db=chm)
    pair=chm_reader.paired(s,power)
    assert pair['shared']==364
    d=manifest(path/'Lessons.json')
    assert d['database_sha256']==info['database_sha256'] and d['source_sha256']==info['source_sha256']
    for tag,n,result,runoff in [('July',31,408.777,200.117),('Year',365,1519.604,745.977)]:
        rows=table(path/(tag+'.csv'))
        assert len(rows)==n
        assert len([r for r in rows if r['POWER_24h_mm']])==(364 if n==365 else 31)
        text=(path/(tag+'.inp')).read_text('utf8')
        rain=[t.split() for t in text.splitlines() if t.startswith('P2025 ')]
        assert len(rain)==n+1 and rain[-1][-1]=='0'
        for i,r in enumerate(rows):
            day=dt.date.fromisoformat(r['date_label'])
            p=day.timetuple().tm_yday-1
            amount=float(r['CHM_mm'])
            assert r['license']==chm_reader.LICENSE and r['doi']==chm_reader.DOI and int(r['used_neighbor'])==0
            assert r['start_inclusive']==(day-dt.timedelta(days=1)).isoformat()+'T20:00:00+08:00'
            assert r['end_exclusive']==day.isoformat()+'T20:00:00+08:00'
            assert amount==s['values'][p]==float(rain[i][-1])
            assert rain[i][1:3]==[(day-dt.timedelta(days=1)).strftime('%m/%d/%Y'),'20:00']
            if p:
                assert float(r['POWER_24h_mm'])==pair['rows'][p]['power']
                assert float(r['CHM_minus_POWER_mm'])==pair['rows'][p]['difference']
        assert round(math.fsum(float(a['CHM_mm']) for a in rows),3)==result
        assert '与库中日值一致' in (path/(tag+'.svg')).read_text('utf8')
        assert (path/(tag+'.psd')).read_bytes().count(b'8BIMTySh')>100
        if solver:
            target=Path(tempfile.mkdtemp(dir=w,prefix='rain-check55-'))
            (target/'check.inp').write_text(text,'utf8')
            assert sha(solver)=='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
            subprocess.run([str(solver),'check.inp','check.rpt','check.out'],cwd=target,check=True,timeout=45,stdout=subprocess.PIPE,env=dict(os.environ,TEMP=str(target),TMP=str(target)))
            rpt=(target/'check.rpt').read_text('utf8')
            for key,expect in [('Total Precipitation',result),('Surface Runoff',runoff)]:
                assert float(re.search(key+r'\s+\.+\s+[\d.]+\s+([\d.]+)',rpt)[1])==expect
            assert struct.unpack_from('<ii',(target/'check.out').read_bytes(),-12)==(n*4,0)
        print('CHM',tag,n,'days, rain',result,'mm, runoff',runoff,'mm')
def combined(studio):
    issue,edited,review=studio/'Combined',studio/'CombinedEdits',studio/'CombinedReview'
    pack=manifest(issue/'Placement.json')
    doc=manifest(issue/'Plans/Choices.json')
    assert doc['computed']==doc['generated']==24 and len(doc['selection']['pareto'])==9
    assert len(doc['options'])==3 and doc['methods']==['deseal','rg','mixed']
    assert doc['goal']==dict(peak_pct=0,volume_pct=0)
    mixed=doc['options'][2]
    assert mixed['score']['id']==pack['id'] and mixed['role']=='balanced'
    assert [(z['id'],z['method']) for z in mixed['score']['plan']['rows']]==[('S3','deseal'),('S6','rg')]
    assert mixed['score']['design']['volume_m3']==9960
    first=choice_site.bind(issue/'Plans',studio/'ChoiceBase')
    assert first==json.loads((issue/'ChoiceSite.json').read_bytes())
    moves=json.loads((edited/'Moves.json').read_bytes())
    assert moves['placement_sha256']==sha(issue/'Placement.json') and moves['id']==pack['id']
    for k in ('Moved.skp','Moved.blend'):
        move=moves['files'][k]
        assert sha(edited/k)==move['sha256'] and move['source_sha256']==sha(issue/move['source'])
        assert move['review']['changed']==2 and move['max_coordinate_error_m']<.0001
    second=manifest(review/'Placement.json')
    assert second['review']['changed']==2 and second['id']==pack['id']
    charts=json.loads((review/'Details.json').read_bytes())
    assert charts['original_swmm_reused'] is True
    assert [(q['detail']['id'],q['detail']['kind'],q['detail']['units']) for q in charts['plates']]==[('S3','deseal',0),('S6','rg',3)]
    for name in ('Detail-01','Detail-02','Revised'):
        assert (review/(name+'.psd')).read_bytes().count(b'8BIMTySh')>45
        assert (review/(name+'.pdf')).read_bytes().startswith(b'%PDF-')
    visits=table(studio/'Convergence/study.csv')
    assert len(visits)==28
    assert {(int(v['max_routing_s']),int(v['max_trials'])) for v in visits}=={(1,8),(2,8),(5,8),(5,12),(5,16),(5,24),(5,32)}
    for k,v in zip(['00-Reference.inp']+sorted(doc['proposals']),[doc['selection']['baseline']]+[o['score']['design']for o in doc['options']]):
        rows=[z for z in visits if z['case']==k]
        assert len(rows)==7 and all(float(z['peak'])==v['peak'] and float(z['rain_mm'])==v['rain_mm'] for z in rows)
    print('Mixed measures on S3 and S6, 24 candidates, 9 on the front, 2 native edits, 2 details, 28 checks.')

def check(stage,solve=True):
    stage=Path(stage).resolve()
    db=stage/'Flowline/_internal'
    placement(stage/'Studio')
    combined(stage/'Studio')
    lessons(stage/'Rain2025/Fine',db,db/'engine/swmm5.exe' if solve else None)
if __name__=='__main__':check(sys.argv[1])
