"""Local 5.1.010 exchange. Only run pinned executables. Never edit the source project."""
from pathlib import Path
import hashlib, os, re, shutil, subprocess, tempfile, threading
from collections import defaultdict
from projdeps import _references

HEAD = re.compile(r'^\s*\[([^\]]+)\]\s*(?:;.*)?$')
def check(ok, msg):
    if not ok: raise ValueError(msg)
def sha(p):
    with p.open('rb') as h: return hashlib.file_digest(h,'sha256').hexdigest()
def normal(s): return s.replace('\r\n','\n').replace('\r','\n')
def split(s):
    buf=defaultdict(list);key='_PREAMBLE'
    for raw in normal(s).splitlines(keepends=True):
        match=HEAD.fullmatch(raw.strip())
        if match:key=match[1].strip().upper()
        buf[key].append(raw)
    return {k:''.join(lines) for k,lines in buf.items()}

def snapshot(s):
    by=split(s)
    out={}
    for k,v in by.items():
        rows=[x.strip() for x in v.splitlines() if x.strip() and not x.lstrip().startswith((';','['))]
        out[k]=rows
    return out

def changes(old,new):
    a,b=snapshot(old),snapshot(new)
    out=[]
    for key in dict.fromkeys([*a,*b]):
        left,right=a.get(key,[]),b.get(key,[])
        if left==right: continue
        pair=next(((x,y) for x,y in zip(left,right) if x!=y),(left[len(right)] if len(left)>len(right) else '', right[len(left)] if len(right)>len(left) else ''))
        out.append(dict(id=key,before=len(left),after=len(right),left=pair[0][:280],right=pair[1][:280]))
    return out

def ensure_input(src):
    check(isinstance(src,str) and 0<len(src)<=48*1024**2 and '\x00' not in src and re.search(r'(?im)^\s*\[(OPTIONS|JUNCTIONS|SUBCATCHMENTS|TITLE|OUTFALLS|CONDUITS)\]',src),'请打开有效的 INP / Choose a valid INP')
    return normal(src)

def mapped(source, ref):
    lines=source.splitlines(keepends=True)
    for r,start,end in _references(source):
        line=lines[r['line']-1];v=ref(r)
        if v is not None:
            check(not any(k in v for k in '"\n\r'),'文件名不可用 / Unsupported path')
            lines[r['line']-1]=line[:start]+'"'+v+'"'+line[end:]
    return ''.join(lines)

def safe_file(token,folder):
    p=Path(token)
    check(not token.startswith(('\\\\','//')) and not p.is_reserved() and ':' not in token[len(p.drive):],'请先把数据放到本地 / Use local data')
    return p if p.is_absolute() else (folder/p).resolve()

def _temp_options(text, restore=()):
    """Keep machine-specific OPTIONS rows local. An object can also be named TEMPDIR."""
    rows=[]; spans=[]; saved=[]; active=False
    for line in text.split('\n'):
        head=HEAD.fullmatch(line.lstrip('\ufeff') if not rows else line)
        if head:
            active=head[1].strip().upper() in ('OPTIONS','OPTION')
            if active: spans.append([len(rows)+1,len(rows)+1])
        elif active:
            start,end=spans[-1]
            if re.match(r'(?i)^\s*TEMPDIR(?:\s|;|$)',line):
                saved.append((len(spans)-1,end-start,line))
                continue
            spans[-1][1]+=1
        rows.append(line)
    for section,offset,line in reversed(restore):
        check(section<len(spans),'副本移除了原有 OPTIONS 段，请单独打开副本核对。 / Original OPTIONS section missing. Open the copy separately.')
        start,end=spans[section]
        stop=end-1 if end==len(rows) and end>start and not rows[-1] else end
        rows.insert(min(stop,start+offset),line)
    return '\n'.join(rows),saved


def _same_file(path,digest):
    try:
        return not path.is_symlink() and path.is_file() and sha(path)==digest
    except OSError:
        return False


