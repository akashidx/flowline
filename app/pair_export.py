"""Two verified 3D exports. Never start, edit or copy source models."""
from pathlib import Path
from dataclasses import dataclass,replace
import json,hashlib,base64,io,os,csv,tempfile,threading
from handoff import inventory,_file,_inp_text,project_key,_hash,_linked,_reject

UI=Path(__file__).resolve().parent/'ui'
KEYS=('Locations.csv','Parameters.csv','Surfaces.json','ModelSite.json','Artwork/anchors.json','Artwork/main-clean.png','Artwork/legend-scale.png')

@dataclass(frozen=True)
class Package:
    root:Path
    manifest:dict
    digest:str
    files:dict
    inp:str|None=None
    sample:str=''

    def data(self):
        d=dict(manifest=self.manifest,files=self.files)
        if self.inp is not None:d['inp']=self.inp
        return d

    def about(self):
        return dict(key=self.manifest['inp'],source=self.manifest['file'],flow=self.manifest.get('flow',''),
                    folder=self.root.parent.name+' / '+self.root.name,example=self.sample,
                    count=self.manifest.get('count'),needsInput=not self.has_context(),
                    timed='Runoff.json' in self.files)

    def has_context(self):
        return 'pair_context' in self.manifest or self.inp is not None

    def attach(self,path):
        if path.suffix.lower()!='.inp' or _linked(path.lstat()) or not path.is_file():
            _reject('请选择出图时的 INP / Choose the original INP')
        contents=_inp_text(path)
        if project_key(contents,True)!=self.manifest['input_sha256']:
            _reject('工程摘要与出图时不符。请重新选择 / Input digest differs. Select the exact INP used for this export.')
        return replace(self,inp=contents)

    def recheck(self):
        if _hash(_file(self.root,'Link.json'))!=self.digest:
            _reject('清单已改变，请重新选择设计包 / Inventory changed. Select the package again.')
        for key in self.files:
            if _hash(_file(self.root,key))!=self.manifest['files'][key].lower():
                _reject('比较所用文件已改变，请重新选择 / Comparison source changed. Select again. '+key)

def read(sel):
    m,r=inventory(sel.folder)
    if not m.get('input_sha256') or not m.get('input_audit'):
        _reject('此包缺少工程摘要。请重新模拟并导出三维设计和 A1 / Regenerate the design with A1 and a full input digest.')
    contents={}
    keys=list(KEYS)
    if 'Runoff.json' in m['files']:keys.append('Runoff.json')
    if keys[5] not in m['files'] and 'Artwork/main-base.png' in m['files']:keys[5]='Artwork/main-base.png'
    flow=m.get('flow')
    if flow in ('LPS','CMS','MLD','CFS','GPM','MGD') and 'SWMM-peaks-'+flow+'.csv' in m['files']:
        keys.append('SWMM-peaks-'+flow+'.csv')
    for key in keys:
        if key not in m['files']:
            _reject('交接包需包含一一对应的分区参数和 A1 素材 / Export individual zones and A1 artwork. '+key)
        if key in r['missing'] or key in r['changed'] or key in r['renamed'] or key in r['ambiguous']:
            _reject('请在「核对设计交接」中检查缺失、改名或修改的文件 / Review this file in Check design package. '+key)
        p=_file(sel.folder,key)
        limit=(8 if key=='Runoff.json' else 48 if key.endswith('.png') else 32)*1024**2
        if p.stat().st_size>limit:_reject('单个文件过大 / File too large. '+key)
        with p.open('rb') as f:data=f.read(limit+1)
        if len(data)>limit or hashlib.sha256(data).hexdigest()!=m['files'][key].lower():
            _reject('文件已变更 / File changed. '+key)
        contents[key]=data
    p=Package(sel.folder,m,r['digest'],contents,sample=sel.example or '')
    if not p.has_context() and sel.example and sel.project:p=p.attach(sel.project)
    return p

