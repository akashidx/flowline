"""Read-only audit of the project's SWMM 5.1 exports. Does not replay or execute reference files.
The only GDI playback is our new, locally composed in-memory vector file.
"""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
import struct,tempfile,json,sys
from exportmap7_test import ex,native_replay,ROOT,Sink

def records(b):
    out=defaultdict(list);i=0
    while i<len(b):
        k,n=struct.unpack_from('<II',b,i)
        assert n>0 and n%4==0 and i+n<=len(b)
        out[k].append(b[i:i+n])
        i+=n
    assert i==len(b) and k==14 and b[40:44]==b' EMF'
    return out

def poly16(r):
    n,=struct.unpack_from('<I',r,24)
    return [struct.unpack_from('<hh',r,28+i*4) for i in range(n)]

def centroid(r):
    l,t,u,b=struct.unpack_from('<4i',r,8)
    return ((l+u)/2,(t+b)/2)

def max_displacement(old,new,scale):
    assert len(old)==len(new)
    return max(abs(a-b*f) for p,q in zip(old,new) for a,b,f in zip(p,q,scale))

def compare_emf(src,other):
    # Reference units are the 508 x 401 full-extent view. Our GDI writer uses a 4x logical window.
    a,b=records(src),records(other)
    l,t,r,z=struct.unpack_from('<iiii',src,8)
    assert (l,t,r,z)==(0,0,507,400)
    w,h=struct.unpack_from('<ii',b[9][0],8)
    factor=(508/w,401/h)
    polys=[poly16(r) for r in b[86]]
    segments=[poly16(r) for r in b[87]]
    assert len(a[86])==12 and len(polys)==25 and len(segments)==25
    assert all(len(p)==2 for p in segments)
    assert any(struct.unpack_from('<III',r,12)==(2,0,3) for r in b[39]) # hatched brush
    flatten=lambda groups:[p for group in groups for p in group]
    oldareas=flatten(poly16(r)for r in a[86])
    newareas=flatten(polys[0:24:2])
    assert len(oldareas)==len(newareas)==61
    newmarks=[tuple(sum(x)/4 for x in zip(*s)) for s in polys[1:24:2]]
    starts=[struct.unpack_from('<ii',r,8)for r in a[27][1:]]
    ends=[struct.unpack_from('<ii',r,8)for r in a[54]]
    assert len(starts)==len(ends)==22
    # 12 outlet connections, then 10 complete conduits in Session.inp.
    paths=list(zip(starts,ends))
    metrics={
      'boundary':max_displacement(oldareas,newareas,factor),
      'area_marker':max_displacement(list(map(centroid,a[43])),newmarks,factor),
      'outlet_connection':max_displacement(flatten(paths[:12]),flatten(segments[:12]),factor),
      'link':max_displacement(flatten(paths[12:]),flatten(segments[12:22]),factor),
      'junction':max_displacement(list(map(centroid,a[42])),list(map(centroid,b[42])),factor),
    }
    assert len(a[42])==len(b[42])==11
    assert max(metrics.values())<1.5,metrics
    assert not set(b)&{76,77,78,79,80,81,114,116}
    return {k:round(v,4) for k,v in metrics.items()}

def run():
    home=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parents[1]/'gui-ds3fvcgq'
    temp=Path(tempfile.mkdtemp(prefix='map-reference-',suffix='.local',dir=ROOT))
    session=(home/'Session.inp').read_text('utf-8-sig')
    baseline=(home/'Baseline.inp').read_text('utf-8-sig')
    report={'root':temp.name,'session_missing':['Out1','P11'],'hashes':{}}
    for ext in ('map','dxf','emf'):
        ref=(home/('Spatial.'+ext)).read_bytes()
        original=dict(text=baseline,format=ext,classic=True)
        config=dict(original,text=session)
        complete=ex.Drawing(original)
        assert complete.counts['nodes']==12 and complete.counts['links']==11
        assert not complete.omitted
        d=ex.Drawing(config)
        assert set(d.omitted)=={'OUTFALLS · Out1','CONDUITS · P11'}
        sink=Sink(temp)
        try:ex.dispatch(sink,dict(config,op='save'))
        except ValueError:pass
        else:raise AssertionError('No missing-coordinate acknowledgement')
        assert not sink.pick
        result=ex.dispatch(sink,dict(config,op='save',allowPartial=True))
        actual=(temp/result['file']).read_bytes()
        if ext=='emf':
            report['emf_max_axis_displacement_ref_pixels']=compare_emf(ref,actual)
            native_replay(actual,762).save(temp/'Our-native-render.png')
        else:
            assert ref==actual
            report['hashes'][ext]=dict(bytes=len(actual),sha256=sha256(actual).hexdigest())
    text=baseline+'\n[VERTICES]\nP1 123.1234567 345.0000002\n[LABELS]\n120 149 "Site 中文" "" "Arial" 12 YES NO\n'
    for k in ('open','solid','square'):
        d=ex.Drawing(dict(text=text,format='dxf',classic=True,symbol=k))
        b=d.render().decode('ascii')
        assert 'Nodes' in b and 'Labels' in b and r'\U+4E2D\U+6587' in b and '1.23123456700000E+0002' in b
        if k=='open':assert b.count('\nCIRCLE\r')==12
        if k=='solid':assert b.count('\nPOLYLINE\r')==22
        if k=='square':assert b.count('\nSOLID\r')==11
    b=ex.Drawing(dict(text=text,format='map',classic=True)).render().decode('utf8')
    assert '123.1234567' in b and '345.0000002' in b and 'Site 中文' in b and 'Out1' in b
    (temp/'audit.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    print(json.dumps(report))
if __name__=='__main__':run()
