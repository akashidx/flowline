"""Flowline. Local, self-contained WebView2 desktop shell with a SWMM 5.1.010 worker."""
import os, sys, json, re, time, tempfile, shutil, subprocess, threading, base64, traceback, hashlib
from pathlib import Path
import webview
from results import Out
import terrain, skp, atlas, exporter, scenario, dxf_import, math, copy

BASE=Path(__file__).resolve().parent
HOME=Path(sys.executable).parent if getattr(sys,'frozen',False) else BASE
EXAMPLES=HOME/'examples'
if not EXAMPLES.is_dir(): EXAMPLES=BASE/'examples'
UI=BASE/'ui'
ENGINE=BASE/'engine'/'swmm5.exe'
TITLE='Flowline 7.0  •  SWMM Studio'
HASH='217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530'
def readtext(p):
    buf=Path(p).read_bytes()
    for enc in ['utf-8-sig','gb18030','cp1252','latin1']:
        try: return buf.decode(enc),enc.replace('-sig','')
        except UnicodeDecodeError: pass
def html():
    s=(UI/'index.html').read_text('utf8')
    return re.sub(r'<!--file:([\w.-]+)-->',lambda m: (UI/m[1]).read_text('utf8'),s)
def desktop_document(markup):
    # NavigateToString has a hard limit. Keep the contents in memory, never serve
    # local files or open a port. Decompress only our own bundled entry point.
    import gzip
    blob=base64.b64encode(gzip.compress(markup.encode('utf8'),compresslevel=5,mtime=0)).decode('ascii')
    head=markup.split('</head>')[0].split('<style>')[0]
    return head+"""</head><body><p id="load">Flowline 7.0　·　正在打开工程界面…</p>
<script>
(async()=>{
  try{
    const bytes=Uint8Array.from(atob('"""+blob+"""'), c=>c.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    const text=await new Response(stream).text();
    if(typeof window.pywebview?.api?.call!=='function')await new Promise(done=>window.addEventListener('pywebviewready',done,{once:true}));
    const doc=new DOMParser().parseFromString(text,'text/html');
    for(const css of doc.querySelectorAll('style'))document.head.append(document.importNode(css,true));
    const scripts=Array.from(doc.body.querySelectorAll('script'));
    scripts.forEach(n=>n.remove());
    document.body.replaceChildren(...Array.from(doc.body.childNodes,n=>document.importNode(n,true)));
    for(const src of scripts){
      const js=document.createElement('script');js.textContent=src.textContent;document.body.append(js);
    }
  }catch(error){(document.getElementById('load')||document.body).textContent='请更新 WebView2 / Update WebView2 · '+error.message}
})();
</script></body></html>"""
def txt(s):
    return s.replace('\r\n','\n').replace('\r','\n').replace('\n','\r\n')
def atomic(path,data):
    with tempfile.NamedTemporaryFile(prefix='flowline_',dir=path.parent,delete=False) as out:
        out.write(data)
    os.replace(out.name,path)
def prepare(source,wd,location,portable=False):
    """Stage inputs with ASCII names and direct optional outputs into the run folder."""
    from projdeps import _references
    refs={r['line']:(r,start,end) for r,start,end in _references(source) if r['kind']!='BACKDROP'}
    out=[];sec='';used={};extras={};n=0
    for number,line in enumerate(source.splitlines(),1):
        key=line.strip().lstrip('\ufeff')
        if key.startswith('['):sec=key.upper().split(']')[0][1:].strip()
        if sec=='OPTIONS' and re.match(r'(?i)^TEMPDIR\b',key):continue
        if number in refs:
            dep,start,end=refs[number]
            ref=dep['token'];src=Path(ref);write=dep['mode']=='write'
            if portable and not write:raise ValueError('请重新指定外部文件 / Relink external data')
            if not src.is_absolute():src=location/src
            if (ref,write) not in used:
                n+=1
                ext=src.suffix if re.fullmatch(r'\.[a-zA-Z0-9]{1,8}',src.suffix) else '.dat'
                name=f'aux{n}{ext}'
                if write: extras[name]=Path(ref).name
                else:
                    if not src.is_file():raise FileNotFoundError(f'找不到外部数据 / Missing input: {src}')
                    shutil.copyfile(src,wd/name)
                used[ref,write]=name
            line=line[:start]+'"'+used[ref,write]+'"'+line[end:]
        if len(line.encode('utf8'))>=1023 and not key.startswith(';'):
            raise ValueError('输入行过长，请拆分 / Input line too long: '+line[:40])
        out.append(line)
    return '\n'.join(out)+'\n',extras