def _changed_reads(session):
    for name,(source,digest) in session['reads'].items():
        if not _same_file(session['path'].parent/name,digest) or not _same_file(source,digest):
            return name
    return ''


def stage(source,dest,base,*,reads=None):
    """Copy data references. Writes are always redirected. Retain the mapping for the return trip."""
    source=ensure_input(source)
    staged={}; reverse={}
    def replace(r):
        token=r['token']
        key=(token,r['mode'])
        if key in staged: return staged[key]
        p=safe_file(token,base)
        if r['mode']=='read':check(p.is_file(),'缺少输入文件 / Missing data: '+p.name)
        suffix=p.suffix if re.fullmatch(r'\.[a-zA-Z0-9]{1,9}',p.suffix) else '.dat'
        name='file'+str(len(staged)+1).zfill(4)+suffix
        if r['mode']=='read':
            check(p.suffix.lower() not in ('.exe','.com','.dll','.bat','.cmd','.lnk','.ps1','.hta','.scr','.vbs'),'只允许模型数据 / Data files only')
            digest=hashlib.sha256()
            with p.open('rb') as f,(dest/name).open('xb') as g:
                while chunk:=f.read(1024*1024):
                    g.write(chunk);digest.update(chunk)
            if reads is not None:reads[name]=(p,digest.hexdigest())
        staged[key]=name;reverse[name.casefold()]=(token,r['mode'])
        return name
    tmp=mapped(source,replace)
    tmp,_=_temp_options(tmp)
    try:raw=normal(tmp).replace('\n','\r\n').encode('mbcs','strict')
    except UnicodeError:raise ValueError('当前系统 ANSI 编码无法表示工程字符，请另存简化副本 / Unsupported characters in the active Windows code page')
    check(raw.decode('mbcs')==normal(tmp).replace('\n','\r\n'),'ANSI 转换会损坏文本 / Lossy ANSI conversion')
    (dest/'Working.inp').write_bytes(raw)
    (dest/'Before.inp').write_bytes(source.encode('utf8'))
    return reverse,sha(dest/'Working.inp')

def _hot_plan(source):
    # The output must not share an alias with another staged interface file.
    used={Path(r['token']).name.casefold() for r,_,_ in _references(source)
          if not (r['kind']=='HOTSTART' and r['mode']=='write')}
    name='Flowline_7_final.hsf';count=1
    while name.casefold() in used:
        count+=1;name=f'Flowline_7_final_{count}.hsf'
    save='SAVE HOTSTART "'+name+'"'
    lines=source.splitlines();out=[];inside=False;seen=False
    for line in lines:
        hd=HEAD.fullmatch(line.lstrip('\ufeff') if not out else line)
        if hd:
            inside=hd[1].strip().upper() in ('FILES','FILE')
            out.append(line)
            if inside and not seen:
                out.append(save);seen=True
        elif not (inside and re.match(r'(?i)^\s*SAVE\s+HOTSTART\b',line)):out.append(line)
    if not seen:out+=['','[FILES]',save]
    return '\n'.join(out)+'\n',name

def hot_source(source):
    return _hot_plan(source)[0]

def hot_run(source,exe,signature,prepare,base,wd):
    check(sha(exe)==signature,'求解器摘要不符 / Solver checksum mismatch')
    plan,name=_hot_plan(ensure_input(source))
    staged,extras=prepare(plan,wd,base)
    file=next((wd/k for k,v in extras.items() if v==name),None)
    check(file is not None,'无法配置热启动 / Hot start staging failed')
    (wd/'case.inp').write_bytes(staged.replace('\n','\r\n').encode('utf8'))
    proc=subprocess.run([str(exe),'case.inp','case.rpt','case.out'],cwd=wd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=600,creationflags=subprocess.CREATE_NO_WINDOW)
    report=(wd/'case.rpt').read_text('utf-8',errors='replace') if (wd/'case.rpt').is_file() else ''
    errors=re.findall(r'(?mi)^\s*ERROR\s+\d+.*',report)
    check(not proc.returncode and report and not errors and file.is_file() and file.stat().st_size>16,'热启动计算失败 / Hot start failed\n'+'\n'.join(errors[:5]))
    with file.open('rb') as g:
        check(g.read(15)==b'SWMM5-HOTSTART4' and file.stat().st_size>39,
              '热启动文件头无效或缺少状态数据 / Invalid or empty hot start')
    return file, [r.strip() for r in report.splitlines() if 'WARNING ' in r][:12]

