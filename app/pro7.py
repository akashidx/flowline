"""Native operations for the bilingual project and output tools."""
from pathlib import Path
import json,re,struct,math,time,os,shutil,datetime,hashlib,io,base64

def options(studio):
    try:
        r=json.loads(studio._display7.get('proConfig','{}'))
        if isinstance(r,dict):return r
    except (AttributeError,ValueError,TypeError):pass
    return {}

def require(condition,msg):
    if not condition:raise ValueError(msg)

def backup(studio,path):
    if options(studio).get('backup') is not True:return
    stamp=datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    dst=path.with_suffix('.bak')
    if dst.exists():dst=path.with_suffix('.'+stamp+'.bak')
    with path.open('rb') as r,dst.open('xb') as w:shutil.copyfileobj(r,w)

def delimit(studio,text):
    if options(studio).get('tabs') is not True:return text
    result=[];section=''
    skip={'','TITLE','CONTROLS','TREATMENT','GWF','TAGS','LABELS','BACKDROP','FILES','TRANSECTS'}
    for line in text.splitlines(keepends=True):
        m=re.match(r'^\s*\[([^\]]+)\]',line)
        if m:section=m[1].upper()
        if not m and section not in skip and not line.lstrip().startswith(';'):
            fields=re.findall(r'"[^"\r\n]*"|;[^\r\n]*|[^\s;"]+|[\t ]+|\r?\n',line)
            if ''.join(fields)==line:
                line=''.join('\t' if v[0] in ' \t' and i and i<len(fields)-1 and fields[i+1][0] not in ';\r\n' else v for i,v in enumerate(fields))
        result.append(line)
    return ''.join(result)

def duration(s):
    try:
        kv=dict(re.findall(r'(?im)^[ \t]*(START_DATE|START_TIME|END_DATE|END_TIME)[ \t]+([^;\s]+)',s.upper()))
        def value(k):
            day=kv[k+'_DATE']
            tm=kv.get(k+'_TIME','00:00')
            return datetime.datetime.strptime(day+' '+tm,'%m/%d/%Y %H:%M'+(':%S' if tm.count(':')==2 else ''))
        return max(0,(value('END')-value('START')).total_seconds())
    except (KeyError,TypeError,ValueError):return 0

def collect(studio,source):
    # Capture progress reported by the actual console worker. No time-based estimates.
    proc=studio._proc;total=duration(source)
    studio._progress7=dict(seconds=None,total=total,done=False)
    text=bytearray();tail=b''
    while True:
        block=proc.stdout.read1(4096)
        if not block:break
        text.extend(block)
        if len(text)>1024*1024:del text[:512*1024]
        tail=(tail+block)[-768:]
        matches=list(re.finditer(rb'(?:Day\s*:?\s*|\x08+)(\d+)\s*,?\s*Hour\s*:?\s*(\d+)(?:\:(\d+))?',tail,re.I))
        if matches:
            m=matches[-1]
            studio._progress7=dict(total=total,seconds=(int(m[1])*24+int(m[2]))*3600+int(m[3] or 0)*60,done=False)
    proc.wait()
    studio._progress7.update(done=True)
    return text.decode('utf8','replace')

def snapshot(out,index):
    """SWMM 5.1.010 GUI File / Export / Hot Start File, format 2 (report period)."""
    m=out.meta
    require(type(index)==int and 0<=index<m['n'],'时刻超出范围 / Invalid report period')
    ids=dict(m['ids'],poll=out.pollutants);flow=['CFS','GPM','MGD','CMS','LPS','MLD'].index(m['flow'])
    lengths=[len(ids[k]) for k in ['sub','node','link','poll']]
    np=lengths[-1]
    Q=(1,448.831,0.64632,0.02832,28.317,2.4466)[flow]
    L=0.3048 if flow>=3 else 1
    Q,L=struct.unpack('<ff',struct.pack('<ff',Q,L))
    data=io.BytesIO()
    data.write(b'SWMM5-HOTSTART2'+struct.pack('<5i',*lengths,flow))
    def columns(kind,codes):
        ref={v['code']:i for i,v in enumerate(m['vars'][kind])}
        require(all(c in ref for c in codes),'结果列不全 / Required output columns are missing')
        return [out.slice(index,kind,ref[c]) for c in codes]
    def row(*x):
        require(all(v is not None and math.isfinite(v) for v in x),'结果包含无效数值 / Invalid result value')
        data.write(struct.pack('<%df'%len(x),*x))
    if ids['sub']:
        elev,water=columns('sub',[6,7])
        for k in ids['sub']:row(water[k],elev[k]/L)
    if ids['node']:
        depth,inflow,*poll=columns('node',[0,3,*range(6,6+np)])
        for k in ids['node']:row(depth[k]/L,inflow[k]/Q,*[p[k] for p in poll],*([0]*np))
    if ids['link']:
        flowrate,depth,capacity,*poll=columns('link',[0,1,4,*range(5,5+np)])
        for k in ids['link']:row(flowrate[k]/Q,depth[k]/L,capacity[k],*[p[k] for p in poll])
    return data.getvalue()

