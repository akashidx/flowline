"""Portable design workspaces. Files contain data only. They do not store result binaries or source file handles."""
import json, re, hashlib, math, datetime, secrets
from pathlib import Path
from projdeps import scan_dependencies
import sys

LIMIT=64*1024*1024
VERSION='Flowline/1'
BAD='工程包内容不完整或不兼容 / Damaged or incompatible workspace'
def check(v, msg=BAD):
    if not v:raise ValueError(msg)
def string(v,n=120):
    check(type(v)==str and len(v)<=n and not re.search(r'[\0-\x1f\ud800-\udfff]',v))
    return v
def one(v,options):
    check(any(type(v)==type(o) and o==v for o in options))
    return v
def integer(v,a,b):
    check(type(v)==int and a<=v<=b)
    return v
def real(v,a,b):
    check(type(v) in (int,float) and math.isfinite(v) and a<=v<=b)
    return v
def mapping(v):
    check(type(v)==dict)
    return v
def flag(v):return one(v,[True,False])
def vec(v,n,fn):
    check(type(v)==list and len(v)<=n)
    return [fn(e) for e in v]
def filename(v):
    string(v,255)
    check(v.lower().endswith('.inp') and not re.search(r'[\\/:*?"<>|]',v) and v.lower()!='.inp')
    return v
def climate(v):
    mapping(v)
    kind=one(v['typ'],['grid','station','hour','soil','chm'])
    code=v['code']
    if type(code)==int:integer(code,0,99999999)
    else:string(code,80)
    window=v.get('hour')
    if window is not None:
        def span(z):
            first=integer(mapping(z)['start'],0,8759)
            return dict(start=first,end=integer(z['end'],first+1,8760))
        window=dict(**span(window),active=span(window['active']),index=integer(window['index'],-1,128),
                    h=one(window['h'],[1,3,6,12,24,48,72]))
    return dict(lon=real(v['lon'],72,136.99999999),lat=real(v['lat'],3,54.99999999),label=string(v['label']),
                search=string(v['search'],300),period=integer(v['period'],0,12),typ=kind,code=code,hour=window)
def atlas(v):
    mapping(v)
    def page(p):
        check(re.fullmatch(r'[0-9]{2}-[A-Za-z0-9_-]{1,62}',string(p,65)))
        return p
    cols=mapping(v['titles'])
    titles={}
    for l in ('zh','en'):
        if l in cols:
            titles[l]=vec(cols[l],3,lambda t:string(t,255))
            check(len(titles[l])==3)
    fmts=vec(v['formats'],9,lambda k:one(k,['html','svg','png','pdf','psd','skp','shp','dxf','native']))
    pages=None if v['pages'] is None else vec(v['pages'],4096,page)
    b=mapping(v['bundle'])
    path={}
    if v.get('profile'):
        opt=mapping(v['profile'])
        path['profile']={'start':string(opt['start'],255),'end':string(opt['end'],255)}
    return dict(**path,titles=titles,palette=one(v['palette'],['auto','blue']),labels=flag(v['labels']),
                dpi=one(v['dpi'],[150,200,300]),formats=fmts,pages=pages,current=page(v['current']) if v['current'] else '',
                bundle=dict(enabled=flag(b['enabled']),source=one(b['source'],['example','file','active']),
                            style=one(b['style'],['landscape','engineering']),pixels=one(b['pixels'],[1600,2600,4200]),
                            poster=flag(b['poster']),posterDpi=one(b['posterDpi'],[100,150,200,300])))
def display(v):
    mapping(v)
    return dict(metric=one(v['metric'],[4,11,10,9,12,1]),clock=one(v['clock'],['relative','absolute']),
                scope=one(v['scope'],['report','shared','own']),flowUnit=one(v['flowUnit'],['CMS','LPS']))
def model(text):
    check(type(text)==str and 0<len(text)<=LIMIT and not re.search(r'[\x00\ud800-\udfff]',text))
    check(re.search(r'(?m)^[\t ]*\[\w+\]',text),'模型缺少 INP 区段 / Missing INP section')
    return text