def compose(first,second,width=1740):
    from pair_data import compare
    from pair_image import align
    if first.digest==second.digest:_reject('选择了同一份设计，请更换其中一版 / Choose two different designs.')
    first.recheck()
    second.recheck()
    study=compare(first.data(),second.data())
    if not study['ok']:_reject(study['zh']+' / '+study['en'])
    names=[d['id'] for d in study['rows']]
    if any(d['name_b']!=d['name_a'] for d in study['rows']):
        _reject('三维对象名有变化，无法定位标签 / The 3D object names changed between versions.')
    if first.manifest.get('style')!=second.manifest.get('style'):
        _reject('请使用相同的轴测风格 / Export both packages in the same style.')
    img=align(first.files,second.files,names,width=width,allow_rescale=True)
    if img['scale']['unit']!=study['flow']:
        _reject('轴测色标与局地峰值单位不同 / Legend and runoff units differ.')
    if not img['quality'].get('paletteVerified'):
        _reject('缺少可核对的色标 / A verified palette is required.')
    if not all(0<=p['u']<=1 and 0<=p['v']<=1 for p in img['anchors']):
        _reject('标注点在画面以外 / The labels fall outside the scene.')
    rows=[]
    for z,p in zip(study['rows'],img['anchors'],strict=True):
        if p['name']!=z['id']:_reject('轴测标注顺序矛盾 / Label order conflict.')
        rows.append(dict(id=z['id'],model=z['name_a'],area=z['area_m2'],model_m2=z['model_m2'],
                         nonlid_m2=z['nonlid_m2'],removed=z['removed_m2'],
                         a=z['imperv_a'],b=z['imperv_b'],qa=z['peak_a'],qb=z['peak_b'],
                         x=p['u'],y=p['v']))
    rows.sort(key=lambda r:(-abs(r['removed']),-abs(r['b']-r['a']),r['id'].casefold()))
    meta=dict(width=img['width'],height=img['height'],scale=img['scale'],scaleRight=img.get('scaleRight') or img['scale'],
              sameScale=img.get('sameScale',True),flow=study['flow'],rows=rows,removed=study['removed_m2'],
              weighted=[study['imperv_a'],study['imperv_b']],notes=study.get('notes',[]),
              fit=img['quality']['maxAnchorErrorPx'],positionSource=img['quality']['anchorSource'],inputs=[first.manifest['inp'],second.manifest['inp']],
              names=[first.manifest['file'],second.manifest['file']])
    from pair_traces import join
    traces=join(first.data(),second.data(),meta)
    if traces:meta['series']=traces
    else:meta['notes'].append(['至少一版没有完整 Runoff.json。要同步时刻，请用本版软件重新计算，并导出两套含 A1 展板的三维交接包。','A package has no complete Runoff.json. Rerun and export both 3D packages with A1 posters in this version to compare timestamps.'])
    return meta,(img['left'],img['right'])

def preview(meta,images):
    return dict(meta,images=['data:image/png;base64,'+base64.b64encode(x).decode('ascii') for x in images])