def dispatch(studio,a,atomic):
    op=a['op']
    if op in ('saveResults','loadResults'):return result_set(studio,a)
    if op=='progress':return getattr(studio,'_progress7',{})
    if op=='clearRecent':
        studio._recent7=[]
        path=studio._pref.with_name('recent7.json')
        path.parent.mkdir(parents=True,exist_ok=True)
        atomic(path,b'[]')
        return True
    if op=='snapshot':
        o=studio._out
        require(o and not studio._proc and str(Path(o.path).parent.name)==a.get('job'),'请先计算当前模型 / Run the active model first')
        src=(Path(o.path).parent/'submitted.txt').read_bytes()
        require(src==a['text'].encode('utf8'),'计算结果已过期 / Model has changed')
        for t in ('sub','node','link','poll'):
            require(sorted(s.upper() for s in a['ids'][t])==sorted(s.upper() for s in (o.pollutants if t=='poll' else o.meta['ids'][t])),'要求全部对象都有结果且顺序相同，请检查报告范围 / Report all objects and verify order')
        buf=snapshot(o,a['index'])
        p=studio._ask('hsf','SWMM','Period-%04d.hsf'%(a['index']+1))
        if p:
            with p.open('xb') as h:h.write(buf)
            return str(p)
        return
    if op=='epaSite':
        # Only this fixed destination, never pass a project or arbitrary URL to the shell.
        os.startfile('https://www.epa.gov/water-research/storm-water-management-model-swmm')
        return True
    if op=='copyText':
        text=a.get('value')
        require(isinstance(text,str) and text and len(text)<16*1024**2 and '\x00' not in text,'请选择非空文本 / Select nonempty text')
        return copy_native(studio,text=text)
    if op=='image':
        from PIL import Image
        fmt=a['format']
        require(fmt in ('png','bmp','emf') and len(a['png'])<=48*1024**2,'Invalid format or size')
        payload=base64.b64decode(a['png'].split(',',1)[1],validate=True)
        with Image.open(io.BytesIO(payload),formats=['PNG']) as im:
            require(im.width*im.height<18000000,'图像过大 / Image is too large')
            if fmt=='bmp':
                out=io.BytesIO();im.convert('RGB').save(out,format='BMP');payload=out.getvalue()
            if fmt=='emf':
                import vector7
                payload=vector7.emf(a.get('svg',''))
        if a.get('clipboard'):
            if fmt in ('bmp','png'):return copy_native(studio,image=payload)
            return copy_native(studio,emf=payload)
        p=studio._ask(fmt,'Flowline','View.'+fmt)
        if p:
            require(p.suffix.lower()=='.'+fmt,'文件名后缀不匹配 / Extension does not match')
            atomic(p,payload);return str(p)
        return
    raise ValueError('Unknown project operation')

def copy_native(studio,text=None,image=None,emf=None):
    # Prepare a clipboard object on the existing STA. Test sinks read the same
    # object without erasing or inspecting the interactive clipboard.
    import System
    from System.Windows.Forms import Clipboard,DataObject,DataFormats
    from System.IO import MemoryStream
    from System.Drawing import Bitmap
    result=[]
    def transfer():
        stream=bitmap=None
        try:
            receiver=getattr(studio,'_clipboardTest7',None)
            if emf is not None:
                if receiver:receiver('emf',emf)
                else:copy_emf(emf,studio._window.native.Handle.ToInt64())
            else:
                d=DataObject()
                if text is not None:
                    d.SetText(text)
                    kind=DataFormats.UnicodeText
                else:
                    stream=MemoryStream(System.Array[System.Byte](image))
                    bitmap=Bitmap(stream)
                    d.SetImage(bitmap)
                    kind=DataFormats.Bitmap
                if receiver:receiver(str(kind),d.GetData(kind))
                else:Clipboard.SetDataObject(d,True,5,100)
            result.append(True)
        except Exception as ex:result.append(str(ex))
        finally:
            if bitmap:bitmap.Dispose()
            if stream:stream.Dispose()
    studio._window.native.Invoke(System.Action(transfer))
    if not result or result[0] is not True:raise ValueError('复制失败 / Copy failed · '+str(result[:1]))
    return True