def normalize(v):
    mapping(v)
    def pin(p):
        name=string(mapping(p)['title'],80)
        check(name.strip())
        return dict(title=name,hidden=flag(p['hidden']),text=model(p['text']))
    pins=vec(v['pins'],8,pin)
    active=integer(v['active'],-1,len(pins)-1)
    base=integer(v['base'],-1,len(pins)-1)
    text=model(v['text'])
    ramp=flag(v['run'])
    if active>=0:check(ramp and text==pins[active]['text'])
    if base>=0:check(not pins[base]['hidden'])
    check(len(set(p['title'] for p in pins))==len(pins))
    site=v.get('site')
    if site is not None:
        label=string(mapping(site)['name'],255)
        check(not re.search(r'[\\/:*?"<>|]',label))
        site=dict(name=label,scale=real(site['scale'],1e-12,1e12))
    def extra(k,limit):
        x=v.get(k)
        if x is not None:check(type(x) is dict and len(encode(x))<=limit,'附加分析数据过大或无效 / Invalid or oversized analysis data')
        return x
    return dict(analysis7=extra('analysis7',8*1024**2),project7=extra('project7',32768),name=filename(v['name']),text=text,pins=pins,base=base,active=active,run=ramp,
                site=site,climate=climate(v['climate']),atlas=atlas(v['atlas']),display=display(v['display']),
                page=one(v['page'],['map','atlas','climate','compare','model','audit','results','site']),
                saved=string(v['saved'],40))
def encode(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(',',':'),sort_keys=True).encode('utf8')
def dump(v):
    body=normalize(v)
    buf=encode(dict(format=VERSION,payload=body,sha256=hashlib.sha256(encode(body)).hexdigest()))
    check(len(buf)<=LIMIT,'工程包超过 64 MiB / Workspace exceeds 64 MiB')
    return buf
def read(path):
    with path.open('rb') as f:buf=f.read(LIMIT+1)
    check(len(buf)<=LIMIT,'工程包超过 64 MiB / Workspace exceeds 64 MiB')
    try:
        o=json.loads(buf.decode('utf-8-sig'))
        check(mapping(o).get('format')==VERSION,'工程版本不兼容 / Unsupported workspace version')
        check(o['sha256']==hashlib.sha256(encode(o['payload'])).hexdigest(),'校验不符，请重新复制 / Workspace checksum mismatch')
        return normalize(o['payload'])
    except (KeyError,TypeError,RecursionError,OverflowError,UnicodeError,json.JSONDecodeError) as e:
        raise ValueError(BAD) from e


def pin_text(studio,job):
    check(job and isinstance(job,str) and job in studio._jobs,'锁定方案无本地源模型 / No local model behind this pin')
    return (studio._jobs[job]/'submitted.txt').read_bytes().decode('utf8')
def collect(studio,a):
    v=dict(a)
    rows=v.pop('locked')
    pins=[]
    for p in rows:
        pins.append(dict(title=p['title'],hidden=p['hidden'],text=pin_text(studio,p['job'])))
    job=v.pop('job',None)
    current=bool(job and pin_text(studio,job)==v['text'])
    src=studio._site_source
    return normalize(dict(**v,pins=pins,run=current,site=dict(name=src[0].name,scale=src[1]) if src else None,
               active=next((i for i,p in enumerate(rows) if current and p['job']==job),-1),
               saved=datetime.datetime.now().astimezone().isoformat(timespec='minutes')))
def row(text,label):
    deps=scan_dependencies(text)
    groups=re.split(r'(?im)^\s*\[SUBCATCHMENTS\]\s*(?:;[^\r\n]*)?$',text,maxsplit=1)
    count=0
    if len(groups)>1:
        block=re.split(r'(?m)^\s*\[',groups[1],maxsplit=1)[0]
        count=sum(bool(line.partition(';')[0].strip()) for line in block.splitlines())
    span=[]
    for item in ('START_DATE','END_DATE'):
        hit=re.search(r'(?im)^\s*'+item+r'[ \t]+([0-9/-]+)\b',text)
        if hit:span.append(hit[1])
    reads=[d for d in deps if d['mode']=='read' and d['kind']!='BACKDROP']
    unit=re.search(r'(?im)^\s*FLOW_UNITS\s+(CFS|LPS|CMS|GPM|MGD|MLD)\b',text)
    units=re.search(r'(?im)^\s*UNITS\s+(FEET|METERS|NONE|DEGREES)\b',text)
    return dict(label=label,bytes=len(text.encode('utf8')),refs=deps[:80],count=len(deps),reads=len(reads),zones=count,dates=span,
                flow=unit[1].upper() if unit else 'CFS',units=units[1].upper() if units else '—')
