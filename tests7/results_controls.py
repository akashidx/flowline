"""Bilingual graphic controls and composition exercise, no system printers, clipboard writes or external browsers.
Usage: python -B -X utf8 tests7/results_controls.py <flowline-check-xx> --preview
"""
import argparse,hashlib,json,os,sys,tempfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parent
APP=ROOT.parent/'app'
sys.path.insert(0,str(APP))
from results import Out
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('checks',type=Path)
parser.add_argument('--width',type=int,default=1300)
parser.add_argument('--preview',action='store_true')
args=parser.parse_args()
folder=Path(tempfile.mkdtemp(dir=ROOT,prefix='results-controls-',suffix='.local'))
print('Evidence:',folder,flush=True)
os.environ.update(TMP=str(folder),TEMP=str(folder),TMPDIR=str(folder),WEBVIEW2_USER_DATA_FOLDER=str(folder/'wv'),
 WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS='--disable-background-networking --disable-sync --disable-component-update --no-first-run --disable-default-apps --host-resolver-rules="MAP * ~NOTFOUND"')
from results_webview import execute
import print7,project
expected=json.loads((APP.parent/'reference/comparisons.json').read_bytes())['Brookside.inp']
path=args.checks/'Brookside'
inp=(APP/'examples/Brookside.inp').read_bytes()
assert hashlib.sha256(inp).hexdigest()==expected['input_sha256']
assert hashlib.sha256((path/'model.out').read_bytes()).hexdigest()==expected['sha256']
m=Out(path/'model.out')
data={k:{id:[m.series(k,id,i) for i in range(len(m.meta['vars'][k]))] for id in m.meta['ids'][k]} for k in m.meta['ids']}
def u(file):return (APP/'ui'/file).read_text('utf8')
sample=dict(source=inp.decode('utf-8-sig'),meta=m.meta,data=data,runData={'report':(path/'model.rpt').read_text('cp1252')},lesson=u('S1-synthetic.csv').lstrip('\ufeff'))
def service(message):
    op=message['op']
    if op=='workspace':
        ws=dict(analysis7=message['doc'],name='Brookside.inp',text=sample['source'],pins=[],base=-1,active=-1,run=not message['doc']['geometryOnly'],
            climate=dict(lon=120,lat=30,label='',search='',period=0,typ='grid',code=1),
            atlas=dict(titles={},palette='auto',labels=True,dpi=150,formats=['svg'],pages=None,current='',
                bundle=dict(enabled=False,source='active',style='landscape',pixels=1600,poster=False,posterDpi=100)),
            display=dict(metric=4,clock='relative',scope='report',flowUnit='LPS'),page='results',saved='local')
        assert not re.search(r'[A-Za-z]:[\\/]',json.dumps(ws['analysis7']))
        dest=folder/('r'+str(len(list(folder.glob('*.flow'))))+'.flow')
        dest.write_bytes(project.dump(ws))
        return project.read(dest)['analysis7']
    if op=='evidence':
        assert message['lang'] in ('zh','en') and message['name'] in ('bar','pie','negative','rain')
        assert message['ext'] in ('svg','csv')
        if message['ext']=='svg':
            from xml.etree import ElementTree as ET
            elem=ET.fromstring(message['file'])
            assert elem.tag.endswith('svg') and 'NaN' not in message['file']
        target=folder/(message['name']+'-'+message['lang']+'.'+message['ext'])
        with target.open('x',encoding='utf-8',newline='') as f:f.write(message['file'])
        return True
    assert op in ('preview','save')
    if op=='preview':return print7.dispatch(None,message)
    dest=folder/('sample'+str(len(list(folder.glob('*.pdf'))))+'.pdf')
    body=print7.Layout(message).pdf(message)
    assert body.startswith(b'%PDF-') and len(body)>500
    dest.write_bytes(body)
    return {'file':dest.name}
script=u('index.html').split('<script>')[0]
script=re.sub(r'<!--file:([^<>]+\.css)-->',lambda m:u(m[1]),script)
script+='<script>window.issues=[];addEventListener("error",ev=>{issues.push(ev.message+" "+ev.lineno);window.execute??=()=>{window.finished={error:issues}}});addEventListener("unhandledrejection",ev=>issues.push(String(ev.reason)));</script>'
for f in ['icons','inp','map','cartography7','observations','results','analytics7','figures7','plots7','pro7','catalog7','helpIndex7','helpDesk7','workspace7','main']:
    script+='<script>'+u(f+'.js')+'</script>'
script+='<script>window.real='+json.dumps(sample,ensure_ascii=False).replace('<','\\u003c')+';</script><script>'+Path(__file__).with_suffix('.js').read_text('utf-8')+'</script></body></html>'
(folder/'fixture.html').write_text(script,'utf8')
assert len(script.encode())<2*1024**2
execute(script,args,folder,service)
