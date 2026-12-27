"""Collect the ARCH catalogue from the verified 5.1.010 engine in SI and US units."""
from pathlib import Path
import hashlib,subprocess,tempfile,re,json,csv
HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
ENGINE=APP/'engine/swmm5.exe'
TARGET=APP/'ui/arch7.js'
HASH='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
ROW=re.compile(r'^\s*P1\s+ARCH\s+([\d.]+)\s+([\d.]+)\s+[\d.]+\s+([\d.]+)\s+1\s+[\d.]+\s*$',re.MULTILINE)
def run():
    if hashlib.sha256(ENGINE.read_bytes()).hexdigest()!=HASH:raise ValueError('Unexpected solver')
    base=(APP/'examples/Brookside.inp').read_text('ascii').replace('INPUT NO','INPUT YES').replace('END_TIME             12:00:00','END_TIME             08:10:00')
    base=base.replace('P1  CIRCULAR  0.75  0  0  0  1','P1  ARCH  %CODE%  0  0  0  1')
    assert '%CODE%' in base and 'INPUT YES' in base
    root=Path(tempfile.mkdtemp(prefix='arch-engine-',suffix='.local',dir=HERE))
    print(root.name,flush=True)
    rows=[]
    for code in [*range(0,113),127,128,150,200,255,256,999]:
        rec=[code]
        for unit in ('LPS','CFS'):
            text=base.replace('%CODE%',str(code)).replace('FLOW_UNITS           LPS','FLOW_UNITS           '+unit)
            folder=root/f'{code:03}-{unit}'
            folder.mkdir()
            (folder/'model.inp').write_text(text,'ascii')
            subprocess.run([str(ENGINE),'model.inp','model.rpt','model.out'],cwd=folder,timeout=10,capture_output=True)
            rpt=(folder/'model.rpt').read_text('latin1')
            assert '5.1.010' in rpt
            if code==0 or code>102:
                assert 'ERROR 211:' in rpt,(code,unit)
                continue
            assert 'ERROR 'not in rpt and 'Analysis ended on' in rpt,(code,unit)
            h,a,w=ROW.search(rpt).groups()
            rec.extend([float(h),float(w),float(a)])
        if len(rec)>1:rows.append(rec)
    assert len(rows)==102
    with (root/'ARCH.csv').open('w',encoding='ascii',newline='')as f:
        w=csv.writer(f);w.writerow(['code','depth_m','width_m','area_m2','depth_ft','width_ft','area_ft2']);w.writerows(rows)
    table=json.dumps(rows,separators=(',',':'))
    (root/'ARCH.json').write_text(table,'ascii')
    if TARGET.exists():
        match=re.search(r'const TABLE=(\[\[.*?\]\]);',TARGET.read_text('utf8'),re.S)
        assert match and json.loads(match[1])==rows
        print('PASS exact UI table match')
    print('PASS 102 valid codes x 2 units, 18 invalid codes x 2 units',rows[0],rows[-1])
if __name__=='__main__':run()