class Studio:
    def __init__(self):
        import yard
        self._yard=yard.Session()
        self._examples=EXAMPLES
        self._window=None;self._model=None;self._enc='utf-8'
        self._tmp=tempfile.TemporaryDirectory(prefix='Flowline_')
        self._wd=Path(self._tmp.name)
        self._blender=terrain.find_blender();self._site=None;self._design=None
        self._skp=skp.find();self._site_source=None
        self._jobs={};self._cad=None;self._render_cache=None;self._compareCache={};self._book=None;self._stage='';self._exported=None;self._printing=False
        self._out=None;self._proc=None;self._dirty=False;self._lang='zh'
        self._lock=threading.Lock();self._results={};self._cancel=False
        self._proof=None
        self._pref=(Path.cwd() if '--smoke-test' in sys.argv else HOME)/'flowline.settings.json'
        if getattr(sys,'frozen',False) and '--smoke-test' not in sys.argv and os.getenv('LOCALAPPDATA'):
            self._pref=Path(os.environ['LOCALAPPDATA'])/'Flowline-7.0'/'Settings'/'preferences.json'
        # The English setup can start the first session in English. Never
        # replace existing preferences, including those from another version.
        if getattr(sys,'frozen',False) and sys.argv[1:]==['--welcome-en'] and os.getenv('LOCALAPPDATA'):
            try:
                self._pref.parent.mkdir(parents=True,exist_ok=True)
                with self._pref.open('x',encoding='utf8') as stream:stream.write('{"lang":"en"}')
            except FileExistsError:pass
            except OSError:self._lang='en'
        self._recent7=[]
        try:
            values=json.loads(self._pref.with_name('flowline7-ui.json').read_text('utf8'))
            self._display7=values if isinstance(values,dict) else {}
        except (OSError,ValueError):self._display7={}
        self._display7=getattr(self,'_display7',{})
        if self._display7.get('remember') is True:
            try:
                paths=json.loads(self._pref.with_name('recent7.json').read_text('utf8'))
                if isinstance(paths,list):self._recent7=[x for x in paths if isinstance(x,str) and Path(x).is_absolute() and Path(x).suffix.lower()=='.inp'][:10]
            except (OSError,ValueError):pass
        self._selected={}
        self._course_ids={'rain','terrain','runoff','measures','network','flood','observed','choice','evidence'}
        self._course_done=set()
        self._lesson_lock=threading.Lock()
        try:
            if self._pref.stat().st_size>16384:return
            settings=json.loads(self._pref.read_text('utf8'))
            done=settings.get('tutorial',[])
            if isinstance(done,list):self._course_done={k for k in done if isinstance(k,str) and k in self._course_ids}
            if settings.get('lang')=='en':self._lang='en'
            for key,name in [('blender','blender.exe'),('skp','sketchupapi.dll')]:
                ref=settings.get(key)
                if not isinstance(ref,dict):continue
                p=Path(ref.get('path',''))
                if p.is_absolute() and p.name.lower()==name and p.is_file() and p.stat().st_mtime_ns==ref.get('modified') and p.stat().st_size==ref.get('bytes'):
                    self._selected[key]=ref
                    setattr(self,'_'+key,str(p))
        except (TypeError,ValueError,OSError,AttributeError):pass
    def _save_preferences(self,key=None):
        try:
            if key:
                path=Path(getattr(self,'_'+key)).resolve(strict=True)
                self._selected[key]=dict(path=str(path),bytes=path.stat().st_size,modified=path.stat().st_mtime_ns)
            self._pref.parent.mkdir(parents=True,exist_ok=True)
            atomic(self._pref,json.dumps(dict(lang=self._lang,tutorial=sorted(self._course_done),**self._selected)).encode())
            return True
        except OSError:return False
    def _ask(self,ext,label='SWMM',name='',directory=''):
        sel=self._window.create_file_dialog(webview.FileDialog.SAVE if name else webview.FileDialog.OPEN,
              directory=str(directory) if directory else (str(self._model.parent) if self._model else ''),
              save_filename=name,file_types=(label+' ('+';'.join('*.'+e for e in ext.split())+')',))
        if sel:
            p=Path(sel[0])
            if name and p.suffix.lower()!='.'+ext:
                raise ValueError('请保留扩展名 / Keep the file extension: .'+ext)
            return p
    def _remember7(self,path):
        item=str(path)
        self._recent7=([item]+[v for v in self._recent7 if v.casefold()!=item.casefold()])[:10]
        if self._display7.get('remember') is True:
            try:
                self._pref.parent.mkdir(parents=True,exist_ok=True)
                atomic(self._pref.with_name('recent7.json'),json.dumps(self._recent7).encode())
            except OSError:pass
    def _open(self,path,demo=False):
        contents,enc=readtext(path)
        if not re.search(r'(?im)^\s*\[\w+\]',contents):
            raise ValueError('未找到 INP 区段 / No INP sections found')
        if not demo:
            import pro7
            pro7.backup(self,path)
        self._enc=enc;self._model=None if demo else path
        return dict(name=path.name,path='' if demo else str(path),text=contents.replace('\r\n','\n'),lang=self._lang,blender=self._blender,sketchup=self._skp,tutorial=sorted(self._course_done))
    def _run(self,source,portable=False):
        if not self._lock.acquire(False):raise RuntimeError('正在运行 / Simulation in progress')
        try:
            self._cancel=False
            if hashlib.sha256(ENGINE.read_bytes()).hexdigest()!=HASH: raise ValueError('SWMM 5.1.010 引擎不匹配 / Unexpected engine binary')
            wd=Path(tempfile.mkdtemp(dir=self._wd))
            norm,extras=prepare(source,wd,self._model.parent if self._model else EXAMPLES,portable=portable)
            (wd/'model.inp').write_bytes(txt(norm).encode('utf8'))
            self._out=None;self._results={}
            flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
            self._proc=subprocess.Popen([str(ENGINE),'model.inp','model.rpt','model.out'],cwd=wd,
                stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,creationflags=flags)
            if self._cancel:self._proc.terminate()
            import pro7
            console=pro7.collect(self,source)
            rpt=wd/'model.rpt'
            report=readtext(rpt)[0] if rpt.is_file() else console
            if self._cancel: return dict(cancelled=True)
            failed=self._proc.returncode!=0 or bool(re.search(r'(?mi)^\s*ERROR\s+\d+',report))
            if rpt.is_file():self._results['rpt']=(rpt,'model.rpt')
            for k,v in extras.items():
                if (wd/k).is_file():self._results[k]=(wd/k,v)
            if not failed:
                try:
                    self._out=Out(wd/'model.out',encoding='utf8')
                    self._results['out']=(wd/'model.out','model.out')
                    (wd/'submitted.txt').write_bytes(source.encode('utf8'))
                    self._jobs[wd.name]=wd
                except (ValueError,OSError) as e:report+='\n\n'+str(e)
            if not self._out and not report.strip():report='SWMM: '+console+' (exit '+str(self._proc.returncode)+')'
            if not rpt.is_file() and (self._proc.returncode & 0xffffffff)==0xC0000135:
                report+='\n缺少求解器所需的 DLL。请先核对 Microsoft Visual C++ 2010 SP1 x86 运行库，再确认程序文件完整。 / A solver DLL is missing. Check Microsoft Visual C++ 2010 SP1 x86 and the program files.'
            return dict(meta=self._out.meta if self._out else None,report=report,extras=extras,job=wd.name if self._out else None)
        finally:
            self._proc=None;self._lock.release()
    def _call(self,m,a):
        if m=='editor7':
            import editor7
            return editor7.dispatch(self,a)
        if m=='mapio7':
            import map_io7
            return map_io7.dispatch(self,a)
        if m=='pro7':
            import pro7
            return pro7.dispatch(self,a,atomic)
        if m=='print7':
            import print7
            return print7.dispatch(self,a)
        if m=='pickInterface7':
            path=self._ask('dat txt csv hsf hot rif int ifc out bin *','SWMM')
            if path:
                if not path.is_file():raise ValueError('文件不存在 / File not found')
                return str(path.resolve())
            return None
        if m=='exportmap7':
            import exportmap7
            return exportmap7.dispatch(self,a)
        if m=='pickHot7':
            p=self._ask('hsf hot dat','SWMM')
            if not p:return
            with p.open('rb') as stream:
                if stream.read(12)!=b'SWMM5-HOTSTA':raise ValueError('热启动文件格式不符 / Invalid SWMM hot start')
            return str(p)
        if m=='close7':
            self._exit7=True
            threading.Timer(0.25,self._window.destroy).start()
            return True
        if m=='listRecent7':return self._recent7
        if m=='recent7':
            path=Path(a['path'])
            if not path.is_file() or path.suffix.lower()!='.inp' or str(path) not in getattr(self,'_recent7',[]):raise ValueError('请选择曾经打开的 INP / Select a recent INP')
            data=self._open(path)
            self._remember7(path)
            return data
        if m=='prefs7':
            return getattr(self,'_display7',{})
        if m=='changePrefs7':
            v=a['values']
            if set(v)-{'proConfig','dense','showObjects','showStandard','showMap','showLegend','units','routing','infil','step','labels','height','width','from','decimals','speed','remember','linkoffsets','gid','nid','cid','sid','roughness','imperv','depth'} or len(json.dumps(v))>49152:raise ValueError('Invalid settings')
            if not all(type(x) in [str,bool,float,int] for x in v.values()):raise ValueError('Invalid setting type')
            self._display7=v
            path=self._pref.with_name('flowline7-ui.json');path.parent.mkdir(exist_ok=True,parents=True)
            atomic(path,json.dumps(v).encode('utf8'))
            atomic(path.with_name('recent7.json'),json.dumps(self._recent7 if v.get('remember') is True else []).encode('utf8'))
            return True
        if m=='guide7':
            guide=HOME/'Guide7.pdf'
            if not guide.is_file():raise ValueError('请参阅随包的 Guide7.pdf / See Guide7.pdf in the desktop bundle')
            os.startfile(guide)
            return True
        if m=='external7':
            from external7 import Registry
            if not hasattr(self,'_tools7'):self._tools7=Registry(self,HOME,EXAMPLES,atomic)
            return self._tools7.call(a)
        if m=='bridge7':
            import bridge7
            if not hasattr(self,'_bridge7'):self._bridge7=bridge7.Bridge(self,HOME,EXAMPLES)
            return self._bridge7.call(a,ENGINE,HASH,prepare)
        if m=='combine7':
            import combine7
            return combine7.dispatch(self,a)
        if m=='folioExample':
            paper=UI/('folio_en.svg' if a.get('english')is True else 'folio_zh.svg')
            return 'data:image/svg+xml;base64,'+base64.b64encode(paper.read_bytes()).decode('ascii')
        if m in ('handoff','pair','surfacePaint','paintPreview','paintApply','concept','station','focus'):
            from handoff import Handoff
            def choose():
                result=self._window.create_file_dialog(webview.FileDialog.FOLDER)
                return Path(result[0]) if result else None
            if m=='focus':
                import focus
                return focus.dispatch(self,ENGINE,HASH,a,choose,HOME)
            if m=='station':
                import station_run
                return station_run.dispatch(self,ENGINE,HASH,a,choose)
            if m=='concept':
                from choice_link import dispatch
                return dispatch(self,ENGINE,HASH,a,choose,HOME)
            if not getattr(self,'_handoff',None):
                self._handoff=Handoff(self._ask,choose,HOME)
            if m in ('paintPreview','paintApply','surfacePaint'):
                import feedback
                if m=='surfacePaint':
                    from paint_link import Session
                    if not getattr(self,'_paint_session',None):self._paint_session=Session(self._handoff)
                    return self._paint_session.dispatch(self,a,ENGINE,HASH)
                return (feedback.preview if m=='paintPreview' else feedback.apply)(self,a)
            if m=='pair':
                from pair_export import Session
                if not getattr(self,'_pair',None):self._pair=Session(self._handoff)
                return self._pair.dispatch(self,a)
            return self._handoff.run(self,a)
        if m.startswith('project'):
            import project
            return project.dispatch(self,m,a)
        if m=='siteMatches':
            import sync_site
            if not self._site or not self._out or self._site.get('partition') or self._site.get('cad'):return None
            job=Path(self._out.path).parent
            if job.name!=a.get('job') or job.name not in self._jobs:return None
            if (job/'submitted.txt').read_bytes()!=a['text'].encode('utf8'):return None
            result=sync_site.preview(a['text'],self._site)
            if result['blocked']:return None
            ids={key.upper():key for key in self._out.meta['ids']['sub']}
            rows=result['rows']
            if not all(r['id'].upper() in ids for r in rows):return None
            matches=[dict(id=ids[r['id'].upper()],name=r['name'],source=r['name']) for r in rows]
            return dict(rows=matches,changes=result['changes'])
        if m in ('syncSitePreview','syncSiteApply'):
            import sync_site
            if not self._site or self._site.get('cad') or self._site.get('partition'):
                raise ValueError('请先读取按对象组织的三维地表 / Load original 3D site objects')
            options=dict(slope=bool(a.get('slope')),map_units=a.get('map_units') or None)
            if m=='syncSitePreview':
                return sync_site.preview(a['text'],self._site,**options)
            return sync_site.apply(a['text'],self._site,ids=a['ids'],token=a['token'],**options)
        if m in ('hourWindows','hourSelection'):
            import hour_set,choice_link
            if m=='hourWindows':return hour_set.windows(a)
            data=hour_set.project(a,a['text'])
            # Check the geometry and eligibility before detaching a user's active file.
            info=choice_link.dispatch(self,ENGINE,HASH,dict(op='inspect',text=data),None)
            if info.get('coarse') or not info.get('grid'):
                raise ValueError('请核对报告时段和雨量计 / Verify rainfall and report settings')
            return dict(text=data,generated=True,path='',name='Windows25-'+info['grid'][0]['grid']['label'][:10]+'.inp')
        if m in ('hourInfo','hourStats','hourSeries','hourCSV','hourProject'):
            import storm25
            return storm25.dispatch(m,a,self)
        if m=='artwork':
            import desktop_art
            return desktop_art.dispatch(HOME,a)
        if m=='yard':
            def yard_destination():
                pick=self._window.create_file_dialog(webview.FileDialog.FOLDER)
                return Path(pick[0]) if pick else None
            return self._yard.handle(self,ENGINE,a,yard_destination)
        if m=='lessonPass':
            key=a.get('id')
            if not isinstance(key,str) or key not in self._course_ids:raise ValueError('课程编号无效 / Unknown lesson')
            with self._lesson_lock:
                self._course_done.add(key)
                if not self._save_preferences():raise OSError('无法保存本机进度 / Cannot save progress')
            return True
        if m=='manual':
            guide=HOME/'Guide.html'
            if not guide.exists() and not getattr(sys,'frozen',False):
                guide=HOME.parent/'offline-manual/Guide.html'
            if not guide.is_file():raise ValueError('缺少使用手册，请检查安装目录 / Missing guide. Check your installation.')
            section={'map':'start','site':'design','climate':'climate','results':'results','compare':'compare','model':'data','atlas':'exchange'}.get(a.get('page'),'start')
            if self._lang=='en':section='english'
            topic=a.get('learn')
            if isinstance(topic,str) and topic in ('start learn yard folded design auto placement shift intake relief section folio raincheck storm node focus paint handoff study exhibit climate results compare data site atlas exchange bridge sketchup blender changes english valeen trouble').split():
                section=topic
            figure=a.get('figure')
            if isinstance(figure,str) and re.fullmatch('[a-z][a-z0-9]{0,72}',figure):section+='--'+figure
            webview.create_window('Flowline   /   '+('User Guide' if self._lang=='en' else '使用手册'),url=guide.as_uri()+'#'+section,width=1140,height=805,min_size=(800,570),text_select=True,zoomable=True)
            return True
        if m in ('soil','soilCSV'):
            import china_soil as soil
            if m=='soilCSV':return soil.csvfile(a['lon'],a['lat'],include_nearby=True)
            point=soil.lookup(a['lon'],a['lat'])
            point['neighbors']=soil.nearby(a['lon'],a['lat'],max_km=12,limit=3) if point.get('reason') in ('nodata','partial') else []
            return point
        if m in ('chmView','chmCSV'):
            import chm_view
            fn=chm_view.view if m=='chmView' else chm_view.export_csv
            return fn(a['lat'],a['lon'],a.get('id',''),a.get('month',0))
        if m in ('metIndex','metNear','metRead','metCSV','metProject','metLoad'):
            import weather
            if m=='metLoad':
                f=self._ask('sqlite','GHCN-Daily')
                return weather.load_optional(f) if f else None
            if m=='metIndex':return weather.index()
            if m=='metNear':return weather.nearby(a['lon'],a['lat'])
            if m=='metCSV':return weather.csvfile(a['kind'],a['id'])
            if a['kind']=='chm':
                import chm_view
                q=chm_view.project(a['id'],a.get('month',0),a.get('provenance')) if m=='metProject' else chm_view.read(a['id'])
            else:q=weather.read(a['kind'],a['id'])
            if m=='metRead':return q
            contents=weather.screening(q,a['month'],a['text'])
            original=a.get('provenance')
            if original:
                x,y=map(float,(original['lon'],original['lat']))
                if not (72<=x<137 and 3<=y<55):raise ValueError('坐标无效 / Invalid point')
                dist=weather.km(x,y,q['lon'],q['lat'])
                contents=contents.replace('[OPTIONS]',f'; Requested WGS84 lon={x:.7f} lat={y:.7f} distance_km={dist:.3f}\n[OPTIONS]',1)
            self._model=None;self._enc='utf8'
            return dict(name='Daily25-'+q['id']+'.inp',text=contents,path='',generated=True)
        if m=='atlas':
            include=a.get('results',False) and self._out is not None
            if include:
                directory=Path(self._out.path).parent
                include=directory.name in self._jobs and (directory/'submitted.txt').read_bytes()==a['text'].encode('utf8')
            current=self._out if include else None
            report=a.get('report') if include else ''
            previous=self._render_cache
            if (previous and previous.source==a['text'] and previous.out is current and
                    previous.report==(report or '') and previous.en==(a.get('lang')=='en')):
                # Share immutable geometry and series, but keep each export's settings independent.
                book=copy.copy(previous)
                book.name=a.get('title') or 'Flowline';book.note=a.get('scenario') or ''
                book.opt=a;book.compare=None
            else:
                book=atlas.Atlas(a['text'],current,report,a)
                self._render_cache=book
            pair=a.get('baseline') or {}
            note=[]
            job=Path(current.path).parent.name if current else None
            if include and job in self._jobs and pair.get('job') in self._jobs and pair['job']!=job:
                def snapshot(key,label):
                    if key not in self._compareCache:
                        wd=self._jobs[key]
                        obj=Out(wd/'model.out',encoding='utf8')
                        snap=scenario.snapshot((wd/'submitted.txt').read_bytes().decode('utf8'),obj,readtext(wd/'model.rpt')[0])
                        if len(self._compareCache)>=3:del self._compareCache[next(iter(self._compareCache))]
                        self._compareCache[key]=snap
                    return dict(self._compareCache[key],name=label)
                b=snapshot(pair['job'],pair.get('title','A'))
                d=snapshot(job,a.get('scenario','B'))
                comparison=scenario.compare(b,d)
                note=comparison['issues']
                if comparison['ok']:book.compare=comparison
            book.ticket=os.urandom(12).hex()
            self._book=book
            gardens={}
            if book.garden:
                controls={row['id']:row for row in book.garden['controls']}
                for key,cid in book.garden['sheets'].items():
                    row=controls[cid]
                    gardens[key]=dict(count=row['count'],area=row['area_m2'],hasReport=row['water'] is not None)
            import profile_path
            profile=profile_path.info(book) if book.poly and book.daily is None else None
            book._profile_problem=(profile or {}).get('error')
            return dict(profile=profile,canProfile=bool(book.links and book.nodes and book.poly and book.daily is None),ticket=book.ticket,issues=note,paired=bool(book.compare),pages=book.names(),results=bool(include),geometry=bool(book.xy or book.poly),units=book.mapunit,sketchup=bool(self._skp),blender=bool(self._blender),site=self._site_source[0].name if self._site_source else None,daily='2025 | Daily precipitation | runoff screening only' in book.source,invalidDaily=book.daily==[],gardens=gardens)
        if m=='sheet':return self._book.page(a['id']).svg()
        if m in ('lastDesign','designPreview','openDesign'):
            bundle=self._design
            if not bundle:return None
            d,info=bundle
            allowed=('Flowline-A1.png','Landscape.png','Artwork/main-clean.png','Artwork/detail-clean.png',
                     'Landscape.psd','Flowline-A1.psd','Flowline-A1.pdf','Landscape.blend','Overlay.skp','Analysis.skp')
            names=[n for n in allowed if n in info['files'] and (d/n).is_file()]
            if m=='lastDesign':
                return dict(names=names,count=info['count'],area=info['area_m2'],id=info['inp'],name=info['file'],folder=d.parent.name,parameters=info.get('parameters'))
            if a.get('file') not in names or a.get('folder')!=d.parent.name:raise ValueError('请重新打开预览 / Refresh the viewer')
            p=d/a['file']
            import exchange
            if not p.resolve().is_relative_to(d.resolve()) or exchange.digest(p)!=info['files'][a['file']]:
                raise ValueError('文件已改变，请从文件夹查看 / Changed on disk. Open the folder to inspect.')
            if m=='openDesign':
                os.startfile(str(p));return True
            if p.suffix!='.png':raise ValueError('PNG only')
            from PIL import Image
            from io import BytesIO
            with Image.open(p) as im:
                width,height=im.size
                im.thumbnail((2280,2880),Image.Resampling.LANCZOS)
                mem=BytesIO();im.save(mem,'PNG')
            return dict(width=width,height=height,src='data:image/png;base64,'+base64.b64encode(mem.getvalue()).decode('ascii'))
        if m=='exportStatus':return self._stage
        if m=='exportFolder' and self._exported:
            os.startfile(str(self._exported));return True
        if m=='openProof':
            import reviewbook
            if self._proof:
                path,meta=self._proof
                if meta['sha256']==a.get('sha') and reviewbook.verify(path,meta['sha256']):
                    webview.create_window('Flowline   /   '+('Design review' if self._lang=='en' else '核对分析图'),
                                          url=path.as_uri(),width=1300,height=850,min_size=(930,580),text_select=True,zoomable=True)
                    return True
            raise ValueError('审图页已更改或移动，请打开原文件夹核对 / Missing or modified proof. Check the export folder.')
        if m=='makeBook':
            if self._printing:raise RuntimeError('已有导出任务 / Export running')
            self._printing=True
            try:
                self._stage=''
                book=self._book
                if not book or ('ticket' in a and a['ticket']!=book.ticket):
                    raise ValueError('预览已更新，请核对后重新导出 / Preview changed. Check the sheets and export again.')
                bundle=a.get('bundle')
                if getattr(book,'_profile_problem',None) and (bundle or '09-Landscape' in a.get('pages',[])):
                    raise ValueError(book._profile_problem)
                if bundle:
                    if not self._blender:raise ValueError('请先在场地页指定 Blender / Locate Blender in Site first')
                    if not book.out or '2025 | Daily precipitation | runoff screening only' in book.source:
                        raise ValueError('请运行短历时模型 / A subdaily model run is required')
                    if bundle['source']=='active':
                        if getattr(self,'_origin',None):
                            import site_origin
                            site_origin.check(self)
                        if not self._site_source:raise ValueError('请先载入场地 / Load a site first')
                        src=self._site_source
                    elif bundle['source']=='example':
                        src=(HOME/'blender'/('Brookside.skp' if self._skp else 'Brookside.json'),1.)
                    else:
                        f=self._ask('skp blend json','Design')
                        if not f:return None
                        src=(f,1.)
                selected=self._window.create_file_dialog(webview.FileDialog.FOLDER)
                if not selected:return None
                dest=Path(tempfile.mkdtemp(dir=selected[0],prefix='Flowline_'+time.strftime('%Y%m%d_%H%M%S_')))
                self._exported=dest
                status=lambda x:setattr(self,'_stage',str(x))
                pending=[]
                result=exporter.save(book,dest,a,self._skp,status,review_pending=pending)
                self._proof=None
                design=None
                if bundle:
                    import exchange
                    path=dest/'Manifest.json'
                    log=json.loads(path.read_text('utf8'))
                    try:
                        design=exchange.write(book,src,dest,bundle,self._skp,self._blender,status)
                        result['files'].extend('Design/'+p for p in [*design['files'],'Link.json'])
                        result['warnings']=design['warnings']
                        self._design=(dest/'Design',design)
                        result['hasDesign']=True
                        log['design']=design
                    except Exception as ex:
                        result['errors'].append('Design · '+str(ex))
                    log.update(errors=result['errors'],files=result['files'])
                    path.write_text(json.dumps(log,indent=2,ensure_ascii=False),'utf8')
                if pending:
                    import reviewbook
                    path=dest/'Manifest.json'
                    log=json.loads(path.read_text('utf8'))
                    try:
                        status('离线审图 / Offline viewer')
                        meta=reviewbook.render(book,dest,pending[0],result['files'],design)
                        self._proof=(dest/reviewbook.NAME,meta)
                        log['review']=result['review']=meta
                        result['files'].append(reviewbook.NAME)
                    except Exception as ex:result['errors'].append('Review.html · '+str(ex))
                    log.update(errors=result['errors'],files=result['files'])
                    path.write_text(json.dumps(log,indent=2,ensure_ascii=False),'utf8')
                return result
            finally:self._printing=False
        if m=='init':
            arg=sys.argv[1] if len(sys.argv)>1 else ''
            explicit=arg.lower().endswith('.inp')
            workspace=len(sys.argv)==2 and arg.lower().endswith('.flowline')
            notes=[]
            en=self._lang=='en'
            try:
                data=self._open(Path(arg).resolve(strict=True)) if explicit else self._open(EXAMPLES/'Brookside.inp',True)
            except (OSError,ValueError,RuntimeError):
                if '--smoke-test' in sys.argv:raise
                # No links to the failed input, installed sample or a writable file.
                # The regular blank.inp contains a synthetic storm. Keep recovery dry.
                self._model=None
                self._enc='utf8'
                text='[TITLE]\n; Empty recovery draft\n\n[OPTIONS]\nFLOW_UNITS LPS\n\n[MAP]\nDIMENSIONS 0 0 1000 700\nUNITS METERS\n'
                data=dict(name='blank.inp',path='',text=text,recovery=True,lang=self._lang,
                          blender=self._blender,sketchup=self._skp,tutorial=sorted(self._course_done))
                if explicit:
                    notes.append('The requested INP could not be opened. This is an empty draft. Use Open to select a readable model.' if en else
                                 '未能打开指定的 INP。当前为无降雨的空白草稿，请用「打开」重新选择可读模型。')
                else:
                    notes.append('The startup example is unavailable. Open an INP or restore the complete distribution.' if en else
                                 '启动示例缺失或不可读。可以打开其他 INP，或恢复完整软件包。')
            data['project']=workspace
            fonts=Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
            if os.name=='nt' and not all((fonts/f).is_file() for f in ('msyh.ttc','msyhbd.ttc')):
                notes.append('Missing Microsoft YaHei or YaHei Bold. Some sheets may fail even in English. Restore Windows fonts before export.' if en else
                             '未找到微软雅黑常规或粗体。部分中英文出图可能失败，请在出图前恢复 Windows 的这两款字体。')
            if notes:data['startupWarning']=' '.join(notes)
            return data
        if m=='focusSample':
            import focus_sample
            return focus_sample.dispatch(HOME,a)
        if m=='language':
            self._lang=a['lang']
            self._save_preferences()
            return True
        if m=='dirty':
            self._dirty=a['value'];return True
        if m=='example':
            return self._open(EXAMPLES/(['blank','Brookside','RainGarden','WaterQuality'][int(a['index'])]+'.inp'),True)
        if m=='open':
            p=self._ask('inp')
            if p:
                data=self._open(p)
                self._remember7(p)
                return data
            return None
        if m=='detachDraft':
            self._model=None;self._enc='utf8'
            return True
        if m=='saveDraftCopy':
            # This checkpoint never retargets the active project or overwrites a model.
            p=self._ask('inp','SWMM',Path(a['name']).stem+'-Draft.inp')
            if not p:return None
            contents=txt(a['text']).encode('utf8')
            try:
                with p.open('xb')as f:f.write(contents)
            except FileExistsError:
                raise ValueError('该文件名已存在。请换一个新名称，原文件未改。 / Name already in use. Choose a new one. The original is unchanged.')
            if p.read_bytes()!=contents:
                raise ValueError('副本核验未通过，当前工程仍保留 / Could not verify the copy. Project retained.')
            return p.name
        if m=='save':
            p=self._model if not a.get('as') else None
            # The UI may have moved between a design and its baseline. A stale target
            # can only force a file dialog, never give the caller a new write path.
            if p and 'target' in a and a['target']!=str(p):p=None
            if not p:p=self._ask('inp','SWMM',Path(a['name']).stem+'.inp')
            if p:
                import pro7
                text=pro7.delimit(self,a['text'])
                try:data=txt(text).encode(self._enc)
                except UnicodeEncodeError:
                    data=txt(text).encode('utf8');self._enc='utf8'
                atomic(p,data);self._model=p;self._remember7(p)
                return dict(name=p.name,path=str(p))
        if m=='run':return self._run(a['text'])
        if m=='stop':
            self._cancel=True
            if self._proc and self._proc.poll() is None:self._proc.terminate()
            return True
        if m=='nodePeaks':
            current=self._out
            if current is None:return None
            job=Path(current.path).parent.name
            if job!=a.get('job') or job not in self._jobs:return None
            peaks=current.node_peaks(a.get('code'))
            return peaks if current is self._out else None
        if m in ['slice','series']:
            return getattr(self._out,m)(**a)
        if m=='saveText' and a['ext'] in ['txt','csv','svg','rpt','json','inp','html']:
            ext=a['ext'];p=self._ask(ext,'Flowline',Path(a['name']).stem+'.'+ext)
            if p:
                atomic(p,a['text'].encode('utf-8-sig' if ext=='csv' else 'utf8'));return str(p)
        if m in ('observedExample','observedPreview','observedExport'):
            import obs_export
            return obs_export.dispatch(self,m,a,UI)
        if m=='readObserved':
            from read_observed import read_observed
            p=self._ask('csv txt tsv dat','Data')
            return read_observed(p) if p else None
        if m=='readCSV':
            p=self._ask('csv txt','Data')
            if p:return readtext(p)[0]
        if m=='readResult':
            # Read only the selected file. A neighbouring file with the same stem
            # can be from any run. Preserve the active job even on a failed read.
            p=self._ask('out rpt','SWMM')
            if not p:return None
            ext=p.suffix.lower()
            if ext not in ('.out','.rpt'):raise ValueError('请选择 OUT 或 RPT / Select OUT or RPT')
            wd=Path(tempfile.mkdtemp(prefix='outside-',dir=self._wd))
            target=wd/('view'+ext)
            original=p.stat()
            shutil.copyfile(p,target)
            end=p.stat()
            if (original.st_size,original.st_mtime_ns)!=(end.st_size,end.st_mtime_ns) or end.st_size!=target.stat().st_size:
                raise ValueError('文件仍在变化，请稍后重试 / File changed during reading')
            new=Out(target) if ext=='.out' else None
            report='' if new else readtext(target)[0]
            if not new and not report.strip():raise ValueError('报告为空 / Empty report')
            linked=False
            if new and self._out and Path(self._out.path).parent.name==a.get('job') and a.get('job') in self._jobs:
                local=Path(self._out.path)
                if local.stat().st_size==end.st_size:
                    with local.open('rb')as one,target.open('rb')as two:
                        linked=hashlib.file_digest(one,'sha256').digest()==hashlib.file_digest(two,'sha256').digest()
            from types import SimpleNamespace
            self._reader=SimpleNamespace(token=wd.name,_out=new,_window=self._window)
            return dict(meta=new.meta if new else None,report=report,external=p.name,reader=wd.name,identical=linked)
        if m=='reader':
            current=getattr(self,'_reader',None)
            if not current or current.token!=a.get('session'):raise ValueError('外部阅读已结束 / File viewer closed')
            action=a['action'];args=a.get('args') or {}
            if action=='close':
                self._reader=None
                return True
            if current._out and action in ('series','slice'):return getattr(current._out,action)(**args)
            if current._out and action in ('observedExample','observedPreview','observedExport'):
                import obs_export
                return obs_export.dispatch(current,action,args,UI)
            raise ValueError('未知的读取请求 / Unknown file request')
        if m=='export':
            source,name=self._results[a['key']]
            ext=source.suffix[1:].lower()
            target=self._ask(ext,'SWMM',Path(a.get('name') or name).stem+'.'+ext)
            if target:
                if source.resolve()!=target.resolve():shutil.copyfile(source,target)
                return str(target)
        if m=='background':
            p=self._ask('png jpg jpeg bmp wmf emf','Image')
            if p:
                import map_io7
                return map_io7.selected_image(p)['src']
        if m=='blender':
            p=self._ask('exe','Blender')
            if p and p.name.lower()=='blender.exe' and p.is_file():
                self._blender=str(p)
                self._save_preferences('blender')
            return self._blender
        if m=='sketchup':
            p=self._ask('exe dll','SketchUp')
            if p and p.name.lower() in ('sketchup.exe','sketchupapi.dll') and p.with_name('SketchUpAPI.dll').is_file():
                self._skp=str(p.with_name('SketchUpAPI.dll'))
                self._save_preferences('skp')
            return self._skp
        if m=='cadProbe':
            p=self._ask('dxf','AutoCAD')
            if not p:return None
            d=dxf_import.probe(p)
            self._cad=p
            return dict(d,filename=p.name,units=list(dxf_import.SCALES))
        if m=='cadRead':
            if not self._cad:raise ValueError('请选择 DXF / Choose DXF')
            data=dxf_import.read_dxf(self._cad,a['layers'],a['unit'],a.get('labels'),a.get('prefix'))
            tmp=Path(tempfile.mkdtemp(dir=self._wd))/'plan.json';tmp.write_text(json.dumps(data),'utf8')
            site=terrain.read_site(tmp)
            c=data['cad']
            assert len(site['zones'])==c['zoneCount'] and math.isclose(site['area'],c['areaM2'],rel_tol=1e-8)
            site['cad']=c
            site['warnings'][:0]=data['warnings']
            self._site_source=None;self._site=site
            return dict(name=self._cad.name,**site)
        if m=='siteCover':
            import site_origin,io
            from PIL import Image
            if not getattr(self,'_lesson_cover',None):
                with Image.open(site_origin.example(HOME,BASE,'png')) as pic:
                    pic.thumbnail((920,690),Image.Resampling.LANCZOS)
                    mem=io.BytesIO()
                    pic.convert('RGB').save(mem,'JPEG',quality=89)
                    self._lesson_cover='data:image/jpeg;base64,'+base64.b64encode(mem.getvalue()).decode()
            return self._lesson_cover
        if m in ('site','partitionSite'):
            lesson=m=='site' and a.get('lesson') is True
            if m=='partitionSite':
                if not self._site_source:raise ValueError('请先载入场地 / Load a site first')
                p,scale=self._site_source
            elif lesson:
                import site_origin
                p,scale=site_origin.example(HOME,BASE,'json'),1.
            else:
                p=BASE/'blender'/'watershed.json' if a.get('terrainSample') else BASE/'blender'/'sample.json' if a.get('sample') else self._ask('blend skp obj json','Site')
                scale=float(a.get('scale',1))
            if p:
                import site_origin
                original_faces={}
                signature=site_origin.file_sha(p)
                if p.suffix.lower()=='.skp':
                    q=Path(tempfile.mkdtemp(dir=self._wd))/'mesh.json'
                    skp.convert(p,q,'read',self._skp)
                    site=terrain.read_site(q,self._blender,scale,split=a.get('split'),original_faces=original_faces)
                    site['warnings'].insert(0,dict(zh='SketchUp 按组和组件拆分，英寸已转米。请核对隐藏图层、遮挡和重叠面。',en='SketchUp groups and components converted to metres. Review hidden tags and overlapping surfaces.'))
                else:site=terrain.read_site(p,self._blender,scale,split=a.get('split'),original_faces=original_faces)
                site_origin.load(self,site,p,scale,signature,original_faces)
                return dict(name=p.name,lesson=lesson,**site)
        if m=='weatherLesson':
            import site_weather
            return site_weather.study(self,a,ENGINE,HASH,HOME,BASE)
        if m=='siteEvent':
            import site_event
            return site_event.dispatch(self,a,ENGINE,HASH)
        if m in ('generate','buildSite'):
            import exposure
            exposure.require(self._site,a.get('exposureReviewed'))
            zones=[dict(z) for z in self._site['zones']]
            for key,column in [('imperv','values'),('width','widths'),('slope','slopes')]:
                for z,v in zip(zones,a.get(column,[])):z[key]=v
            if self._site.get('cad'):
                levels=a.get('levels') or []
                if len(levels)!=len(zones) or len(a.get('slopes',[]))!=len(zones) or any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in levels) or any(not float(z['slope'])>=.01 for z in zones):
                    raise ValueError('请填写出口高程和坡度 / Supply elevations and slopes')
                for z,v in zip(zones,levels):z['outlet']=[*z['outlet'][:2],v]
            data=terrain.build_inp(dict(self._site,zones=zones),a['rain'],a['imperv'])
            if self._site.get('cad'):
                data=data.replace('[TITLE]','[TITLE]\n; 2D DXF. Outfall XY are schematic. Confirm levels, outlet locations and routing.',1)
            if m=='generate':
                import site_origin
                site_origin.register(self,data)
                self._model=None;self._enc='utf8'
            return dict(name='Site.inp',path='',text=data)
        if m=='folder':
            p=HOME/({'blender':'blender'}.get(a.get('type'),'examples'))
            os.startfile(str(p));return True
        return None
    def call(self,method,args):
        try:return {'data':self._call(method,args or {})}
        except Exception as e:return {'error':str(e) or type(e).__name__}
    def _closing(self):
        worker=getattr(getattr(self,'_paint_session',None),'phase_worker',None)
        if worker:
            worker.cancel()
            return False
        if self._lock.locked() and getattr(getattr(self,'_concept',None),'shift',None):
            try:self._window.evaluate_js("window.MoveStudio?.pending()")
            except Exception:pass
            return False
        if self._yard.lock.locked():
            try:self._window.evaluate_js("window.YardLesson?.pending()")
            except Exception:pass
            return False
        active=getattr(self,'_concept',None)
        station=getattr(self,'_station',None)
        focus=getattr(self,'_focus_job',None)
        from_menu=getattr(self,'_exit7',False)
        self._exit7=False
        if self._dirty or self._proc or self._printing or (active and active.lock.locked()) or ((station or focus) and self._lock.locked()):
            if not self._window.create_confirmation_dialog('Flowline','仍有未保存的修改或正在运行的计算。退出？' if self._lang=='zh' else 'There are unsaved changes or a simulation in progress. Exit?'):return False
        if not from_menu and self._results.get('out'):
            try:
                if self._window.evaluate_js("!!window.Pro7?.wantsSave()"):
                    self._window.evaluate_js("setTimeout(()=>Pro7.offer().then(ok=>ok&&api('close7')).catch(e=>toast(e.message,true)),50);true")
                    return False
            except Exception:pass
        if active:active.cancel()
        if station:station.stop.set()
        if focus:focus.stop.set()
        if self._proc:self._call('stop',{})
        return True

