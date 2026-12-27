"""Exercise SVG copies from live Flowline components without accessing the clipboard or a printer."""
from pathlib import Path
import sys,tempfile,struct,json,io,traceback
import map7_view as host
from map7_view import UI,ROOT,APP,read
from exportmap7_test import native_replay,bbox
from results import Out
import vector7
from PIL import Image,ImageChops,ImageStat
import resvg_py

CHECK=r"""
window.testMap=async function(language,tab){
 const wait=()=>new Promise(r=>setTimeout(r,135));
 lang=language;
 window.api=async(k,a)=>{
   if(k==='slice')return actual.slices[a.kind+'/'+a.index+'/'+a.var];
   if(k==='series')return actual.series[a.kind+'/'+a.id+'/'+a.var];
   return null
 };
 applyData({text:sample,name:'Brookside.inp',path:''});
 runData=actual;meta=actual.meta;
 cart.index=1;navigate('map');await wait();
 Flow7Map.route(88);const fill=document.querySelector('#m7fill');fill.value='cross';fill.dispatchEvent(new Event('input'));
 document.querySelector('#m7apply').click();
 for(let n of [55,56,57,58])Flow7Map.route(n);
 await wait();
 const map=Flow7Print.capture('map').vector;
 if((map.match(/08:10:00/g)||[]).length!==1||map.includes('width="18" height="11"'))throw Error('extraneous legend or time');
 navigate('results',{kind:'sub',id:'S6',var:4});await wait();
 const chart=Flow7Print.capture('chart').vector;
 const current=Flow7Figures.cloneChart(document.querySelector('.rs-chart svg'),'S6 · Runoff').outerHTML;
 document.querySelector('.rs-tabs button[data-tab=profile]').click();await wait();
 const profile=Flow7Print.capture('chart').vector;
 if(problem.length)throw Error(problem.join(' '));
 window.results7={language,map,chart,profile,current}
}
"""
def make():
    base=host.make_page().split('<script>'+host.CHECK)[0]
    scripts=''.join('<script>'+read(UI/(k+'.js'))+'</script>' for k in ['mapstudio7','print7','figures7','results'])
    return base+scripts+'<script>window.actual='+json.dumps(data)+';'+CHECK+'</script></body></html>'

def check(home,name,svg):
    raw=vector7.emf(svg)
    off=0;types=[]
    while off<len(raw):
        k,n=struct.unpack_from('<II',raw,off)
        assert n>=8 and n%4==0
        types.append(k);off+=n
    assert off==len(raw) and types[-1]==14 and 84 in types and 59 in types
    assert not set(types)&{76,77,78,79,80,81,114,116}
    (home/(name+'.emf')).write_bytes(raw)
    image=native_replay(raw,1100)
    assert bbox(image)
    image.save(home/(name+'.png'))
    # Independent local software rendering, system fonts are test-only.
    try:
        src=Image.open(io.BytesIO(resvg_py.svg_to_bytes(svg_string=svg))).convert('RGBA')
        b=Image.new('RGB',src.size,'white');b.paste(src,mask=src.getchannel('A'))
        b=b.resize(image.size)
        b.save(home/(name+'-compare.png'))
        mae=max(ImageStat.Stat(ImageChops.difference(image,b)).mean)
        assert mae<50,mae
    except ImportError:mae=0
    print(name,len(raw),len(types),'records',types.count(84),'text calls',round(mae,2),'mean abs. RGB')

def main():
    global data
    home=Path(tempfile.mkdtemp(prefix='vector7-',suffix='.local',dir=ROOT))
    print('root',home.name)
    if '--solve' in sys.argv:
        from channel7_probe import probe
        report=probe(home,'fresh',read(APP/'examples/Brookside.inp'));assert '5.1.010' in report
        path=home/'fresh'
    else:path=sorted(ROOT.glob('map-solver-*.local/fresh'),key=lambda p:p.stat().st_mtime)[-1]
    out=Out(path/'model.out')
    data=dict(meta=out.meta,report=(path/'model.rpt').read_text('latin1'),
      slices={f'{k}/{n}/{v}':out.slice(n,k,v) for k in ('sub','node','link') for n in (0,1) for v in range(len(out.meta['vars'][k]))},
      series={f'{k}/{i}/{v}':out.series(k,i,v) for k,i,v in [('sub','S6',4),('sub','S1',4),('node','J1',0)]})
    cases=[('zh',1430,870,'copy'),('en',1200,780,'copy')]
    def run():host.run(prefix='vector-view-',cases=cases,source_factory=make)
    thread=host.Thread(host.ThreadStart(run));thread.SetApartmentState(host.ApartmentState.STA)
    thread.Start();thread.Join(60000)
    for result in host.results:
        if 'error' in result:raise AssertionError(result['error']+' '+result.get('stack',''))
        for name in ['map','chart','profile','current']:
            svg=result[name]
            if name=='map':assert svg.count('data-f7legend=')==4
            (home/(name+'-'+result['language']+'.svg')).write_text(svg,encoding='utf8')
            check(home,name+'-'+result['language'],svg)
    assert len(host.results)==2
    check(home,'arcs','<svg viewBox="0 0 400 200"><path stroke="red" stroke-dasharray="5 3" fill="none" d="M30 30q90 120 100 40t75 33a35 42 27 1 0 122 0"/><text x="45" y="138">J8 · 径流</text></svg>')
    for bad in ['<image href="file:///untrusted"/>','<script/>','<use href="#A"/>','<rect fill="url(https://invalid/)"/>','<path d="M 0 2 D"/>','<g transform="scale(NaN)"/>','<foreignObject/>','<path d="M 10 10" stroke="url(#external)"/>']:
        try:vector7.emf('<svg width="300" height="200">'+bad+'</svg>')
        except ValueError:continue
        raise AssertionError('invalid input accepted')
    print('PASS reject eight malformed or non-vector inputs')
if __name__=='__main__':main()
