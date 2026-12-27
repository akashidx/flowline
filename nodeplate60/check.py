"""Local Station plate QA. Reads archived RPT and OUT only. Never starts a solver."""
from pathlib import Path
import sys,re,tempfile,json,copy
D=Path(__file__).resolve().parent
W=D.parent
sys.path[:0]=[str(D),str(W/'app')]
from results import Out
import node_plate as np


def example():
    def get(root,a,b):
        p=W/'test'/root/f'save{b}-route{a}'
        report=(p/'model.rpt').read_text('utf8')
        out=Out(p/'model.out')
        q=out.series('node','J8',5)
        d=out.series('node','J8',0)
        peak=re.search(r'^\s*J8\s+[\d.]+\s+([\d.]+)\s+(\d+)\s+(\d+:\d+)',report,re.M)
        depth=re.search(r'^\s*J8\s+JUNCTION\s+[\d.]+\s+([\d.]+)\s+',report,re.M)
        nc=re.search(r'Percent Not Converging\s*:\s*([\d.]+)',report)
        err=re.findall(r'Continuity Error \(%\)\s+\.+\s*([-\d.]+)',report)
        return dict(peak=float(peak[1]),saved=max(q),depth=float(depth[1]),saved_depth=max(d),
                    time=peak[2]+' '+peak[3],nonconverging=float(nc[1]),error=float(err[-1])),q
    rows=[]
    for route,save in [(5,300),(5,5),(2,2),(1,1)]:
        a,va=get('trace60-0xjaeseh',route,save)
        b,vb=get('trace60-7vrjmvtp',route,save)
        rows.append(dict(routing=route,report=save,base=a,design=b,delta=round(b['peak']-a['peak'],2)))
    assert [r['delta'] for r in rows]==[.71,.71,-.36,-.2]
    assert va.index(max(va))==359 and vb.index(max(vb))==358
    return dict(node='J8',event='03-front',choice='52fd8bd113e438e9',flow='LPS',unit='L/s',length='m',
                status='flip',rows=rows,traces=dict(start='2024-07-16T08:00:01',step=1,base=va,design=vb))


def tests(source):
    yield 'actual',source
    for n in [1,2,3,4]:
        for layout in (False,True):
            data=copy.deepcopy(source)
            data['rows']=data['rows'][-n:]
            data['status']='uncertain' if n==1 else 'down' if n==2 else data['status']
            if not layout:
                data['choice']='';data['status']='single'
                for r in data['rows']:r.update(design=None,delta=None)
                data['traces']['design']=None
            yield f'probe-{n}-{int(layout)}',data
    d=copy.deepcopy(source)
    d['rows']=d['rows'][:-1]
    d['traces']['step']=2
    yield 'two-second-layout',d
    d=copy.deepcopy(source)
    for r in d['rows']:
        r.update(delta=0)
        for key in ['base','design']:r[key].update(peak=0,saved=0,time='')
    d.update(status='tie')
    d['traces'].update(base=[0.]*10,design=[0.]*10)
    yield 'dry',d
    d=copy.deepcopy(source)
    d['traces']['design']=[0]*104+d['traces']['design'][:-104]
    d['traces']['start']='2024-07-16T23:53:45'
    yield 'split',d
    d=copy.deepcopy(source)
    d.update(event='This is a very long event name to inspect overflow in the English sheet',node='Peak monitoring chamber 05',unit='ft³/s',length='ft')
    d['traces']['base']=[0.001]*12
    d['traces']['design']=[0]*12
    yield 'long',d


def inspect(s):
    boxes=[]
    from PIL import ImageFont
    from sheet import FONTS
    faces=[ImageFont.truetype(str(FONTS/k),200) for k in ('msyh.ttc','msyhbd.ttc')]
    for typ,(x,y,v,size,b,align),_,_,_ in s.groups['07 Type']:
        f=faces[b];scale=size/200
        x-=f.getlength(v)*scale*{'start':0,'end':1,'middle':.5}[align]
        l,t,r,b=f.getbbox(v,anchor='ls')
        box=(x+l*scale,y+t*scale,x+r*scale,y+b*scale)
        if not (0<box[0]<box[2]<1680 and 0<box[1]<box[3]<1188 and size>=13):raise AssertionError((box,v))
        for c,u in boxes:
            xover=min(c[2],box[2])-max(c[0],box[0]);yover=min(c[3],box[3])-max(c[1],box[1])
            if xover>.35 and yover>.35:raise AssertionError(('Overlap',u,v,c,box))
        boxes.append((box,v))
    return len(boxes)


def verify(base,stem='Station'):
    import xml.etree.ElementTree as ET
    sys.path.append(str(W/'testdeps'))
    from psd_tools import PSDImage
    from pypdf import PdfReader
    from PIL import Image,ImageChops,ImageStat
    ps=PSDImage.open(base/(stem+'.psd'))
    svg=list(ET.fromstring((base/(stem+'.svg')).read_bytes()).iter('{http://www.w3.org/2000/svg}text'))
    assert ps[-1].name=='07 Type'
    assert [v.text for v in ps[-1]]==[v.text for v in svg]
    assert not any('…' in v.text for v in svg)
    error=max(max(abs(layer.transform[4]*1680/ps.width-float(x.attrib['x'])),
                  abs(layer.transform[5]*1188/ps.height-float(x.attrib['y']))) for layer,x in zip(ps[-1],svg))
    assert error<.002,error
    with Image.open(base/(stem+'.png')) as preview:
        assert preview.size==(2480,1754)
        diff=ImageChops.difference(ps.topil().convert('RGB'),preview.convert('RGB'))
        mean=max(ImageStat.Stat(diff).mean)
        assert mean<.15,mean
    pdf=PdfReader(base/(stem+'.pdf'))
    box=pdf.pages[0].mediabox
    assert len(pdf.pages)==1 and abs(float(box.width)*25.4/72-420)<.001 and abs(float(box.height)*25.4/72-297)<.001
    print(base.name,'PSD vs SVG offset',round(error,6),'preview MAE',round(mean,5),flush=True)


if __name__=='__main__':
    folder=Path(tempfile.mkdtemp(prefix='audit-',dir=D));print(folder.name,flush=True)
    source=example() if '--report' not in sys.argv else json.loads(Path(sys.argv[sys.argv.index('--report')+1]).read_bytes())
    for title,case in tests(source):
        for lang in ('zh','en'):
            name=title+'-'+lang;s=np.overview(case,lang)
            with s.pixels(102) as im:im.save(folder/(name+'.png'))
            n=inspect(s)
            if title=='actual' and '--full' in sys.argv:
                base=folder/lang;base.mkdir()
                np.write(base,case,lang)
                verify(base)
            print(name,n,flush=True)
        if '--report' in sys.argv:break

