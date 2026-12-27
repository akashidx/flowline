"""Isolated checks for five exports. No file dialog, external app, or engine."""
from __future__ import annotations
from pathlib import Path
import base64
import io
import json
import re
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image,ImageChops,ImageStat

ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app'
sys.path.insert(0,str(APP))
import dxf_import
import exportmap7 as ex

def native_replay(data,w=1440):
    """Use Windows' reader and a memory bitmap, no desktop or printers."""
    import ctypes as ct
    from ctypes import wintypes as wt
    import struct
    from PIL import Image
    H,I,P=ct.c_void_p,ct.c_int,ct.c_void_p
    dll=ct.WinDLL('gdi32')
    def bind(k,result,*args):
        f=getattr(dll,k);f.restype=result;f.argtypes=args
        return f
    meta=bind('SetEnhMetaFileBits',H,I,P)(len(data),ct.create_string_buffer(data))
    assert meta
    dc=bind('CreateCompatibleDC',H,H)(None)
    assert dc
    get_header=bind('GetEnhMetaFileHeader',I,H,I,P)
    header=ct.create_string_buffer(108)
    assert get_header(meta,108,header)>=88
    x,y,l,b=struct.unpack_from('<4i',header.raw,24)
    h=round(w*(b-y)/(l-x))
    assert max(b-y,l-x)==22000
    bitmap=ct.create_string_buffer(struct.pack('<IiiHHIIiiII',40,w,-h,1,32,0,0,0,0,0,0))
    bits=ct.c_void_p()
    bm=bind('CreateDIBSection',H,H,P,I,ct.POINTER(P),H,I)(dc,bitmap,0,ct.byref(bits),None,0)
    assert bm
    select=bind('SelectObject',H,H,H)
    old=select(dc,bm)
    try:
        ct.memset(bits,255,w*h*4)
        assert bind('PlayEnhMetaFile',I,H,H,P)(dc,meta,ct.byref(wt.RECT(0,0,w,h)))
        bind('GdiFlush',I)()
        return Image.frombytes('RGB',(w,h),ct.string_at(bits,w*h*4),'raw','BGRX')
    finally:
        select(dc,old)
        bind('DeleteObject',I,H)(bm)
        bind('DeleteDC',I,H)(dc)
        bind('DeleteEnhMetaFile',I,H)(meta)


class Sink:
    def __init__(self,root):
        self.root=root
        self.path=None
        self.pick=False
        self.cancel=False

    def _ask(self,ext,label,name):
        self.pick=True
        assert ext in ex.FORMATS and name=='Flowline-Map.'+ext
        if self.cancel:return None
        return self.path or self.root/name

def reject(fn):
    try:fn()
    except ValueError:return True
    raise AssertionError('Invalid data should have been refused')

def entities(raw):
    # Parse the actual DXF records separately, including layers, handles and entity payloads.
    rows=raw.decode('utf8').splitlines()
    assert len(rows)%2==0 and rows[-2:]==['0','EOF']
    items=list(zip(map(int,rows[::2]),rows[1::2]))
    handles=[int(v,16) for k,v in items if k==5]
    assert len(set(handles))==len(handles)
    assert (9,'$ACADVER') in items and (1,'AC1021') in items
    assert (2,'ENTITIES') in items
    data=items[items.index((2,'ENTITIES'))+1:]
    records=[]
    for key,text in data:
        if not key and text=='ENDSEC':break
        if not key:
            records.append({'kind':text})
        else:
            records[-1].setdefault(key,[]).append(text)
    for row in records:
        assert row[330]==['1F'] and row[100][0]=='AcDbEntity' and len(row[8])==1
    return records

def bbox(im):
    return ImageChops.difference(im,Image.new('RGB',im.size,'white')).getbbox()

