"""Offline integrity and geometry check for the bundled Brookside worked example."""
from pathlib import Path
import sys,struct,hashlib,json,csv,math,itertools,collections

def lines(file):
    rows=iter(file.read_text('ascii').splitlines())
    pairs=list(zip(rows,rows))
    assert pairs[-1]==('0','EOF') and ('9','$INSUNITS') in pairs and pairs[pairs.index(('9','$INSUNITS'))+1]==('70','6')
    by_layer=collections.defaultdict(list)
    for i,pair in enumerate(pairs):
        if pair!=('0','LWPOLYLINE'):continue
        parts=list(itertools.takewhile(lambda x:x[0]!='0',pairs[i+1:]))
        one=dict(parts)
        assert one['70']=='1'
        vertices=[(k,float(v)) for k,v in parts if k in ('10','20','30')]
        assert [k for k,v in vertices]==['10','20']*int(one['90'])
        by_layer[one['8']].append([(x,y) for (_,x),(_,y) in zip(vertices[::2],vertices[1::2])])
    return by_layer

def check(folder):
    f=Path(folder)
    doc=json.loads((f/'Choices.json').read_bytes())
    assert set(p.name for p in f.iterdir())==set(doc['files'])|{'Choices.json'}
    assert len(doc['files'])==11 and doc['schema']=='Flowline.search/1' and 'ticket' not in doc
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in f.iterdir() if p.name!='Choices.json'}
    assert hashes==doc['files'] and hashes['00-Reference.inp']==doc['source_sha256']
    assert doc['capacity']['protected']==['S1'] and doc['capacity']['caps_m2']=={'S2':50}
    assert doc['budget_m2']==800 and doc['setback_m']==1 and not doc['volume_only']
    assert doc['computed']==doc['generated']==len(doc['trials'])==16 and len(doc['selection']['pareto'])==6
    assert doc['hydraulic']['audit']['ok'] and doc['hydraulic']['audit']['not_converging_pct']==.42
    q=doc['timeseries']
    base=doc['selection']['baseline']
    assert base['step_s']==300 and base['n']==len(q['baseline'])==47
    assert max(q['baseline'])==base['peak'] and round(base['peak'],2)==3275.84 and round(base['volume_m3'])==10060
    layers=lines(f/'Footprints.dxf')
    assert len(layers['FL_PROTECT'])==1 and len(layers['FL_SITE'])==11
    assert layers['FL_PROTECT'][0]==list(map(tuple,doc['map']['rings']['S1']))
    def table(name):
        with (f/name).open('r',encoding='utf-8-sig',newline='') as stream:return list(csv.DictReader(stream))
    m=table('Measures.csv')
    fp=table('Footprints.csv')
    assert len(m)==4 and len(fp)==32 and len(doc['options'])==3
    expect=[('peak','deseal',3260.01,10030,{'S2':50,'S3':750}),
            ('volume','rg',3269.93,9880,{'S6':800}),('least_area','deseal',3272.39,10050,{'S6':200})]
    for n,(o,(role,kind,pk,vol,areas)) in enumerate(zip(doc['options'],expect),1):
        proposal=f'{n:02}-{role}.inp'
        layer=f'FL_{n:02}_{kind.upper()}'
        score=o['score']
        assert score['id']==doc['proposals'][proposal] and score['input_sha256']==hashes[proposal]
        assert score['kind']==kind and score['eligible'] and o['role']==role and o['hydraulic']['audit']['ok']
        assert (n!=3)==score['volume_resolved']
        curve=q['designs'][score['id']]
        result=score['design']
        assert len(curve)==47 and max(curve)==result['peak'] and round(result['peak'],2)==pk
        assert result['rain_mm']==base['rain_mm'] and round(result['volume_m3'])==vol
        assert {r['catchment']:round(float(r['area_m2'])) for r in m if r['file']==proposal}==areas
        assert math.isclose(sum(areas.values()),score['area_m2'],abs_tol=.001)
        for r in o['layout']['rows']:
            assert r['id'] in areas and len(r['parts'])==1
            verts=list(map(tuple,r['parts'][0]['xy']))
            assert verts in layers[layer]
            tab=[v for v in fp if v['layer']==layer and v['catchment']==r['id']]
            assert [(float(v['x_m']),float(v['y_m'])) for v in tab]==verts
            area=abs(math.fsum(x*y1-x1*y for (x,y),(x1,y1) in zip(verts,verts[1:]+verts[:1])))/2
            assert math.isclose(area,areas[r['id']],abs_tol=.001) and area<=areas[r['id']]+1e-6
            assert all(abs(float(v['part_area_m2_repeated'])-area)<1e-6 for v in tab)
    assert sum(map(len,layers.values()))==16
    assert (f/'Choices.psd').read_bytes().count(b'8BIMTySh')==doc['text_layers']>85
    assert struct.unpack('>II',(f/'Choices.png').read_bytes()[16:24])==(2480,1754)
    print('Alternatives OK',len(fp),'vertices, 16 closed polylines,',doc['text_layers'],'editable text records')
if __name__=='__main__':check(sys.argv[1])
