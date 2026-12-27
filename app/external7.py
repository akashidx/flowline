"""User selected desktop tools. A project can never define a tool or a command."""
import os, subprocess, re, shutil, json, threading, uuid
from pathlib import Path
from bridge7 import Bridge,check,sha
MACROS=('$PROJDIR','$SWMMDIR','$INPFILE','$RPTFILE','$OUTFILE','$RIFFILE')

def render(text,paths):
    result=[]
    for line in text.splitlines():
        if not line.strip():continue
        def sub(m):
            key=m[0]
            check(key in paths and paths[key], '当前副本没有此文件 / Not available: '+key)
            return str(paths[key])
        result.append(re.sub(r'\$[A-Z_]+',sub,line))
    return result

def local(path):
    path=Path(path).resolve(strict=True)
    check(path.drive and len(path.drive)==2 and path.suffix.lower()=='.exe' and path.is_file(),'请选择本机 EXE / Choose a local EXE')
    return path

class Registry:
    def __init__(self,app,home,examples,save):
        self.app=app; self.home=home;self.examples=examples;self.save=save
        self.path=app._pref.with_name('desktop-tools7.json')
        self.lock=threading.Lock(); self.picked=None;self.pending=None
        try:self.items=json.loads(self.path.read_text('utf8'))
        except (OSError,ValueError):self.items=[]
    def store(self,items):
        check(len(items)<=64,'最多 64 个 / 64 max.')
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.save(self.path,json.dumps(items,ensure_ascii=False).encode('utf8'))
        self.items=items
        return items
    def call(self,a):
        check(self.lock.acquire(False),'工具正在操作 / Busy')
        try:return self._call(a)
        finally:self.lock.release()
    def _call(self,a):
        import webview
        op=a['op'];app=self.app
        if op=='list':return self.items
        if op in ('poll','detach'):
            check(self.pending and a.get('token')==self.pending[0],'没有等待中的工具 / Not waiting')
            code=self.pending[1].poll()
            if op=='detach' or code is not None:self.pending=None
            return dict(code=code,waiting=self.pending is not None)
        if op=='select':
            file=app._ask('exe','Desktop')
            if file:
                file=local(file);self.picked=(str(file),sha(file))
                return self.picked[0]
            return
        if op=='directory':
            d=app._window.create_file_dialog(webview.FileDialog.FOLDER)
            return str(d[0]) if d else None
        arr=self.items[:]
        idx=next((i for i,r in enumerate(arr) if r['key']==a.get('key')),None)
        if op=='save':
            row={k:a[k] for k in ('title','program','directory','args','wait','review')}
            for k in ('title','program','directory','args'):
                check(type(row[k])==str and len(row[k])<4096 and '\x00' not in row[k],'Invalid text')
            check(0<len(row['title'].strip())<=64,'请填写工具名称 / Tool name required')
            if self.picked and row['program']==self.picked[0]:row['sha']=self.picked[1]
            elif idx is not None and row['program']==arr[idx]['program']:row['sha']=arr[idx]['sha']
            else:raise ValueError('请用文件选择器指定程序 / Choose the app with Browse')
            if row['directory'] not in ('','$PROJDIR','$SWMMDIR'):
                check(Path(row['directory']).is_absolute() and Path(row['directory']).is_dir(),'工作目录不存在 / Directory not found')
            row['key']=arr[idx]['key'] if idx is not None else uuid.uuid4().hex
            if idx is None:arr.append(row)
            else:arr[idx]=row
            return self.store(arr)
        check(idx is not None,'未指定工具 / Tool not selected')
        if op=='delete':
            arr.pop(idx);return self.store(arr)
        if op in ('up','down'):
            j=idx+(1 if op=='down' else -1)
            if 0<=j<len(arr):arr[idx],arr[j]=arr[j],arr[idx]
            return self.store(arr)
        check(op=='run','Unsupported tool request')
        row=arr[idx]; exe=local(row['program'])
        check(sha(exe)==row['sha'],'程序已变更，请重新选择并核查 / App changed. Select it again.')
        msg='将交给本机程序一份独立副本，所选程序有当前用户权限。请核对路径与参数。' if app._lang=='zh' else 'This program will run with your privileges on a separate project copy. Check program and arguments.'
        if not app._window.create_confirmation_dialog('Flowline 7.0',msg+'\n\n'+str(exe)+'\n'+row['args']+'\n'+row['directory']):return
        choice=app._window.create_file_dialog(webview.FileDialog.FOLDER)
        if not choice:return
        bridge=Bridge(app,self.home,self.examples)
        bridge.export(a['text'],Path(choice[0]))
        file=bridge.current['path'];folder=file.parent
        path={'$INPFILE':file,'$PROJDIR':folder,'$SWMMDIR':Path(__file__).resolve().parent/'engine'}
        # Allow add-ins to produce a report or binary result in the new sandbox.
        # When the exact submitted model has a run, supply a private copy.
        path.update({'$OUTFILE':file.with_suffix('.out'),'$RPTFILE':file.with_suffix('.rpt')})
        job=Path(app._out.path).parent if app._out else None
        if job and job.name==a.get('job') and (job/'submitted.txt').read_bytes()==a['text'].encode('utf8'):
            for ext in ('out','rpt'):
                dst=file.with_suffix('.'+ext);shutil.copyfile(job/('model.'+ext),dst)
                path['$'+ext.upper()+'FILE']=dst
        for k,(old,mode) in bridge.current['rev'].items():
            if old.lower().endswith('.rif') and (folder/k).exists():path['$RIFFILE']=folder/k
        args=render(row['args'],path)
        env={k:v for k,v in os.environ.items() if not k.startswith('_PYI_') and k!='_MEIPASS2'}
        d=path.get(row['directory'],row['directory']) if row['directory'] in ('$PROJDIR','$SWMMDIR') else (row['directory'] or folder)
        check(Path(d).is_absolute() and Path(d).is_dir(),'工作目录不存在 / Directory not found')
        check(sha(exe)==row['sha'],'App changed')
        ps=subprocess.Popen([str(exe),*args],cwd=d,shell=False,env=env,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        app._bridge7=bridge
        waiting=bool(row['wait'] or row['review'])
        token=uuid.uuid4().hex
        self.pending=(token,ps) if waiting else None
        return {'path':str(file),'code':None,'review':row['review'],'waiting':waiting,'token':token}
