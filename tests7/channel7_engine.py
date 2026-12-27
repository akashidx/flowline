"""Cases emitted by the live JS editor, checked by the local 5.1.010 CLI only."""
import hashlib,json,re,shutil,subprocess,tempfile
from pathlib import Path
from channel7_probe import HERE,probe

def match(rpt,pattern):
    found=re.search(pattern,rpt,re.MULTILINE)
    if not found:raise ValueError(pattern)
    return found.groups()

def main():
    data=json.loads(subprocess.check_output([shutil.which('node'),str(HERE/'channel7.cjs'),'--fixtures'],timeout=10))
    dest=Path(tempfile.mkdtemp(prefix='channel-solver-',suffix='.local',dir=HERE))
    output={}
    print('Results in',dest.name)
    for name,source in data.items():
        rpt=probe(dest,name,source)
        assert '5.1.010' in rpt and 'ERROR ' not in rpt,(name,[l for l in rpt.splitlines() if 'ERROR ' in l][:3])
        assert 'Runoff Quantity Continuity' in rpt and 'Analysis ended on' in rpt
        info={}
        for link in ['P1','P2']:
            transect,*cols=match(rpt,r'^\s*'+link+r'\s+(\S+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+\d+\s+[\d.]+\s*$')
            slope,roughness=map(float,match(rpt,r'^\s*'+link+r'\s+J\d+\s+J\d+\s+CONDUIT\s+[\d.]+\s+([\d.]+)\s+([\d.]+)\s*$'))
            depth,area,radius,width=map(float,cols)
            info[link]=dict(transect=transect,area=area,depth=depth,width=width,slope=slope,roughness=roughness)
        x=info['P1']
        if name=='free':
            assert x['transect']=='CIRCULAR' and x['roughness']==.013
        elif name=='fresh':
            assert (x['width'],x['depth'],x['roughness'])==(12,2.4,.03)
        elif name=='vertical':
            assert (x['area'],x['width'],x['depth'])==(16,8,2)
        else:
            factor=2 if name=='change'else 1
            assert (x['area'],x['width'],x['depth'],x['roughness'])==(20.5*factor,9*factor,4,.031)
            if name in ('both','change'):assert (info['P2']['area'],info['P2']['width'])==(41,18)
            if name=='rename':assert x['transect']==info['P2']['transect']=='Brook7'
            if name=='length':assert abs(x['slope']/output['normal']['P1']['slope']-2)<.001
        info['warnings']=[s.strip() for s in rpt.splitlines() if 'WARNING ' in s]
        info['source_sha256']=hashlib.sha256((dest/name/'model.inp').read_bytes()).hexdigest()
        output[name]=info
        print(name, x['transect'],x['depth'],x['area'],x['width'],x['roughness'],'warnings',len(info['warnings']))
    broken=data['tail'].split('[TAGS]')[0]
    rpt=probe(dest,'endControl',broken)
    assert 'ERROR 113:' in rpt and 'ERROR 119:' in rpt
    output['endControl']={'expected_errors':[113,119]}
    (dest/'measurements.json').write_text(json.dumps(output,indent=2),'utf8')
    print('PASS',len(data),'SWMM inputs and terminal-section negative control')

if __name__=='__main__':main()