def viewer(meta,images,lang):
    # No remote fonts, user paths, scripts, browser API bridge, or server calls.
    js='\n'.join((UI/k).read_text('utf8') for k in ('pair_time.js','pair.js')).replace('\r\n','\n')
    js+='\nwindow.FlowPair(document.getElementById("viewer"),JSON.parse(document.getElementById("pair-data").textContent),"'+('en' if lang=='en' else 'zh')+'",true,{time:location.hash==="#time"});'
    css='\n'.join((UI/k).read_text('utf8') for k in ('pair.css','pair_time.css'))
    content=json.dumps(preview(meta,images),ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    signature=base64.b64encode(hashlib.sha256(js.encode('utf8')).digest()).decode('ascii')
    return f"""<!doctype html><html lang="{'en' if lang=='en' else 'zh-CN'}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';script-src 'sha256-{signature}';img-src data:;style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>Flowline · 设计对照 / Design comparison</title>
<style>html,body{{margin:0;height:100%;background:#f5f5f1}}#viewer{{height:100vh;height:100dvh}}{css}</style></head>
<body><main id="viewer"></main><script type="application/json" id="pair-data">{content}</script><script>{js}</script></body></html>"""

def cell(text):
    # Preserve object IDs as labels when opened in a spreadsheet.
    text=str(text)
    return "'"+text if text.lstrip().startswith(('=','+','-','@')) or text.startswith(('\t','\r','\n')) else text

def write(dest,packages,meta,images,lang='zh',plates=True):
    from PIL import Image
    from change_plate import render
    assert lang in ('zh','en')
    for p in packages:p.recheck()
    keys=meta['inputs']
    label=['设计 A','设计 B'] if lang=='zh' else ['Design A','Design B']
    brief=dict(meta,nameA=label[0]+' · '+keys[0],nameB=label[1]+' · '+keys[1])
    imgs=tuple(Image.open(io.BytesIO(v)).convert('RGBA') for v in images)
    paths=render(brief,imgs,dest,lang=lang) if plates else []
    if plates and meta.get('series'):
        from focus_plate import render as render_hydrograph
        paths.extend(render_hydrograph(brief,imgs,dest,lang=lang))
    csvfile=dest/'Changes.csv'
    with csvfile.open('x',encoding='utf-8-sig',newline='') as f:
        tab=csv.writer(f)
        tab.writerow(['catchment','source_object','mesh_m2','model_m2','nonlid_m2','imperv_A_pct','imperv_B_pct',
                      'B_minus_A_pp','net_removed_m2','local_peak_A_'+meta['flow'],'local_peak_B_'+meta['flow'],'B_minus_A_'+meta['flow']])
        for r in meta['rows']:
            tab.writerow([cell(r['id']),cell(r['model']),r['area'],r['model_m2'],r['nonlid_m2'],r['a'],r['b'],
                          r['b']-r['a'],r['removed'],r['qa'],r['qb'],r['qb']-r['qa']])
    with (dest/'Compare.html').open('x',encoding='utf8',newline='\n') as f:f.write(viewer(meta,images,lang))
    files=['Changes.csv','Compare.html',*paths]
    if meta.get('series'):
        from datetime import datetime,timedelta
        v=meta['series']
        begin=datetime.fromisoformat(v['start'])
        with (dest/'Hydrographs.csv').open('x',encoding='utf-8-sig',newline='') as f:
            tab=csv.writer(f)
            u=meta['flow']
            tab.writerow(['report','model_time','type','id','A_'+u,'B_'+u,'B_minus_A_'+u])
            for i in range(v['n']):
                prefix=[i+1,(begin+timedelta(seconds=v['step']*i)).isoformat()]
                def pair(kind,name,curves):
                    a,b=curves[0][i],curves[1][i]
                    tab.writerow(prefix+[kind,cell(name),a,b,b-a])
                pair('system','System',v['system'])
                for r in meta['rows']:pair('subcatchment',r['id'],v['zones'][r['id']])
        files.append('Hydrographs.csv')
    note=dict(schema='Flowline.comparison/1',lang=lang,inputs=keys,
              packages=[p.digest for p in packages],metadata=meta,
              models=[{k:p.manifest['files'][k] for k in ('Landscape.blend','Analysis.skp','Overlay.skp') if k in p.manifest['files']} for p in packages],
              files={str(k):_hash(_file(dest,str(k))) for k in files})
    with (dest/'Comparison.json').open('x',encoding='utf8') as f:json.dump(note,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    return [str(k) for k in files]+['Comparison.json']

class Session:
    def __init__(self,handoff):
        self.h=handoff
        self.lock=threading.Lock()
        self.reset()

    def reset(self):
        self.change([None,None])

    def change(self,slots):
        self.slots=slots
        self.study=None
        self.current=None
        self.output=None
        self.token=os.urandom(15).hex()

    def map_link(self,studio,a):
        """Link only the editor and its verified solution. Never replace either."""
        if not self.current or not a.get('text'):return None
        key=project_key(a['text'],True)
        side=next((j for j,p in enumerate(self.slots) if key==p.manifest['input_sha256'].lower()),None)
        if side is None:return None
        meta=self.current[0]
        v=meta.get('series')
        linked=dict(side='AB'[side],clock=False)
        if not v or not a.get('results'):return linked
        # An externally opened OUT may share a name and clock but use other parameters.
        job=a.get('job')
        out=studio._out
        path=studio._jobs.get(job) if isinstance(job,str) else None
        if not out or not path or Path(out.path)!=path/'model.out':return None
        try:
            if (path/'submitted.txt').read_bytes()!=a['text'].encode('utf8'):return None
            if any(v[k]!=out.meta[k] for k in ('start','step','n')):return None
            if meta['flow']!=out.meta['flow'] or set(v['zones'])!=set(out.meta['ids']['sub']):return None
            if v['system'][side]!=out.series('sys','System',4):return None
            for name,pair in v['zones'].items():
                if pair[side]!=out.series('sub',name,4):return None
        except (OSError,KeyError,ValueError,IndexError):
            return None
        return dict(linked,clock=True)

    def dispatch(self,studio,a):
        if not self.lock.acquire(blocking=False):
            _reject('正在准备对照，请稍候 / Preparing comparison')
        try:return self._dispatch(studio,a)
        finally:self.lock.release()

    def _dispatch(self,studio,a):
        op=a['op']
        if op=='start':
            self.reset()
            if a.get('handoff'):
                if not self.h.selection or a['handoff']!=self.h.token:_reject('请重新核对交接 / Recheck the package')
                self.change([read(self.h.selection),None])
        else:
            if a.get('token')!=self.token:_reject('请重新选择设计包 / Select both packages again')
            if op=='clear':
                self.reset()
                return True
            if op=='swap':
                self.change(self.slots[::-1])
            elif op=='demo':
                self.change([read(self.h.select(studio,s)) for s in ['sample','revision']])
            elif op in ('file','folder','last','input','sample','revision'):
                i={'left':0,'right':1}[a['side']]
                slots=self.slots.copy()
                if op=='input':
                    if not slots[i]:_reject('请先选择设计包 / Choose a package first')
                    path=self.h.pick('inp','SWMM')
                    if not path:return None
                    slots[i]=slots[i].attach(path)
                else:
                    selected=self.h.select(studio,op)
                    if not selected:return None
                    slots[i]=read(selected)
                self.change(slots)
            elif op in ('studyOpen','studyPreview','studyRestore','studySave','studyReveal','studyClose'):
                import story_export
                return story_export.dispatch(self,a,studio)
            elif op=='preview':
                self.study=None
                if not all(self.slots):_reject('请选两份设计 / Select both packages')
                self.current=None
                self.output=None
                self.current=compose(*self.slots)
                return dict(preview(*self.current),editor=self.map_link(studio,a))
            elif op in ('map','resume'):
                link=self.map_link(studio,a)
                if not link:_reject('工程或模拟结果已改变，请重新核对设计 / Model or simulation has changed. Review again.')
                for s in self.slots:s.recheck()
                if op=='resume':return dict(preview(*self.current),editor=link)
                if a.get('id') not in {r['id'] for r in self.current[0]['rows']}:
                    _reject('找不到对应汇水区 / Unknown catchment')
                return link
            elif op=='export':
                if not self.current:_reject('请先预览 / Preview the comparison first')
                data,images=self.current
                focus=a.get('focus')
                if focus:
                    if (not data.get('series') or focus.get('id') not in data['series']['zones']
                        or type(focus.get('index'))!=int or not 0<=focus['index']<data['series']['n']
                        or focus.get('mode') not in (0,1,2)):
                        _reject('请重新选择分区与时刻 / Select a zone and time first')
                    data=dict(data,bookmark=dict(id=focus['id'],report=focus['index']+1,mode=int(focus['mode'])))
                target=self.h.choose()
                if not target:return None
                if _linked(target.lstat()) or not target.is_dir() or any(target.resolve().is_relative_to(s.root.resolve()) for s in self.slots):
                    _reject('请在两份 Design 目录以外新建对照 / Choose a regular folder outside both Design folders.')
                for s in self.slots:s.recheck()
                dest=Path(tempfile.mkdtemp(prefix='Flowline_Compare_',dir=target))
                files=write(dest,self.slots,data,images,lang='en' if a.get('lang')=='en' else 'zh',plates=bool(a.get('plates',True)))
                self.output=dest
                return dict(files=files,folder=dest.name)
            elif op=='reveal' and self.output:
                if _linked(self.output.lstat()) or not self.output.is_dir():_reject('目录已改变 / Folder changed')
                os.startfile(str(self.output))
                return True
            else:_reject('操作不可用 / Action unavailable')
        opts=self.h.options(studio)
        return dict(token=self.token,left=self.slots[0].about() if self.slots[0] else None,
                    right=self.slots[1].about() if self.slots[1] else None,
                    demo=opts['sample'] and opts['revision'],last=opts['last'])