class Bridge:
    def __init__(self, studio,home,examples):
        self.app=studio;self.examples=examples;self.lock=threading.Lock()
        self.current=None
    def base(self):return self.app._model.parent if self.app._model else self.examples
    def export(self,source,parent):
        folder=Path(tempfile.mkdtemp(prefix='SWMM51-',dir=parent))
        check(len(str(folder))<204,'请选择较短的本地路径 / Choose a shorter path')
        reads={}
        rev,digest=stage(source,folder,self.base(),reads=reads)
        self.current=dict(original=normal(source),model=self.app._model,path=folder/'Working.inp',rev=rev,digest=digest,reads=reads)

        return self.status()
    def status(self):
        s=self.current
        return {'path':str(s['path']) if s else '', 'ready':True,
                'linked':len(s['rev']) if s else 0,'changed':bool(s and (not _same_file(s['path'],s['digest']) or _changed_reads(s)))}
    def review(self,source):
        s=self.current
        check(s is not None,'本次会话没有副本 / No active exchange')
        path=s['path']
        check(self.app._model==s['model'] and normal(source)==s['original'],'当前项目已改变，避免覆盖。请先保存本地修改，再单独打开副本 / Project changed. Save edits and open the copy separately.')
        check(path.is_file() and not path.is_symlink() and path.stat().st_size<=48*1024**2,'未找到有效的工作副本 / Invalid working file')
        raw=path.read_bytes()
        changed=_changed_reads(s)
        check(not changed,'关联输入原件或副本已更改、丢失或不可读取，请单独打开 Working.inp 核对数据。 / Input data changed or unavailable. Open Working.inp separately and review '+changed)
        if hashlib.sha256(raw).hexdigest()==s['digest']:return dict(same=True,changes=[])
        txt=ensure_input(raw.decode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'mbcs','strict'))
        def back(r):
            token=r['token'];full=safe_file(token,path.parent)
            prior=s['rev'].get(full.name.casefold()) if full.parent==path.parent else None
            if prior and prior[1]==r['mode']:return prior[0]
            return str(full)
        txt=mapped(txt,back)
        txt,_=_temp_options(txt,_temp_options(s['original'])[1])
        return dict(same=txt==normal(source),changes=changes(source,txt),text=txt)
    def call(self,a,exe,sign,prepare):
        import webview
        op=a['op']
        if op=='status':return self.status()
        check(self.lock.acquire(False),'正在处理另一项操作 / Busy')
        try:

            if op=='folder':
                check(self.current is not None,'无副本 / No copy')
                os.startfile(self.current['path'].parent);return True
            src=ensure_input(a['text'])
            if op=='send':
                sel=self.app._window.create_file_dialog(webview.FileDialog.FOLDER)
                if sel:return self.export(src,Path(sel[0]))
            elif op=='review':return self.review(src)
            elif op=='hot':
                path=self.app._ask('hsf','SWMM','Final.hsf')
                if not path:return
                check(not path.exists(),'请使用新文件名 / Choose a new filename')
                with tempfile.TemporaryDirectory(dir=self.app._wd) as folder:
                    f,w=hot_run(src,exe,sign,prepare,self.base(),Path(folder))
                    with f.open('rb') as g,path.open('xb') as out:shutil.copyfileobj(g,out)
                    return dict(path=str(path),warnings=w,size=path.stat().st_size)
            else:raise ValueError('Unknown exchange action')
        finally:self.lock.release()