def copy_emf(payload,owner):
    import ctypes as c
    u=c.WinDLL('user32');g=c.WinDLL('gdi32')
    g.SetEnhMetaFileBits.restype=u.SetClipboardData.restype=c.c_void_p
    handle=g.SetEnhMetaFileBits(len(payload),payload)
    if not handle:raise OSError('Invalid metafile')
    try:
        if not u.OpenClipboard(c.c_void_p(owner)):raise OSError('剪贴板正忙 / Clipboard is busy')
        try:
            if not u.EmptyClipboard() or not u.SetClipboardData(14,c.c_void_p(handle)):raise OSError('无法复制 / Copy failed')
            handle=None
        finally:u.CloseClipboard()
    finally:
        if handle:g.DeleteEnhMetaFile(c.c_void_p(handle))


def fingerprint(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def project_digest(text):
    return hashlib.sha256(text.replace('\r\n','\n').replace('\r','\n').encode('utf8')).hexdigest()

def result_set(app,a):
    """Link only an explicitly chosen result set, never paths from a project or manifest."""
    import tempfile
    from results import Out
    saving=a['op']=='saveResults'
    text=a['text']
    schema='Flowline.result/1'
    outputs=['out','rpt']
    label='请先计算当前模型 / Run the active model first'
    if not app._lock.acquire(False):raise ValueError('计算任务正在运行 / Run in progress')
    try:
        if saving:
            require(app._out and not app._proc and Path(app._out.path).parent.name==a.get('job'),label)
            wd=Path(app._out.path).parent
            require((wd/'submitted.txt').read_bytes()==text.encode('utf8'),label)
            name=Path(a.get('name') or 'Flowline.inp').stem+'.flrun'
            dst=app._ask('flrun','Flowline',name)
        else:
            dst=app._ask('flrun','Flowline')
        if not dst:return
        require(dst.suffix.lower()=='.flrun' and dst.is_absolute() and not dst.is_symlink(),
                '请选择 .flrun 结果索引 / Select a .flrun results index')
        paths={key:dst.with_suffix('.'+key) for key in outputs}
        if saving:
            require(not any(p.exists() or p.is_symlink() for p in [dst,*paths.values()]),
                    '同名 OUT、RPT 或索引已存在，请另选文件名 / Use a new name. OUT, RPT or index already exists.')
            stamp={'format':schema,'model':project_digest(text),'solver':'5.1.010'}
            for key,p in paths.items():
                with (wd/('model.'+key)).open('rb') as original,p.open('xb') as target:
                    shutil.copyfileobj(original,target)
                stamp[key]=fingerprint(p)
            with dst.open('x',encoding='utf8') as f:json.dump(stamp,f,indent=1)
            return {'saved':dst.name}
        require(dst.is_file() and 0<dst.stat().st_size<4096,'无效结果索引 / Invalid results index')
        stamp=json.loads(dst.read_text('utf8'))
        require(type(stamp) is dict and stamp.get('format')==schema and stamp.get('solver')=='5.1.010' and stamp.get('model')==project_digest(text),
                '计算输入与当前模型不一致，请打开对应的 INP / Model differs. Open the matching INP.')
        wd=Path(tempfile.mkdtemp(dir=app._wd))
        for key,p in paths.items():
            require(p.is_file() and not p.is_symlink() and p.stat().st_size>0 and
                    p.stat().st_size<=(128*1024**2 if key=='rpt' else 4*1024**3),
                    '结果文件缺失或过大 / Missing or oversized result file')
            target=wd/('model.'+key)
            shutil.copyfile(p,target)
            require(stamp.get(key)==fingerprint(target),'文件已变化，请重新计算 / Changed results. Re-run the model.')
        out=Out(wd/'model.out',encoding='utf8')
        report=(wd/'model.rpt').read_text('utf8',errors='replace')
        (wd/'submitted.txt').write_bytes(text.encode('utf8'))
        app._jobs[wd.name]=wd
        app._out=out
        app._results={k:(wd/('model.'+k),'model.'+k) for k in outputs}
        return dict(meta=out.meta,report=report,extras={},job=wd.name,restored=dst.name)
    finally:
        app._lock.release()