def preview(v):
    rows=[row(v['text'],v['name'])]+[row(p['text'],p['title']) for p in v['pins']]
    count=len(v['pins'])+int(v['run'] and v['active']==-1)
    return dict(rows=rows,steps=count,base=v['base'],active=v['active'],saved=v['saved'],site=v['site'],
                climate=v['climate'],atlas=v['atlas'],page=v['page'],canRun=not any(r['reads'] for r in rows))
def dispatch(s,m,a):
    if m=='projectCancel':
        s._package=None
        return True
    check(not s._printing and not s._proc,'请等待计算或导出结束 / Wait for simulation or export')
    if m=='projectDraft':
        v=collect(s,a)
        token=secrets.token_hex(16)
        s._package=dict(v=v,key=token,mode='save')
        return dict(**preview(v),key=token)
    if m=='projectOpen':
        s._package=None
        if a.get('sample')=='launch':
            check(len(sys.argv)==2 and sys.argv[1].lower().endswith('.flowline'))
            p=Path(sys.argv[1])
        elif a.get('sample') is not None:
            files=('01-Gardens','02-Revise','03-Event','04-Calendar')
            p=s._examples/'Studies'/(files[integer(a['sample'],0,3)]+'.flowline')
        else:p=s._ask('flowline','Flowline')
        if not p:return None
        v=read(p)
        token=secrets.token_hex(16)
        s._package=dict(v=v,key=token,mode='open',steps=[],path=p)
        return dict(**preview(v),key=token,file=p.name)
    pkg=getattr(s,'_package',None)
    check(pkg and pkg['key']==a['key'],'请重新预览工程包 / Reopen the preview')
    v=pkg['v']
    if m=='projectSave':
        check(pkg['mode']=='save')
        buf=dump(v)
        p=s._ask('flowline','Flowline',Path(v['name']).stem+'.flowline')
        if p:
            from tempfile import NamedTemporaryFile
            import os
            with NamedTemporaryFile(prefix='flowline_',dir=p.parent,delete=False) as tmp:
                tmp.write(buf)
            # Verify exactly what would be committed, including non-ASCII names and texts.
            check(read(Path(tmp.name))==v)
            os.replace(tmp.name,p)
            s._package=None
            return str(p)
        return None
    check(pkg['mode']=='open')
    if m=='projectExtract':
        i=integer(a['row'],0,len(v['pins']))
        s._model=None;s._enc='utf8';s._package=None
        return dict(name=(Path(v['name']).stem+'-'+str(i)+'.inp' if i else v['name']),path='',
                    text=(v['pins'][i-1]['text'] if i else v['text']),generated=True)
    steps=pkg['steps']
    count=len(v['pins'])
    total=count+int(v['run'] and v['active']==-1)
    if m=='projectStep':
        i=len(steps)
        check(i<total and i==a['step'])
        text=v['pins'][i]['text'] if i<count else v['text']
        check(not row(text,'')['reads'],'请先定位外部输入 / Locate external data first')
        old=s._out,s._results,s._model
        try:
            s._model=None
            res=s._run(text,portable=True)
            if res.get('cancelled'):return res
            if not res.get('job'):
                warning=re.search(r'(?im)^\s*ERROR [^\n]{1,200}',res.get('report',''))
                raise ValueError('复算未通过 / Recalculation failed · '+(warning[0].strip() if warning else str(res.get('report',''))[-300:]))
            res['meta']['job']=res['job']
            series={}
            if i<count:
                for k,field in enumerate(res['meta']['vars']['sys']):
                    if field.get('code',k) in (4,11,10,9,12,1):
                        series[str(k)]=s._out.series('sys','System',k)
            steps.append(dict(result=res,out=s._out,files=s._results))
            return dict(result=res,series=series)
        finally:s._out,s._results,s._model=old
    if m=='projectCommit':
        check(len(steps)==total)
        i=v['active'] if v['active']>=0 else count
        state=steps[i] if v['run'] else None
        s._model=None;s._enc='utf8'
        s._out=state['out'] if state else None
        s._results=state['files'] if state else {}
        s._book=s._site=s._cad=s._site_source=s._render_cache=s._design=s._exported=None
        s._compareCache={};s._proof=None
        s._package=None
        return dict(model=dict(name=v['name'],path='',text=v['text'],archive=pkg['path'].name),
                    page=v['page'],display=v['display'],atlas=v['atlas'],climate=v['climate'],analysis7=v.get('analysis7'),project7=v.get('project7'),
                    pins=[dict(title=p['title'],hidden=p['hidden']) for p in v['pins']])
    raise ValueError(BAD)