if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='--section-skp':
        import section_solid
        sys.exit(section_solid.worker(sys.argv[2:]))
    if len(sys.argv)==5 and sys.argv[1]=='--relief-skp':
        import relief_skp
        sys.exit(relief_skp.worker(sys.argv[2:]))
    if len(sys.argv)==6 and sys.argv[1]=='--yard-skp':
        import yard_models
        sys.exit(yard_models.worker(sys.argv[2:]))
    if len(sys.argv)==6 and sys.argv[1]=='--skp-worker':
        sys.exit(skp.worker(sys.argv[2:]))
    app=Studio()
    test='--smoke-test' in sys.argv
    try:markup=desktop_document(html())
    except (OSError,UnicodeError):
        if test or os.name!='nt' or not getattr(sys,'frozen',False):raise
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,
            '界面资源缺失或无法读取。请完整解压便携包或重新安装。\n'
            'Some interface files are missing or unreadable. Extract the full portable package or reinstall.',
            'Flowline',0x10)
        raise SystemExit(1)
    window=webview.create_window(TITLE,html=markup,js_api=app,width=1016 if test and '--compact7' in sys.argv else 1370,height=685 if test and '--compact7' in sys.argv else 860,min_size=(1000,640),hidden=test,maximized=not test,
                                 background_color='#f4f7f8',text_select=True,zoomable=False)
    app._window=window
    # The hidden verifier never opens a user's work. Its undo test intentionally
    # leaves a detached, dirty scratch copy. Only interactive windows need a prompt.
    if not test:window.events.closing+=app._closing
    def smoke():
        try:
            for i in range(100):
                time.sleep(.2)
                if window.evaluate_js('!!document.querySelector("#network .subshape")'):break
            result=[window.evaluate_js("document.body.innerText.substring(0,400)")]
            window.run_js('document.getElementById("run").click()')
            for i in range(100):
                time.sleep(.2)
                if app._out and window.evaluate_js('!!document.querySelector("#timeSlider")'):break
            result.append(window.evaluate_js("document.body.innerText.slice(-500)"))
            result.append(app._out.meta['n'] if app._out else None)
            if '--parity7' in sys.argv:
                import parity7
                parity7.verify(window,app,HOME,EXAMPLES)
            if '--verify7' in sys.argv:
                import verify7
                verify7.check(window,app,HOME)
            if '--routes7' in sys.argv:
                import route7
                route7.verify(window,app)
                route7.extra(window,app,HOME,EXAMPLES)
            if '--verify-phases' in sys.argv:
                import verify_phase
                verify_phase.check(window,app,HOME)
            if '--verify-field' in sys.argv:
                import verify_field
                verify_field.check(window,app,HOME)
            if '--verify-design' in sys.argv:
                wd=Path(tempfile.mkdtemp(prefix='design-',dir=Path.cwd()))
                sketch=wd/'site.json'
                skp.convert(HOME/'blender/sample.skp',sketch,'read',app._skp)
                sites=[terrain.read_site(sketch),terrain.read_site(HOME/'blender/sample.blend',app._blender)]
                assert all(abs(st['area']-4608)<.01 for st in sites)
                checks=app._call('site',{'terrainSample':True})
                split=app._call('partitionSite',{'split':{'min_area':50,'max_zones':12,'fill':True}})
                assert len(split['zones'])==3
                first=app._open(EXAMPLES/'Brookside.inp')['text']
                baseline=app._run(first)
                b=scenario.snapshot(first,app._out,baseline['report'],'溪畔社区')
                inp=app._open(EXAMPLES/'RainGarden.inp')['text']
                sim=app._run(inp)
                book=atlas.Atlas(inp,app._out,sim['report'],dict(title='溪畔社区 · 雨水花园',scenario='方案 02   /   合成降雨示例',lang='zh'))
                book.compare=scenario.compare(b,scenario.snapshot(inp,app._out,sim['report'],'雨水花园'))
                assert book.compare['ok'] and len(book.names())==10 and len(book.compare['sub'])==12
                assert book.garden and book.garden['count']==14 and book.garden['area_m2']==1920
                options=dict(formats=['pdf','svg','psd','png','skp','shp','dxf','native','html'],dpi=150,pages=[x['id'] for x in book.names()])
                dst=wd/'atlas';dst.mkdir()
                exported=exporter.save(book,dst,options,app._skp)
                assert not exported['errors'],exported['errors']
                skp.convert(dst/'Catchments.skp',wd/'out.json','read',app._skp)
                assert len(terrain.read_site(wd/'out.json')['zones'])==12
                lesson=HOME/'blender/SketchUp/Practice'
                lesson_input=(lesson/'before.inp').read_text('ascii')
                for step_name,expected in (('base',0),('saved',2),('cleared',0),('zero',2)):
                    parsed=wd/('practice-'+step_name+'.json')
                    skp.convert(lesson/(step_name+'.skp'),parsed,'read',app._skp)
                    app._site=terrain.read_site(parsed)
                    check=app._call('syncSitePreview',dict(text=lesson_input))
                    assert check['changes']==expected and check['blocked']==0,(step_name,check)
                    if step_name=='saved':
                        value=app._call('syncSiteApply',dict(text=lesson_input,token=check['token'],ids=['S1','S2']))
                        assert value==(lesson/'after.inp').read_text('ascii')
                app._cad=dst/'Network.dxf'
                dx=app._call('cadRead',dict(layers=['SUBCATCH'],labels=['LABEL'],unit='m',prefix='S'))
                assert len(dx['zones'])==12 and dx['cad']['labelsMatched']==12 and abs(dx['area']-290428)<1e-5
                assert len(list(dst.glob('*.psd')))==10 and all(b'TySh' in p.read_bytes() for p in dst.glob('*.psd'))
                assert (dst/'RainGardens.csv').is_file()
                import exchange,rainboard
                copy_info=exchange.write(book,(HOME/'blender/Brookside.skp',1.),wd,dict(style='landscape',pixels=3600,poster=True,posterDpi=150),app._skp,app._blender,lambda value:None)
                assert not copy_info['warnings'],copy_info
                assert {'Landscape.blend','Landscape.psd','Landscape.png','Overlay.skp','Analysis.skp'}.issubset(copy_info['files'])
                assert copy_info['parameters']['total']==12 and copy_info['parameters']['site_copy']
                skp.convert(wd/'Design/Analysis.skp',wd/'model-copy.json','read',app._skp)
                for candidate in [wd/'model-copy.json',wd/'Design/ModelSite.json']:
                    app._site=terrain.read_site(candidate)
                    assert len(app._site['zones'])==12
                    assert all(abs(float(z['imperv'])-book.imp[z['name']])<1.e-6 for z in app._site['zones'])
                    same=app._call('syncSitePreview',dict(text=inp))
                    assert not same['changes'] and not same['blocked']
                assert b'TySh' in (wd/'Design/Landscape.psd').read_bytes()
                import reviewbook
                names=options['pages']
                core=reviewbook.a3_payload(book,names,[book.page(k) for k in names])
                trial=reviewbook.render(book,wd,core,['Design/'+k for k in copy_info['files']],copy_info)
                assert trial['count']==12 and trial['sheets'][:2]==['Flowline-A1','Landscape']
                assert reviewbook.verify(wd/'Review.html',trial['sha256'])
                assert copy_info['poster']['editable_text_layers']>60 and (wd/'Design/Flowline-A1.pdf').is_file()
                with tempfile.TemporaryDirectory(dir=wd) as temp:
                    back=exchange.prepare(book,wd/'Design/Landscape.blend',1.,app._skp,app._blender,Path(temp))[0]
                    assert abs(back['area_m2']-290428)<.1 and back['catchments']==12
                app._site=terrain.read_site(HOME/'blender/S2-Design.json')
                preview=app._call('syncSitePreview',dict(text=inp))
                assert preview['changes']==1 and not preview['blocked']
                changed=app._call('syncSiteApply',dict(text=inp,token=preview['token'],ids=['S2']))
                assert sum(a!=b for a,b in zip(changed.splitlines(),inp.splitlines()))==1
                assert any(v[0]=='S2' and float(v[4])==42.5 for v in atlas.section_rows(changed)['SUBCATCHMENTS'])
                from ps_feedback import read_feedback
                paint=read_feedback(HOME/'blender/09-Landscape-painted.psd',book,preview=False)
                assert paint['totals']['changed']==3 and abs(paint['totals']['removed_m2']-8304.77486)<.01
                app._design=(wd/'Design',copy_info)
                trial=app._call('handoff',dict(op='last',text=inp))
                assert trial['strong'] and trial['keyOK'] and trial['complete'] and not trial['analysis']['issues']
                assert trial['analysis']['matched']==12 and trial['eligibility']=='same'
                assert app._call('handoff',dict(op='preview',key='Landscape.png',token=trial['token']))['width']==3600
                app._call('handoff',dict(op='clear'))
                proof=app._call('designPreview',dict(file='Flowline-A1.png',folder=wd.name))
                assert proof['width']==3508 and proof['height']==4967
                inventory=app._call('hourInfo',{})
                assert inventory.get('available') and inventory['complete'] and inventory['missing']==0
                if inventory['available']:
                    point=dict(lon=116.4074,lat=39.9042)
                    hr=app._call('hourStats',point)
                    assert hr['missing']==0 and abs(hr['total']-1001.8614)<.001
                    storm=app._call('hourProject',dict(**point,start=5711,end=5735,text=inp))
                    assert 'MERRA25' in storm['text']
                    sr=app._run(storm['text'])
                    response=atlas.Atlas(storm['text'],app._out,sr['report'],dict(lang='zh'))
                    assert [v['id'] for v in response.names()][-2:]==['11-Event','12-RainGarden'] and response.event['n']==12
                    assert abs(response.water['Total Precipitation']-80.4662)<.002
                    assert '一场雨的时间线' in response.page('11-Event').svg()
                chm_location=dict(lon=120.25,lat=30.25)
                chm=app._call('chmView',chm_location)
                assert chm['id']=='CHM-122-482' and not chm['other'] and len(chm['cells'])==49
                assert chm['pair']['shared']==364 and chm['series']['peak_day']=='2025-07-12'
                assert abs(chm['series']['total']-1519.6039647917219)<1e-8
                alt=app._call('metProject',dict(kind='chm',id=chm['id'],month=7,text=inp,provenance=chm_location))['text']
                assert 'START_DATE 06/30/2025' in alt and 'END_TIME 20:00:00' in alt
                alt_run=app._run(alt)
                vol=atlas.Atlas(alt,app._out,alt_run['report'],dict(lang='zh'))
                assert vol.water['Total Precipitation']==408.777 and '与库中日值一致' in vol.page(rainboard.ID).svg()
                q=app._call('metRead',dict(kind='grid',id='CPC-120.25-30.25'))
                assert len(q['data'])==365 and abs(sum(z[1] for z in q['data'])-1619.224)<.01
                assert app._call('soil',dict(lon=104,lat=30))['wv33Pct']==34.5
                rain=app._call('metProject',dict(kind='grid',id=q['id'],month=0,text=inp,provenance=dict(lon=120.15,lat=30.27)))['text']
                assert 'Requested WGS84' in rain and '[OPTIONS]' in rain.splitlines()
                sr=app._run(rain)
                rain_book=atlas.Atlas(rain,app._out,sr['report'],dict(title='全年水量初筛',lang='zh'))
                assert rain_book.names()[-1]['id']==rainboard.ID and rain_book.water['Total Precipitation']==1619.224
                assert '一年的雨' in rain_book.page(rainboard.ID).svg()
                result.append(dict(dxf_area=dx['area'],dxf_labels=dx['cad']['labelsMatched'],pages=len(book.names()),skp_area=sites[0]['area'],blend_area=sites[1]['area'],split=len(split['zones']),files=len(exported['files'])))
            if '--verify-demos' in sys.argv:
                def wait_ui(expr,attempts=150):
                    for _ in range(attempts):
                        if window.evaluate_js(expr):return
                        time.sleep(.1)
                    raise AssertionError(expr+' '+window.evaluate_js("document.body.innerText.slice(-450)"))
                checks=[]
                for ix,(sheet,n) in enumerate([('08-Comparison',47),('08-Comparison',47),('11-Event',720),('10-Rainfall',1460)]):
                    wait_ui("!ProjectBook.busy() && !Workbench.busy() && !running")
                    window.run_js("ProjectBook.studies();void 0")
                    wait_ui("!!document.querySelector('#dialog[open] [data-study]')")
                    window.run_js(f"document.querySelectorAll('#dialog [data-study]')[{ix}].click()")
                    wait_ui("document.querySelector('#dialog[open] #prMode')?.value==='-1'")
                    window.run_js("document.querySelector('#dialog #ok').click()")
                    wait_ui("!ProjectBook.busy() && !!document.querySelector('#axpreview:not([hidden])')")
                    detail=window.evaluate_js("[PlateStudio.archive().current,meta.n,Compare.count(),name]")
                    assert detail[:3]==[sheet,n,int(ix<2)],detail
                    checks.append(detail)
                    if ix==0 and (HOME.parent/'Studio/Revision/Design/Link.json').is_file():
                        window.run_js("Handoff.open('revision');void 0")
                        wait_ui("!!document.querySelector('#hxThumb:not([hidden])')")
                        window.run_js("""document.querySelector('#hx [data-tab="model"]').click()""")
                        wait_ui("document.querySelectorAll('#hxPanel tbody tr').length===12")
                        window.run_js("""document.querySelector('#hxPanel [data-hx="current"]').click()""")
                        wait_ui("document.querySelectorAll('#hxPanel tr.drift').length===3")
                        window.run_js("""document.querySelector('#hxPanel [data-hx="sync"]').click()""")
                        wait_ui("!!document.querySelector('#dialog[open] #syncslope')")
                        window.run_js("document.querySelector('#dialog #ok').click()")
                        wait_ui("document.querySelectorAll('#dialog [data-synci]:checked').length===3")
                        picked=window.evaluate_js("""Array.from(document.querySelectorAll('#dialog [data-synci]:checked'),v=>v.closest('tr').cells[1].textContent.split(' / ')[0])""")
                        assert sorted(picked)==['S1','S2','S6'],picked
                        window.run_js("document.querySelector('#dialog #abort').click()")
                        wait_ui("!document.querySelector('#dialog[open]') && !!meta")
                        Path('handoff.json').write_text(json.dumps(picked),'utf8')
                        if (HOME.parent/'Studio/Comparison/Comparison.json').is_file():
                            window.run_js("DesignPair.open();void 0")
                            wait_ui("!!document.querySelector('#dialog[open] [data-duo=demo]')")
                            window.run_js("document.querySelector('[data-duo=demo]').click()")
                            wait_ui("document.querySelectorAll('.pf-row').length===3 && Array.from(document.querySelectorAll('.pf-img img')).filter(v=>v.complete&&v.naturalWidth===1740).length===2")
                            assert window.evaluate_js("document.querySelector('.pf-metric').innerText.includes('8,304.77')")
                            window.run_js("document.querySelector('[data-cmd=all]').click()")
                            wait_ui("document.querySelectorAll('.pf-row').length===12")
                            window.run_js("document.querySelectorAll('.pf-row')[2].click()")
                            wait_ui("document.querySelector('.pf-zone span')?.textContent==='S2'")
                            pair_check=window.evaluate_js("[document.querySelector('.pf-metric').innerText,document.querySelector('.pf-detail').innerText,document.querySelectorAll('.pf-row').length]")
                            Path('pair.json').write_text(json.dumps(pair_check,ensure_ascii=False),'utf8')
                            if (HOME.parent/'Studio/Comparison/Hydrographs.csv').is_file():
                                wait_ui("!!document.querySelector('[data-duo=map]')")
                                window.run_js("document.querySelector('[data-cmd=time]').click();document.querySelector('[data-zone=\"0\"]').dispatchEvent(new MouseEvent('click',{bubbles:true}));document.querySelector('[data-peak=\"3\"]').click()")
                                wait_ui("document.querySelector('.pt-now').innerText.includes('09:05') && document.querySelector('.pt-values:last-child')!==null")
                                window.run_js("document.querySelector('[data-duo=map]').click()")
                                wait_ui("!!document.querySelector('#resumePair') && cart.selected()==='S6' && cart.index===12 && document.querySelector('#selectedValue strong')?.innerText.includes('372.772')")
                                window.run_js("cart.locate('S1',13);document.querySelector('#resumePair').click()")
                                wait_ui("document.querySelector('.pt-now')?.innerText.includes('09:10') && document.querySelector('.pf-zone span')?.innerText==='S1'")
                                check=window.evaluate_js("[document.querySelector('.pt-slider b').innerText,document.querySelectorAll('.pt-values')[1].innerText]")
                                Path('linked.json').write_text(json.dumps(check,ensure_ascii=False),'utf8')
                            window.run_js("document.getElementById('ok').click()")
                            wait_ui("!document.querySelector('#dialog[open]') && !!meta")
                            if (HOME/'Works.json').exists():
                                window.run_js("Workbench.open();void 0")
                                wait_ui("!!document.querySelector('#dialog[open] #homeWorks')")
                                window.run_js("document.getElementById('homeWorks').click()")
                                wait_ui("document.querySelector('.wk-lib img')?.dataset.ready==='0'")
                                window.run_js("document.getElementById('wk-prev').click()")
                                if (HOME.parent/'Studio/Study/Study.json').is_file():
                                    wait_ui("document.querySelector('.wk-lib img')?.dataset.ready==='22'")
                                    window.run_js("document.getElementById('wk-study').click()")
                                    wait_ui("document.getElementById('stImage')?.naturalWidth>1500 && !document.querySelector('.duo-busy')")
                                    info=window.evaluate_js("[document.getElementById('stZone').value,document.getElementById('stIndex').innerText,document.getElementById('stResult').innerText]")
                                    Path('study.json').write_text(json.dumps(info),'utf8')
                                    window.run_js("document.getElementById('stStudy').click()")
                                    wait_ui("document.getElementById('stLevel')?.textContent==='19.92'")
                                    probe=window.evaluate_js("['stZoneHere','stStation','stLevel','stFlows'].map(id=>document.getElementById(id).textContent)")
                                    window.run_js("document.getElementById('stGap').click()")
                                    wait_ui("document.getElementById('stLevel')?.textContent==='—'")
                                    probe+=window.evaluate_js("['stLevel','stFlows'].map(id=>document.getElementById(id).textContent)")
                                    Path('transect.json').write_text(json.dumps(probe),'utf8')
                                    window.run_js("document.getElementById('ok').click()")
                                    wait_ui("!document.querySelector('#dialog[open]') && !!meta")
                                    window.run_js("SheetLibrary.open();void 0")
                                    wait_ui("document.querySelector('.wk-lib img')?.dataset.ready==='0'")
                                    window.run_js("document.querySelector('[data-wk=\"19\"]').click()")
                                wait_ui("document.querySelector('.wk-lib img')?.dataset.ready==='19'")
                                checksheet=window.evaluate_js("[document.querySelectorAll('[data-wk]').length,document.querySelector('.wk-controls b').innerText]")
                                window.run_js("document.getElementById('wk-site').click()")
                                wait_ui("!!document.querySelector('#pvExample')")
                                window.run_js("document.getElementById('pvExample').click()")
                                wait_ui("!!document.querySelector('.pv-stage canvas')")
                                window.run_js("document.querySelector('[data-pv=iso]').click();document.querySelector('[data-pv-index=\"1\"]').click();document.getElementById('pvt-done').click()")
                                wait_ui("!document.querySelector('.pv-dialog') && !!meta")
                                Path('folio.json').write_text(json.dumps(checksheet),'utf8')
                                if (HOME.parent/'Studio/Return/Cross/Proposal.json').is_file():
                                    window.run_js("navigate('atlas');void 0")
                                    wait_ui("!!document.querySelector('#axpreview:not([hidden])')")
                                    window.run_js("document.getElementById('axredraw').click()")
                                    wait_ui("!!document.querySelector('#dialog[open] #rrCross')")
                                    window.run_js("document.getElementById('rrCross').click()")
                                    wait_ui("document.querySelectorAll('.rr-review .pv-list button').length===4")
                                    window.run_js("document.querySelector('#rrImage').click()")
                                    wait_ui("document.querySelector('#rrArt:not([hidden]) img')?.naturalWidth===1754")
                                    rec=window.evaluate_js("[document.querySelector('.rr-review .pv-total strong').innerText,document.querySelector('.rr-review .pv-detail header strong').innerText]")
                                    window.run_js("document.getElementById('rrClose').click()")
                                    wait_ui("!document.querySelector('.rr-review') && !!meta")
                                    Path('redraw.json').write_text(json.dumps(rec),'utf8')
                Path('studies.json').write_text(json.dumps(checks,ensure_ascii=False),'utf8')
                if (HOME.parent/'Studio/FocusStudy/Exercise.json').is_file():
                    # The user can inspect the precomputed sample without a solver or a 3D application.
                    unchanged=window.evaluate_js('source')
                    window.run_js("ProjectBook.studies();void 0")
                    wait_ui("document.querySelectorAll('#dialog[open] [data-study]').length===5")
                    window.run_js("document.querySelector('[data-study=\"4\"]').click()")
                    wait_ui("document.querySelectorAll('#fnCards button').length===7")
                    window.run_js("document.querySelector('[data-fn=worked]').click()")
                    wait_ui("document.querySelector('#adReading')?.innerText.includes('20.376')")
                    window.run_js("document.querySelector('#adAtold').click()")
                    wait_ui("document.querySelector('#adReading')?.innerText.includes('20.635')")
                    window.run_js("document.querySelector('#adBookDone').click()")
                    wait_ui("!document.querySelector('#adBook')")
                    window.run_js("document.querySelector('[data-fn=compare]').click()")
                    wait_ui("document.querySelector('#fnDuo')?.innerText.includes('−9.96')")
                    window.run_js("document.querySelector('[data-origin=\"6-1-2\"]').click()")
                    wait_ui("document.querySelector('[data-event=\"2\"][aria-pressed=true]')?.innerText.includes('174.46')")
                    window.run_js("document.querySelector('[data-fn=close]').click()")
                    wait_ui("!document.querySelector('#focus61')")
                    assert unchanged==window.evaluate_js('source')
                    Path('study61.json').write_text(json.dumps(dict(unchanged=True,check=[20.376,20.635,174.46])),'utf8')
                # Use only the bundled fixture. Confirm the installed study works offline.
                window.run_js("api('example',{index:1}).then(x=>{applyData(x);AutoDesign.open()});void 0")
                wait_ui("!!document.querySelector('#dialog.ad-dialog[open] #adZone')")
                window.run_js("""{
                   const get=id=>document.getElementById('ad'+id);
                   const set=(id,value,type='input')=>{get(id).value=value;get(id).dispatchEvent(new Event(type))};
                   set('Zone','S1','change');get('Lock').click();set('Zone','S2','change');set('Cap',50);set('Budget',800);get('Start').click();
                }""")
                wait_ui("document.querySelectorAll('#adCards button').length===3&&!AutoDesign.busy()")
                window.run_js("document.querySelector('[data-choice=\"1\"]').click()")
                wait_ui("document.querySelector('#adResult .ad-gains')?.innerText.includes('1.79%')")
                pick=window.evaluate_js("[document.getElementById('adResult').innerText,document.getElementById('adStatus').innerText,dirty]")
                Path('concept.json').write_text(json.dumps(pick,ensure_ascii=False),'utf8')
                if '--verify-placement' in sys.argv:
                    import choice_models
                    testroot=Path(tempfile.mkdtemp(dir=Path.cwd(),prefix='placement-'))
                    selection=app._concept.proof['options'][1]['score']['id']
                    chosen=choice_models.execute(app,app._concept,dict(op='models',origin='demo',skp=True,blend=True,id=selection),lambda:testroot,HOME)
                    assert abs(chosen['placement']['clearance']-60.30469)<.0001 and chosen['count']==3
                    Path('placement.json').write_text(json.dumps(chosen),'utf8')
                    # Isolated verifier only. Select an unmodified fixture and its separately saved edit.
                    demo=HOME.parent/'Studio'
                    picker=app._ask
                    app._choice_binding=None
                    try:
                        app._ask=lambda *args,**kw:demo/'ChoiceEdits/Move.skp'
                        destinations=iter((demo/'ChoiceModels',testroot))
                        moved=choice_models.execute(app,app._concept,dict(op='resumeModel',origin='demo',skp=True,blend=True,
                                    id=selection),lambda:next(destinations),HOME)
                    finally:app._ask=picker
                    assert moved['detail_count']==1 and abs(moved['placement']['clearance']-49.73585)<.0001
                    proof_image=choice_models.preview(app,app._concept,selection,0)
                    assert proof_image['name']=='Detail-01.png' and proof_image['image'].startswith('data:image/png;base64,')
                    assert (app._concept_output/'Detail-01.psd').is_file()
                    Path('edited.json').write_text(json.dumps(dict(issue=chosen['folder'],review=moved,
                                 section=proof_image['trace']['section'])),encoding='utf8')
                    # Reproduce an additional mixed case in a fresh search. Check the
                    # supplied SKP edit against the issued INPs and the unchanged TIN.
                    window.run_js("""{
                       const get=id=>document.getElementById('ad'+id);
                       get('Edit').click();get('Mix').click();get('Start').click();
                    }""")
                    wait_ui("document.querySelectorAll('#adCards button').length===3&&!AutoDesign.busy()")
                    window.run_js("document.querySelector('[data-choice=\"2\"]').click()")
                    wait_ui("document.querySelector('#adResult .ad-gains')?.innerText.includes('0.99%')")
                    mixed=app._concept.proof
                    assert mixed['computed']==24 and mixed['options'][2]['role']=='balanced'
                    selection=mixed['options'][2]['score']['id']
                    try:
                        app._ask=lambda *args,**kw:demo/'CombinedEdits/Moved.skp'
                        destinations=iter((demo/'Combined',testroot))
                        moved=choice_models.execute(app,app._concept,dict(op='resumeModel',origin='demo',skp=True,blend=True,
                                    id=selection),lambda:next(destinations),HOME)
                    finally:app._ask=picker
                    assert moved['detail_count']==2
                    assert (app._concept_output/'Detail-02.psd').is_file()
                    Path('combined.json').write_text(json.dumps(dict(review=moved,computed=mixed['computed'],
                                    score=mixed['options'][2]['score'],frontier=mixed['selection']['pareto'])),encoding='utf8')
                    # All candidate layouts, not just the three cards, must face all seven storms.
                    window.run_js("""{
                        const get=id=>document.getElementById('ad'+id);
                        get('Edit').click();get('Storm').click();
                        document.querySelector('[data-ss=all]').click();
                        document.querySelector('[data-ss=apply]').click();
                        for(const [key,val] of [['Peak','0.1'],['Volume','0.3']]){
                            get(key).value=val;get(key).dispatchEvent(new Event('input'));
                        }
                        get('Start').click();
                    }""")
                    wait_ui("!!document.querySelector('#sweepDialog[open] [data-cell]')&&!AutoDesign.busy()",700)
                    storm=app._concept.proof['storms']
                    assert storm['completed']==168 and storm['count']==3 and len(storm['options'])==1
                    # Re-open the issued node exercise against a new live 7 x 4 search and the installed terrain.
                    window.run_js("document.querySelector('[data-ss=focus]').click()")
                    wait_ui("document.querySelectorAll('#fnOptions [data-pick]:checked').length===3")
                    window.run_js("document.querySelector('[data-fn=plan]').click()")
                    wait_ui("!!document.querySelector('[data-fn=start]')")
                    assert app._focus_job.total==224
                    window.run_js("document.querySelector('[data-fn=start]').click()")
                    wait_ui("document.querySelectorAll('#fnCards button').length===7",1600)
                    job=app._focus_done
                    import focus_site
                    evidence=job.report
                    assert evidence['performed']==172 and evidence['summary']['paired_count']==144
                    assert evidence['skipped']==52 and evidence['node']=='J8'
                    assert [v['status'] for v in evidence['summary']['items']]==['failed']*3+['review','stopped','stopped','review']
                    assert len(evidence['reversals'][0]['reversals'])==3
                    try:
                        app._ask=lambda *args,**kw:demo/'FocusStudy/Edits/Moved.blend'
                        destinations=iter((demo/'FocusStudy/Original',testroot))
                        newsite=focus_site.execute(app,job,dict(op='siteResume',origin='demo',skp=True,blend=True,
                                     lang='zh',id=evidence['default']),lambda:next(destinations),HOME)
                    finally:app._ask=picker
                    assert newsite['order']==[4,7] and newsite['detail_count']==1
                    assert abs(newsite['clearance']-37.378157)<.0001
                    detail=choice_models.read_preview(job.spatial_preview,(job.ticket,evidence['default'],newsite['name']),0)
                    assert detail['trace']['zone']=='S9'
                    assert all((job.spatial/n).is_file() for n in ('Focus.psd','Choices.skp','Choices.blend','Detail-01.psd'))
                    Path('placement61.json').write_text(json.dumps(dict(count=evidence['performed'],data=newsite,
                       folder=str(job.spatial.relative_to(Path.cwd())))),'utf8')
                    window.run_js("document.querySelector('[data-fn=close]').click()")
                    wait_ui("!document.querySelector('#focus61')")
                    window.run_js("document.querySelector('[data-cell=\"2-0\"]').click();document.querySelector('[data-ss=show]').click()")
                    wait_ui("document.querySelector('[data-area=\"S4\"]')!==null")
                    import choice_save
                    check_folder=choice_save.export(app._concept,app._concept.source,app._concept.ticket,testroot,'zh',True,with_storms=True)
                    assert (check_folder/'StormChecks/Matrix.psd').is_file()
                    assert len(list((check_folder/'StormChecks').glob('*/*.inp')))==14
                    Path('storms.json').write_text(json.dumps(dict(folder=str(check_folder.relative_to(Path.cwd())),
                               first=storm['frontier'][0],n=storm['completed'],passed=storm['count'])),encoding='utf8')
                    # Tighten the original design goals. Only a diagnostic card may be used below.
                    window.run_js("""{
                        const get=id=>document.getElementById('ad'+id);
                        get('Edit').click();
                        for(const [key,val] of [['Peak','0.3'],['Volume','0.7']]){
                            get(key).value=val;get(key).dispatchEvent(new Event('input'));
                        }
                        get('Start').click();
                    }""")
                    wait_ui("!!document.querySelector('#sweepDialog[open] [data-cell=\"2-1\"]')&&!AutoDesign.busy()",700)
                    assert window.evaluate_js("document.querySelectorAll('#sweepDialog').length===1 && document.querySelectorAll('.ss-station').length===1")
                    window.run_js("""{const d=document.querySelector('#sweepDialog[open]');
                    d.querySelector('[data-cell="2-1"]').click();d.querySelector('.ss-station').click()}""")
                    wait_ui("document.querySelectorAll('[data-storm]').length===7 && document.querySelector('#stNode').value==='J8'")
                    window.run_js("document.querySelector('[data-st=run]').click()")
                    wait_ui("!!document.querySelector('#stGraph svg')",450)
                    probe=app._station.report
                    assert probe['status']=='flip' and probe['diagnostic'] and probe['event']=='03-front'
                    assert len(probe['events'])==7 and not app._concept.catalog
                    window.run_js("document.querySelector('[data-st=there]').click()")
                    wait_ui("document.querySelector('.st-live')?.innerText.includes('08:05:59')")
                    window.run_js("document.querySelector('[data-st=pipe]').click()")
                    wait_ui("document.querySelector('#stPipe')?.innerText.includes('80.734')")
                    saved=app._station.export(testroot,'zh')
                    Path('node60.json').write_text(json.dumps(dict(folder=str(saved.relative_to(Path.cwd())),node=probe['node'],
                        deltas=[r['delta'] for r in probe['rows']],scenario=probe['choice'],passed=app._concept.proof['storms']['count'])),'utf8')
                    window.run_js("document.querySelector('[data-st=close]').click();document.querySelector('[data-ss=back]').click()")
                    wait_ui("!document.querySelector('#station60, #sweepDialog[open]')")
                window.run_js("document.getElementById('ok').click()")
                wait_ui("!document.querySelector('#dialog[open]')")
                window.run_js("navigate('climate');void 0")
                wait_ui("!!document.querySelector('[data-set=chm]')")
                window.run_js("""{
                    document.querySelector('#wxx').value=120.25;document.querySelector('#wxy').value=30.25;
                    document.querySelector('#wxloc').click()
                }""")
                wait_ui("!!document.querySelector('[data-set=chm]')")
                window.run_js("document.querySelector('[data-set=chm]').click()")
                wait_ui("document.querySelector('.fm-pair')?.innerText.includes('364 / 365')&&document.querySelector('.wxmetrics').innerText.includes('1,519.6')")
                window.run_js("""document.querySelector('[data-fperiod="6"]').click()""")
                wait_ui("document.querySelector('.fm-pair')?.innerText.includes('31 / 31')&&document.querySelector('.wxmetrics').innerText.includes('408.8')")
                fine=window.evaluate_js("[document.querySelectorAll('[data-fine]').length,Climate.archive(),document.querySelector('.fm-status').innerText]")
                Path('fine.json').write_text(json.dumps(fine,ensure_ascii=False),'utf8')
                if '--verify-placement' in sys.argv:
                    window.run_js("document.querySelector('[data-set=hour]').click()")
                    wait_ui("!!document.querySelector('#hxset')")
                    window.run_js("document.getElementById('hxset').click()")
                    wait_ui("document.querySelectorAll('[data-window]:checked').length===2")
                    window.run_js("document.getElementById('ok').click()")
                    wait_ui("!!document.querySelector('#dialog.ad-dialog[open] #adPiece')")
                    window.run_js("""{
                       const get=id=>document.getElementById('ad'+id);
                       const set=(id,v,ev='input')=>{get(id).value=v;get(id).dispatchEvent(new Event(ev))};
                       set('Zone','S1','change');get('Lock').click();set('Zone','S2','change');set('Cap',50);
                       set('Budget',800);get('Mix').click();set('Piece',10);get('Start').click();
                    }""")
                    wait_ui("!!document.querySelector('#sweepDialog[open] #hsParts')&&!AutoDesign.busy()",900)
                    hp=app._concept.proof;hs=hp['storms']
                    assert hp['min_piece_m2']==10 and hp['computed']==20 and hs['completed']==40
                    assert sum(z['reason']=='small_patch' for z in hp['rejected'])==4
                    assert [q['grid']['start'] for q in hs['events']]==[2415,6536] and len(hs['options'])==2
                    window.run_js("""document.querySelector('[data-cell="1-1"]').click()""")
                    wait_ui("document.querySelector('.hs-dates')?.textContent.includes('09-30')")
                    Path('hours59.json').write_text(json.dumps(dict(minimum=hp['min_piece_m2'],removed=hp['rejected'],
                                  paired=hs['completed'],options=[o['id'] for o in hs['options']])),encoding='utf8')
                    window.run_js("document.querySelector('[data-ss=show]').click()")
                    wait_ui("document.querySelectorAll('#adCards button').length===2")
                    window.run_js("document.getElementById('ok').click()")
                    wait_ui("!document.querySelector('#dialog[open]')")
                    window.run_js("historyStep(true);void 0")
                    wait_ui("!changingBranch && !source.includes('FLOWLINE HOURLY') && !file")
                    raw=(demo/'StormReview/StormChecks/03-front/00-Reference.inp').read_text('utf8')
                    window.run_js("applyData({name:'03-front.inp',path:'',text:"+json.dumps(raw)+"});simulate();void 0")
                    wait_ui("!running && !!meta?.job")
                    window.run_js("navigate('results');void 0")
                    wait_ui("!!document.querySelector('[data-tab=report]')")
                    window.run_js("document.querySelector('[data-tab=report]').click()")
                    wait_ui("!!document.querySelector('button.rs-depth-check')")
                    window.run_js("document.querySelector('button.rs-depth-check').click()")
                    wait_ui("document.querySelector('.rs-peaks tbody tr:nth-child(8)')?.innerText.includes('1.010838')")
                    detail=window.evaluate_js("Array.from(document.querySelectorAll('.rs-peaks tbody tr:nth-child(8) td'),c=>c.innerText)")
                    assert detail[0]=='J8' and detail[3]=='3' and detail[-1]=='0.31',detail
                    Path('node-max.json').write_text(json.dumps(detail),'utf8')
                table={}
                for path in sorted(EXAMPLES.glob('*.inp')):
                    if path.stem=='blank':continue
                    project=app._open(path)
                    r=app._run(project['text'])
                    assert r['meta'],r['report'][:1000]
                    data=Path(app._out.path).read_bytes()
                    table[path.name]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                        report=hashlib.sha256(r['report'].split('Analysis begun on:')[0].replace('\r','').strip().encode()).hexdigest(),
                        periods=r['meta']['n'],subcatchments=len(r['meta']['ids']['sub']),
                        continuity=re.findall(r'Continuity Error \(%\)\s*\.+\s+([-\d.]+)',r['report']))
                Path('verification.json').write_text(json.dumps(table,indent=2),'utf8')
            Path('smoke.json').write_text(json.dumps(result,ensure_ascii=False),'utf8')
        except Exception:Path('smoke-error.txt').write_text(traceback.format_exc(),'utf8')
        finally:window.destroy()
    webview.start(smoke if test else None,gui='edgechromium',private_mode=True)

