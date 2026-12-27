"""Re-run just the four shipped Brookside inputs. Check raw system floats and balances independently."""
from pathlib import Path
import csv,tempfile,struct,re,json,sys,subprocess,os,hashlib
from check_concept54 import check
w=Path(__file__).resolve().parent
sha='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
def replay(f,engine):
    check(f)
    (w/'test').mkdir(exist_ok=True)
    root=Path(tempfile.mkdtemp(prefix='replay54-',dir=w/'test'))
    data=json.loads((f/'Choices.json').read_bytes())
    print(root,flush=True)
    results={}
    for inp in sorted(f.glob('*.inp')):
        key=data['proposals'].get(inp.name)
        curve=data['timeseries']['designs'][key] if key else data['timeseries']['baseline']
        score=(next(o['score']['design'] for o in data['options'] if o['score']['id']==key)
              if key else data['selection']['baseline'])
        tmp=root/inp.stem
        tmp.mkdir()
        raw=inp.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=data['files'][inp.name]:raise RuntimeError('input mismatch')
        if re.search(br'(?im)^\s*(?:TEMPDIR|\[FILES\])|\sFILE\s',raw):raise RuntimeError('unexpected dependency')
        (tmp/'audit.inp').write_bytes(raw)
        if hashlib.sha256(engine.read_bytes()).hexdigest()!=sha:raise RuntimeError('unverified engine')
        subprocess.run([str(engine),'audit.inp','audit.rpt','audit.out'],cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp)),check=True,timeout=20)
        binary=(tmp/'audit.out').read_bytes()
        _,_,offset,n,err,magic=struct.unpack_from('<6i',binary,-24)
        assert n==47 and err==0 and struct.unpack_from('<3i',binary)==(magic,51000,4)  # OUT format number, independent of build 5.1.010
        # System variable codes are directly before the start serial and step.
        assert struct.unpack_from('<i',binary,offset-4)[0]==300
        count=next(c for c in range(12,25) if struct.unpack_from(f'<{c+1}i',binary,offset-12-4*(c+1))==tuple([c]+list(range(c))))
        stride,remain=divmod(len(binary)-24-offset,n)
        assert remain==0 and stride>count*4
        values=[struct.unpack_from('<f',binary,offset+(k+1)*stride-4*(count-4))[0] for k in range(n)]
        assert values==curve and max(values)==score['peak']
        rpt=(tmp/'audit.rpt').read_text('utf-8',errors='replace')
        hyd=rpt.split('Runoff Quantity Continuity',1)[1].split('Continuity Error',1)[0]
        assert 'hectare-m' in hyd
        vol=float(re.search(r'(?m)^\s*Surface Runoff\s+\.+\s+([\d.]+)',hyd).group(1))*10000
        assert abs(vol-score['volume_m3'])<1.e-6
        print(inp.name,n,max(values),round(vol),flush=True)
        results[inp.name]={'periods':n,'peak_lps':max(values),'volume_m3':round(vol),'raw_match':True}
    assert len(results)==4
    (root/'verified.json').write_text(json.dumps(results,indent=2),'utf-8')
if __name__=='__main__':
    if len(sys.argv)>1:
        stage=Path(sys.argv[1]).resolve()
        replay(stage/'Studio/Alternatives',stage/'Flowline/_internal/engine/swmm5.exe')
    else:replay(Path((w/'last-concept.txt').read_text('utf-8').strip()),w/'app/engine/swmm5.exe')