def emf_check(raw,png,label):
    assert raw[40:44]==b' EMF' and struct.unpack_from('<I',raw,48)[0]==len(raw)
    types=[]
    off=0
    while off<len(raw):
        kind,n=struct.unpack_from('<II',raw,off)
        assert n>=8 and n%4==0
        types.append(kind)
        off+=n
    assert off==len(raw) and types[-1]==14 and len(types)==struct.unpack_from('<I',raw,52)[0]
    assert 84 in types and label.encode('utf-16-le') in raw
    assert not (set(types)&{76,77,78,79,80,81,114,116}) # No bitmap/blit-based map.
    replay=native_replay(raw)
    ref=Image.open(io.BytesIO(png)).convert('RGB')
    assert ref.size==replay.size
    box1,box2=bbox(replay),bbox(ref)
    err=max(abs(a-b) for a,b in zip(box1,box2))
    mae=ImageStat.Stat(ImageChops.difference(replay,ref)).mean
    assert err<=6 and max(mae)<8,(box1,box2,mae)
    return replay,dict(records=len(types),box=box1,reference_box=box2,edge_error_px=err,mean_abs_rgb=mae)

def smoke(root):
    sink=Sink(root)
    inp=(APP/'examples/Brookside.inp').read_text('utf8')
    label='雨水花园 & Garden <A>'
    src=inp+'\n[VERTICES]\nP1 350.125 503.5\n[LABELS]\n105 654 "'+label+'" "" "Arial" 10 0 0\n[BACKDROP]\nFILE "hidden-source-image.jpg"\n'
    stats={'output':root.name,'examples':{},'files':{},'dxfChecks':{}}
    for p in sorted((APP/'examples').glob('*.inp')):
        model=p.read_text('utf-8-sig')
        d=ex.Drawing(dict(text=model,format='map'))
        assert not d.omitted and not d.orphans,(p.name,d.omitted,d.orphans)
        assert d.as_map().isascii() and '[BACKDROP]' not in d.as_map().decode()
        stats['examples'][p.name]=d.info()['counts']

    files={}
    for fmt in ex.FORMATS:
        sink.pick=False
        a=dict(text=src,format=fmt,op='preview',ids=True,width=1440)
        pre=ex.dispatch(sink,a)
        assert not sink.pick and pre['bounds'][0]==74 and pre['unit']=='METERS'
        assert pre['counts']==dict(nodes=12,links=11,labels=1,gages=1,areas=12)
        xml=ET.fromstring(base64.b64decode(pre['preview'].split(',')[1]))
        assert label in ''.join(xml.itertext())
        assert xml.find('.//{*}script') is None and xml.find('.//{*}image') is None
        groups=[x.get('id') for x in xml.findall('.//{*}g')]
        assert len(groups)==len(set(groups))
        out=ex.dispatch(sink,dict(a,op='save'))
        assert sink.pick
        raw=(root/out['file']).read_bytes()
        assert len(raw)==out['size'] and b'hidden-source-image' not in raw
        files[fmt]=raw
        stats['files'][fmt]=len(raw)
        reject(lambda:ex.dispatch(sink,dict(a,op='save')))
        assert (root/out['file']).read_bytes()==raw
    txt=files['map'].decode('utf8')
    assert re.findall(r'^\[(\w+)\]',txt,re.M)==['MAP','COORDINATES','VERTICES','POLYGONS','SYMBOLS','LABELS']
    assert label in txt and 'P1\t350.125\t503.5' in txt
    assert 'J1\t287\t496' in txt and 'UNITS\tMETERS' in txt and '[OPTIONS]' not in txt
    assert [s for s in txt.splitlines() if s.startswith('P1\t')]==['P1\t350.125\t503.5']
    assert files['svg'].count(b'<text ')==37 and label in ''.join(ET.fromstring(files['svg']).itertext())
    replay,stats['emf']=emf_check(files['emf'],files['png'],label)
    replay.save(root/'EMF-native-replay.png')
    for symbol,shape in [('open','CIRCLE'),('solid','LWPOLYLINE'),('square','SOLID')]:
        path=root/(symbol+'.dxf')
        sink.path=path
        ex.dispatch(sink,dict(text=src,format='dxf',op='save',symbol=symbol,ids=True))
        records=entities(path.read_bytes())
        nodes=[e for e in records if e[8]==['JUNCTIONS']]
        assert len(nodes)==11 and all(e['kind']==shape for e in nodes)
        if symbol=='solid':assert all(e[42]==['1','1'] and float(e[43][0])>0 for e in nodes)
        if symbol=='open':assert nodes[0][10]==['287'] and nodes[0][20]==['496']
        if symbol=='square':assert all(13 in e and 23 in e for e in nodes)
        links=[e for e in records if e[8]==['CONDUITS']]
        assert len(links)==11 and links[0][10]==['287','350.125','455'] and links[0][20]==['496','503.5','498']
        assert [e[1] for e in records if e[8]==['LABELS']]==[[label]]
        probe=dxf_import.probe(path)
        assert probe['insunits']==6
        checked=dxf_import.read_dxf(path,['SUBCATCHMENTS'],label_layers=['ID_SUBCATCHMENTS'])
        assert checked['cad']['labelsMatched']==12 and checked['cad']['areaM2']==290428
        assert sorted(z['name'] for z in checked['zones'])==sorted('S'+str(i) for i in range(1,13))
        stats['dxfChecks'][symbol]=dict(area_m2=checked['cad']['areaM2'],ids=12,junctions=11,links=11,shape=shape)
    noids=entities(ex.Drawing(dict(text=src,format='dxf')).render())
    assert [e[1] for e in noids if e['kind']=='TEXT']==[[label]]
    us=(APP/'examples/LID-US.inp').read_text('utf-8-sig')
    uspath=root/'feet.dxf'
    uspath.write_bytes(ex.Drawing(dict(text=us,format='dxf')).render())
    assert dxf_import.probe(uspath)['insunits']==2
    assert dxf_import.read_dxf(uspath,['SUBCATCHMENTS'])['cad']['zoneCount']==8
    geo=inp.replace('Units Meters','Units Degrees')
    gp=root/'degrees.dxf';gp.write_bytes(ex.Drawing(dict(text=geo,format='dxf')).render())
    assert dxf_import.probe(gp)['insunits']==0 and dxf_import.probe(gp)['unitRequired']
    for width in (1440,2560,4096):
        img=ex.Drawing(dict(text=us,format='png',width=width))
        actual=Image.open(io.BytesIO(img.render())).size
        assert tuple(img.info()['pixels'])==actual and max(actual)==width
    for project in ('[TITLE]\nBlank',src+'\n[JUNCTIONS]\nj1 0 3',src+'\n[LABELS]\n1 2 "Unclosed\n'):
        reject(lambda:ex.Drawing(dict(text=project,format='dxf')))
    for patch in [dict(format='inp'),dict(op='open'),dict(symbol='circle'),dict(ids=1),
                  dict(width=1),dict(layers=[]),dict(layers=['OTHER'])]:
        reject(lambda:ex.dispatch(sink,{**dict(text=src,format='dxf',op='preview'),**patch}))
    bad=src.replace('J1  287  496','J1  NaN  496')+'\n[COORDINATES]\nUnused 20 20\n'
    a=dict(text=bad,format='dxf',op='preview')
    skipped=ex.dispatch(sink,a)
    assert skipped['skipped']==2 and skipped['orphans']==1,skipped['examples']
    sink.pick=False
    reject(lambda:ex.dispatch(sink,dict(a,op='save')))
    assert not sink.pick
    sink.path=root/'partial.dxf'
    ex.dispatch(sink,dict(a,op='save',allowPartial=True))
    assert sum(e[8]==['CONDUITS'] for e in entities(sink.path.read_bytes()))==10
    sink.cancel=True
    assert ex.dispatch(sink,dict(text=inp,format='dxf',op='save')) is None
    return stats

if __name__=='__main__':
    folder=Path(tempfile.mkdtemp(prefix='exportmap-check-',suffix='.local',dir=ROOT))
    result=smoke(folder)
    (folder/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps(result,ensure_ascii=False))
