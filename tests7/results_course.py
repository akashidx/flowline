"""30-step bilingual WebView2 test. Real bundled data, in-memory file dialogs.
A separate exercise directory is used for each test. Run only the verified CLI."""
from pathlib import Path
import argparse,hashlib,json,os,re,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app';UI=APP/'ui'
sys.path.insert(0,str(APP))
from results import Out
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--width',type=int,default=1300)
parser.add_argument('--preview',action='store_true')
parser.add_argument('--hhc',type=Path,help='Optional original index, read as text only')
args=parser.parse_args()
if args.hhc:
    index=args.hhc.read_text('cp1252')
    assert len(re.findall('name="Name"',index,re.I))==30
    assert len(re.findall('name="Local"',index,re.I))==30
out=Path(tempfile.mkdtemp(dir=ROOT,prefix='results-tutorial-',suffix='.local'))
print('Evidence',out,flush=True)
os.environ.update(TMP=str(out),TEMP=str(out),TMPDIR=str(out),WEBVIEW2_USER_DATA_FOLDER=str(out/'wv'),
 WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"')
from results_webview import execute
engine=APP/'engine/swmm5.exe'
def sha(blob):return hashlib.sha256(blob).hexdigest()
if sha(engine.read_bytes())!='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530':
    raise SystemExit("Unexpected SWMM executable")
expected=json.loads((APP.parent/'reference/comparisons.json').read_bytes())
examples={}
for i,filename in [(1,'Brookside.inp'),(3,'WaterQuality.inp')]:
    body=(APP/'examples'/filename).read_bytes()
    assert sha(body)==expected[filename]['input_sha256']
    examples[i]=dict(path='',name=filename,text=body.decode('utf-8-sig').replace('\r\n','\n'))
base=examples[1]['text']
kw=base.replace('DYNWAVE','KINWAVE')
matched=base.replace("J8  16.1","J8  17.1")
block=base.split('[TIMESERIES]\n')[1].split('\n\n')[0]
extra=re.sub(r'  (0[89]|10):',lambda m:'  '+str(int(m[1])+8)+':',block)
two=base.replace(block,block+'\n'+extra).replace('END_DATE             07/16/2024','END_DATE             07/17/2024').replace('END_TIME             12:00:00','END_TIME             08:00:00')
cases=dict(adverse=kw,kin=matched.replace('DYNWAVE','KINWAVE'),dyn=matched,quality=examples[3]['text'],twice=two)
runs={}
checks={}
for key,model in cases.items():
    here=out/key;here.mkdir()
    (here/'model.inp').write_text(model,'ascii')
    proc=subprocess.run([str(engine),'model.inp','model.rpt','model.out'],cwd=here,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW,timeout=20)
    report=(here/'model.rpt').read_text('cp1252')
    if key=='adverse':
        assert 'ERROR 115: adverse slope for Conduit P8.' in report
        checks[key]='ERROR 115'
        continue
    assert 'ERROR ' not in report and proc.returncode==0
    o=Out(here/'model.out')
    assert o.meta['n']==(288 if key=='twice' else 47)
    def value(kind,id,v):return max(o.series(kind,id,v))
    def close(actual,ref):assert abs(actual-ref)<0.000501,(key,actual,ref)
    peak=value('sys','System',4)
    if key=='twice':
        rate=o.series('sys','System',4)
        events=[(i+1,x) for i,x in enumerate(rate) if x>1000]
        assert [i for i,x in events]==list(range(8,22))+list(range(104,119))
        close(max(rate[:96]),3275.839);close(peak,4047.725)
        assert rate[:96].index(max(rate[:96]))==11 and rate.index(peak)==107 and '104.333' in report
    elif key=='quality':
        assert re.search(r'\bS1\s+55\.775\b',report) and '752.111' in report
    else:
        close(peak,3275.839);close(value('link','P11',0),3059.852 if key=='kin' else 3036.816)
        close(value('sub','S1',4),187.430)
        if key=='kin':
            close(value('node','J8',0),.332)
            for category,id,var,instant in [('node','J8',0,12),('link','P11',0,12),('sys','System',4,12),('sub','S1',4,14)]:
                a=o.series(category,id,var)
                assert a.index(max(a))+1==instant
            assert '3170.17' in report and '0.235' in report and '10.031' in report
        else:
            assert '3149.97' in report and '10.053' in report
    checks[key]=dict(sha=sha((here/'model.inp').read_bytes()),out=sha((here/'model.out').read_bytes()),peak=peak,n=o.meta['n'])
    runs[key]=(o,report)
(out/'numbers.json').write_text(json.dumps(checks,indent=2),'utf8')
def service(msg):
    key=msg['case']
    if msg['op']=='check':
        if cases.get(key)!=msg['body']:raise ValueError('Unexpected '+key+' input')
        o,report=runs[key]
        return dict(report=report,meta=o.meta)
    o=runs[key][0]
    a=msg['args']
    if msg['op']=='series':return o.series(a['kind'],a['id'],a['var'])
    if msg['op']=='slice':return o.slice(a['index'],a['kind'],a['var'])
    raise ValueError('Bad op')
def ui(fn):return (UI/fn).read_text('utf8')
doc=ui('index.html').split('<script>')[0]
use='icons inp map cartography7 mapstudio7 audit observations results advanced7 analytics7 figures7 plots7 opt7 editor7 helpIndex7 helpTables7 helpDesk7 pro7 catalog7 tutorial71 workspace7 main'.split()
doc=re.sub(r'<!--file:([^<>]+\.css)-->',lambda m:ui(m[1]) if m[1][:-4] in use else '',doc)
doc+='<script>window.issues=[];window.samples='+json.dumps(examples,ensure_ascii=False).replace('<','\\u003c')+';addEventListener("error",e=>issues.push(e.message+" at "+e.lineno));addEventListener("unhandledrejection",e=>issues.push(String(e.reason)))</script>'
for stem in use:doc+='<script>'+ui(stem+'.js')+'</script>'
doc+='<script>'+Path(__file__).with_suffix('.js').read_text('utf8')+'</script></body></html>'
assert len(doc.encode())<2*1024**2
(out/'fixture.html').write_text(doc,'utf8')
execute(doc,args,out,service)
