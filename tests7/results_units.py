"""Bilingual SWMM report/OUT check for command 195. Only run the verified engine.
Usage: python -B -X utf8 tests7/results_units.py --preview
"""
from pathlib import Path
import argparse, csv, hashlib, io, json, math, os, subprocess, sys, tempfile

ROOT = Path(__file__).resolve().parent
APP = ROOT.parent / "app"
ENGINE = APP / "engine/swmm5.exe"
EXPECTED = '217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
if hashlib.sha256(ENGINE.read_bytes()).hexdigest() != EXPECTED:
    raise SystemExit("Unexpected engine, refusing to run.")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--preview', action='store_true')
parser.add_argument('--width', type=int, default=1300)
args = parser.parse_args()
sys.path.insert(0, str(APP))
from results import Out

folder = Path(tempfile.mkdtemp(dir=ROOT, prefix='results-units-', suffix='.local'))
print("Evidence",folder,flush=True)
os.environ.update(TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder),WEBVIEW2_USER_DATA_FOLDER=str(folder/'wv'),
 WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"')

def run(flow, length, rate):
    # Equivalent models in feet and metres. 2 ft³/s into a six-inch conduit.
    model = f"""[TITLE]
Bilingual report sanity check
[OPTIONS]
FLOW_UNITS {flow}
FLOW_ROUTING DYNWAVE
START_DATE 07/16/2024
START_TIME 08:00:00
REPORT_START_DATE 07/16/2024
REPORT_START_TIME 08:00:00
END_DATE 07/16/2024
END_TIME 09:00:00
WET_STEP 00:01:00
DRY_STEP 00:01:00
ROUTING_STEP 00:00:01
REPORT_STEP 00:05:00
[JUNCTIONS]
J1 {10*length} {length} 0 0 0
[OUTFALLS]
O1 0 FREE NO
[CONDUITS]
C1 J1 O1 {1000*length} 0.013 0 0
[XSECTIONS]
C1 CIRCULAR {0.5*length} 0 0 0 1
[INFLOWS]
J1 FLOW in FLOW 1 1
[TIMESERIES]
in 0:00 0
in 0:05 {2*rate}
in 0:20 {2*rate}
in 0:25 0
in 1:00 0
[REPORT]
NODES ALL
LINKS ALL
"""
    case = folder/flow
    case.mkdir()
    (case/'model.inp').write_text(model,'ascii')
    subprocess.run([str(ENGINE), 'model.inp', 'model.rpt', 'model.out'], cwd=case, capture_output=True,
                   check=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    rpt=(case/'model.rpt').read_text('cp1252')
    assert 'ERROR ' not in rpt, rpt
    out=Out(case/'model.out')
    def fields(section):
        return next(x.split() for x in rpt.split(section+'\n',1)[1].splitlines() if x.strip().startswith('J1 '))
    dep=fields('Node Depth Summary')
    flood=fields('Node Flooding Summary')
    peaks = {i:out.node_peaks(i) for i in [0,5]}
    water,overflow=(dict(peaks[i])['J1'] for i in [0,5])
    assert math.isclose(water,length,rel_tol=1e-6)
    assert overflow>0
    assert abs(float(dep[3])-length)<=0.005 and abs(float(dep[-1])-length**2)<=0.005,dep
    for i in peaks:
        assert max(out.series('node','J1',i))==dict(peaks[i])['J1']
    print(flow,dep,flood,water,overflow,flush=True)
    data={k:{id:[out.series(k,id,i) for i in range(len(out.meta['vars'][k]))] for id in out.meta['ids'][k]} for k in out.meta['ids']}
    return dict(inp=model,meta=dict(out.meta,job='test-'+flow),report=rpt, peaks=peaks,data=data,
                expected=dict(depth=dep,flood=flood,water=water,overflow=overflow))
samples=[run('LPS',0.3048,28.316846592), run('CFS',1,1)]
assert math.isclose(samples[0]['expected']['overflow'],samples[1]['expected']['overflow']*28.316846592, rel_tol=0.0001)
(folder/'engine.json').write_text(json.dumps({s['meta']['flow']:s['expected'] for s in samples},indent=2),'utf8')
def u(file):
    return (APP/'ui'/file).read_text('utf8')
script='<!doctype html><meta charset="utf-8"><style>html,body,#workspace{height:100%;font:14px Segoe UI;margin:0}'+u('results.css')+u('figures7.css')+'</style><div id="workspace"></div>'
for f in ['observations','results','figures7']:
    script+='<script>'+u(f+'.js')+'</script>'
script+='<script>const samples='+json.dumps(samples,ensure_ascii=False).replace('<','\\u003c')+r""";
window.execute=preview=>{(async()=>{
 const wait=()=>new Promise(r=>setTimeout(r,35)), root=document.getElementById('workspace'),
       q=s=>root.querySelector(s), click=async s=>{let e=typeof s==='string'?q(s):s;if(!e)throw Error('Missing '+s+' '+root.innerText);e.click();await wait()};
 let evidence=[];
 for(const lang of ['zh','en'])for(const sample of samples){
  const {inp,meta,report,peaks,data}=sample; let csv='';
  const api=async (method,a)=>{
   if(method==='series')return data[a.kind][a.id][a.var];
   if(method==='nodePeaks'&&a.job===meta.job)return peaks[a.code];
   if(method==='saveText'){csv=a.text;return true}
   throw Error(method);
  };
  window.lang=lang;const view=Results.mount(root,{meta,report,inp,lang,api});
  await wait();await click('[data-tab=report]');
  if(!q('pre'))throw Error(root.innerText);if(q('pre').textContent!==report)throw Error('RPT not preserved');
  await click('.rs-report-tables');
  for(const table of ['depth','flood']){
   const re=table==='depth'?/水深|Node Depth/:/溢流|Node Flooding/;
   await click([...root.querySelectorAll('.rs-find[data-table]')].find(x=>re.test(x.textContent)));
   csv='';await click('.rs-csv');
   const flag=q('.rs-depth-check')?.textContent||'';
   evidence.push({lang,flow:meta.flow,table,csv,flag});
   if(preview)await new Promise(done=>{window.pending=lang+'-'+meta.flow+'-'+table;window.advance=()=>{window.pending=null;done()}});
  }
  view.destroy();
 }
 return {evidence};
})().then(x=>window.finished=x).catch(e=>window.finished={error:e.message,stack:e.stack})};
</script>"""
from results_webview import execute
execute(script,args,folder)
rows=json.loads((folder/'report.json').read_text('utf8'))[0]['evidence']
assert len(rows)==8
for item in rows:
    flow,table=item['flow'],item['table']
    target=next(s for s in samples if s['meta']['flow']==flow)['expected']
    head,row,*_=list(csv.reader(io.StringIO(item['csv'])))
    assert row[0]=='J1',item
    value=4 if table=='depth' else 3
    unit=('m' if flow=='LPS' else 'ft') if table=='depth' else flow
    assert all(f'({unit})' in head[i] for i in [value-1,value]),head
    assert float(row[value-1])==float(target[table][value-1])
    assert float(row[value])==target['water' if table=='depth' else 'overflow']
    assert bool(item['flag'])==(table=='depth' and flow=='LPS'),item
    assert float(row[-1])==float(target[table][-1])
    if table=='flood':
        assert ('10⁶ L' if flow=='LPS' else '10⁶ gal') in head[-2],head
print('PASS: 2 equivalent models, 2 languages, 2 tables, 8 CSV exports.')
