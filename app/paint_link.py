"""A registered sheet can be reviewed independently of applying hydraulic edits."""
import hashlib,json,io,csv,tempfile,threading,os,shutil
from pathlib import Path
from handoff import _file,_hash,_linked,_unique,inventory,project_key
from paint_mesh import build,check

DOC='Paint.json'
MODELS=('Landscape.blend','Analysis.skp')
def parse(data):
    return json.loads(data.decode('utf-8-sig'),object_pairs_hook=_unique)

def compact(v):
    return json.dumps(v,allow_nan=False,ensure_ascii=False,separators=(',',':'))

class Prepared:
    def __init__(self,folder,art):
        book,path,info,drawing=art
        check(not info['spatialError'])
        self.folder=folder
        self.art=art
        self.token=os.urandom(16).hex()
        m,r=inventory(folder)
        self.digest=r['digest']
        check(m['input_sha256']==project_key(book.source,True),'选错设计包，请选择出图时的原设计','Choose the exact original Design package for this sheet')
        self.sha=m['files']
        self.models={k:self.sha[k] for k in MODELS if k in self.sha}
        def read(key,limit):
            check(key in self.sha,'请导出一一对应的场地模型','Export a one-to-one site model')
            p=_file(folder,key)
            check(p.stat().st_size<=limit*1024**2)
            buf=p.read_bytes()
            check(hashlib.sha256(buf).hexdigest()==self.sha[key],'交接包的文件已改变','A linked file has changed')
            return buf
        self.recheck()
        site=parse(read('ModelSite.json',35))
        originals=parse(read('Surfaces.json',35))
        byname={z['name']:z for z in originals['zones']}
        check(len(byname)==len(originals['zones']) and originals['units']=='m')
        table=list(csv.DictReader(io.StringIO(read('Parameters.csv',5).decode('utf-8-sig'))))
        check(len(table)==len(byname)==len(book.poly)<=1000)
        pairs={}
        # CSV prefixes risky labels with a quote. Resolve only unique matches in the two registries.
        def aliases(values):
            result={}
            for k in values:
                for alt in {k,"'"+k}:
                    result[alt]=k if alt not in result else None
            return result
        ids=aliases(book.poly);names=aliases(byname)
        for row in table:
            key=ids.get(row['catchment'])
            name=names.get(row['source_name'])
            check(row['model_key']==book.key and row['zones_per_object']=='1' and key and name and key not in pairs)
            check(abs(float(row['simulated_impervious_pct'])-book.imp[key])<1e-6)
            pairs[key]=name
        for z in site['zones']:
            source=byname[pairs[z['name']]]
            check(z['vertices']==source['vertices'] and z['faces']==source['faces'],
                  '原场地与设计面的坐标或拓扑不同','Source and design mesh mismatch')
        self.data=build(book,info,drawing,site,pairs,self.models)
        self.data.update(input_sha256=m['input_sha256'],link_sha256=self.digest)
        check(len(compact(self.data).encode('utf8'))<=28*1024**2,'几何超过 28 MiB，请简化笔触','Geometry exceeds 28 MiB. Simplify paint.')
    def recheck(self):
        p=self.art[1]
        check(p.is_file() and not _linked(p.lstat()) and _hash(p)==self.art[2]['digest'],
              'PSD 已改动，请重新读取','The PSD changed. Read it again.')
        for key,sha in [('Link.json',self.digest),*self.models.items(),*[(k,self.sha.get(k))for k in ('ModelSite.json','Surfaces.json','Parameters.csv')]]:
            check(sha and _hash(_file(self.folder,key))==sha,
                  '交接包不完整或已修改，请核对 '+key,'Missing or modified design file '+key)

def surface_csv(dest,data):
    from pair_export import cell
    with (dest/'Paint.csv').open('x',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        keys=['area_m2','weighted_m2','zone_m2','lid_m2','nonlid_m2','model_paint_m2','coverage_pct','before','after','removed_m2']
        writer.writerow(['id','model','pieces',*keys,'assumption','strength'])
        for r in data['zones']:
            writer.writerow([cell(r['id']),cell(r['model']),len(r['pieces']),*[r[k]for k in keys],data['assumption'],data['strength']])

def dxf(dest,data):
    # R2000, world coordinates in metres. Use original Z with no display offset.
    rows=[]
    def add(*args):rows.extend(str(v)for v in args)
    add(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,6,0,'ENDSEC',
        0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,len(data['zones'])+1)
    for i in range(len(data['zones'])+1):
        add(0,'LAYER',2,'FL_%03d'%i if i else '0',70,0,62,30 if i else 7,6,'CONTINUOUS')
    add(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    for i,z in enumerate(data['zones'],1):
        for item in z['pieces']:
            pts=item['xyz']
            for k in range(1,len(pts)-1):
                add(0,'3DFACE',8,'FL_%03d'%i,62,30 if item['alpha']==255 else 40)
                for j,v in enumerate((pts[0],pts[k],pts[k+1],pts[k+1])):
                    for axis,c in enumerate(v):add(10+axis*10+j,format(c,'.15g'))
    add(0,'ENDSEC',0,'EOF')
    (dest/'Paint.dxf').write_bytes(('\r\n'.join(rows)+'\r\n').encode('ascii'))

def write(active,dest,lang='zh',blender=None,dll=None,plates=True,status=lambda x:None,strict=False):
    active.recheck()
    data=active.data
    lang='en' if lang=='en' else 'zh'
    dest=Path(dest)
    check(dest.is_dir() and not _linked(dest.lstat()) and not any(dest.iterdir()))
    check(not dest.resolve().is_relative_to(active.folder.resolve()),'请选择原设计目录以外的位置','Choose a folder outside the source package')
    status('XY · XYZ')
    (dest/DOC).write_text(compact(data),'utf8')
    surface_csv(dest,data)
    dxf(dest,data)
    status('A3')
    if plates:
        from paint_plate import render
        render(data,dest,lang=lang)
    checks={};warnings=[]
    for enable,kind,name in ((blender,'Blender','Landscape.blend'),(dll,'SketchUp','Analysis.skp')):
        if not enable:continue
        status(kind)
        check(name in active.models)
        # Stage independent copies so neither host can write next to a user's source file.
        try:
            with tempfile.TemporaryDirectory(prefix='FlowlinePaint_') as temp:
                temp=Path(temp)
                shutil.copyfile(dest/DOC,temp/DOC)
                shutil.copyfile(_file(active.folder,name),temp/name)
                check(_hash(temp/name)==active.models[name])
                if name.endswith('.skp'):
                    from skp import convert
                    model=temp/'Paint.skp'
                    convert(temp/DOC,model,'paint',dll)
                    result=parse((temp/'checked.json').read_bytes())
                else:
                    from paint_blend import generate
                    model=temp/'Paint.blend'
                    result=generate(blender,temp/name,temp/DOC,model)
                check(model.is_file() and not _linked(model.lstat()))
                check(_hash(temp/name)==active.models[name])
                checks[kind]=result
                shutil.copyfile(model,dest/model.name)
        except Exception as e:
            if strict:raise
            warnings.append(kind+' · '+str(e)[:440])
    active.recheck()
    # Keep local paths, scratch-space details and application output out of shared files.
    safe_keys={'groups','pieces','triangles','area_m2','weighted_m2','removed_m2','layer','lift_m','visible','faces','zones','display_offset_m'}
    meta={k:{name:x for name,x in v.items() if name in safe_keys and isinstance(x,(bool,int,float,str))} for k,v in checks.items() if isinstance(v,dict)}
    manifest=dict(schema='Flowline.paint-files/1',project=data['source'],paint=data['digest'],models=meta,
                  files={p.name:_hash(p) for p in dest.iterdir()if p.is_file()})
    (dest/'Manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
    return dict(files=sorted([*manifest['files'],'Manifest.json']),folder=dest.name,warnings=warnings,models=meta)

class Session:
    def __init__(self,h):
        self.h=h;self.active=self.output=self.redraw=None;self.lock=threading.Lock();self.status=''
        self.phases=self.phase_worker=None
    def dispatch(self,studio,a,engine=None,expected=None):
        if a['op']=='phaseStop':
            worker=self.phase_worker
            if worker:worker.cancel()
            return bool(worker)
        if a['op']=='status':return self.status
        if not self.lock.acquire(blocking=False):raise ValueError('正在准备改造图 / Preparing a paint review')
        try:return self.run(studio,a,engine,expected)
        finally:self.lock.release()
    def run(self,studio,a,engine=None,expected=None):
        op=a['op']
        if op in ('options','clear'):self.phases=None
        if op=='view':
            if a.get('demo'):path=self.h.examples/'Paint'/DOC
            else:path=self.h.pick('json','Paint.json')
            if not path:return None
            return open_paint(path)
        if op=='read3d':
            import return_link
            try:return return_link.preview(self,studio,a)
            finally:self.status=''
        if op=='options':
            self.active=self.output=self.redraw=None
            return dict(last=bool(studio._design),
                        redraw_pages=[p['id']for p in studio._book.names()if p['id'] in ('09-Landscape','02-Impervious')] if studio._book else [],
                        redraw=all((self.h.examples/'Return'/k/'Proposal.json').is_file() for k in ('Shift','Cross')),demo=(self.h.examples/'09-Landscape-painted.psd').is_file() and
                (self.h.examples/'Design/Link.json').is_file() and studio._book is not None and
                project_key(studio._book.source,True)==project_key((self.h.home/'examples/RainGarden.inp').read_text('utf-8-sig'),True))
        if op=='clear':
            self.active=self.output=self.redraw=studio._paint_art=studio._painting=None
            return True
        art=getattr(studio,'_paint_art',None)
        check(art and art[0] is studio._book and art[0].source==a.get('text') and art[2]['digest']==a.get('digest'),
              '请重新读取画稿','Reload the PSD proposal')
        if op in ('phaseRun','phasePick','phaseSave'):
            import paint_phase
            if op=='phaseRun':return paint_phase.run(self,studio,art,engine,expected)
            if op=='phaseSave':return paint_phase.save(self,studio,art,a)
            return paint_phase.choose(self,studio,art,a)
        if op in ('file','last','sample','folder'):
            selection=self.h.select(studio,op)
            if not selection:return None
            active=Prepared(selection.folder,art)
            self.active=active;self.output=None
            return dict(token=active.token,data=active.data,models=active.models,
                        blender=bool(studio._blender and MODELS[0] in active.models),
                        skp=bool(studio._skp and MODELS[1] in active.models))
        check(self.active and self.active.art is art and a.get('token')==self.active.token,
              '请重新核对贴面','Recheck the surface before exporting')
        if op in ('preview3d','image3d','save3d','locate3d','accept3d'):
            import return_link
            return_link.recheck(self)
            if op=='preview3d':return self.active.data
            if op=='image3d':return return_link.thumbnail(self)
            if op=='save3d':
                before=None
                if a.get('compare'):
                    before=return_link.compare_data(self)
                    if not before:return None
                parent=self.h.choose()
                try:return return_link.save(self,parent,before,'en' if a.get('lang')=='en'else'zh') if parent else None
                finally:self.status=''
            if op=='accept3d':return True
            folder=self.redraw['output']
            check(folder and folder.is_dir() and not _linked(folder.lstat()))
            os.startfile(str(folder))
            return True
        if op=='export':
            if self.redraw:
                import return_link
                return_link.recheck(self)
            target=self.h.choose()
            if not target:return None
            check(target.is_dir() and not _linked(target.lstat()) and not target.resolve().is_relative_to(self.active.folder.resolve()),
                  '请在原设计包之外新建','Choose a folder outside the Design package')
            self.active.recheck()
            dest=Path(tempfile.mkdtemp(prefix='Flowline_Paint_',dir=target))
            try:
                answer=write(self.active,dest,lang=a.get('lang'),blender=studio._blender if a.get('blend') else None,
                             dll=studio._skp if a.get('skp') else None,plates=a.get('plates',True),
                             status=lambda x:setattr(self,'status',x))
            finally:self.status=''
            self.output=dest
            return answer
        if op=='reveal' and self.output:
            check(self.output.is_dir() and not _linked(self.output.lstat()))
            os.startfile(str(self.output))
            return True
        raise ValueError('无此操作 / Action unavailable')

def open_paint(path):
    """A saved review never starts a design tool or edits the project."""
    from paint_mesh import finite, signed, cross
    import math
    check(path.name.casefold()=='paint.json','请选择 Paint.json','Choose Paint.json')
    parent=path.parent
    manifest=_file(parent,'Manifest.json')
    check(manifest.stat().st_size<=1024**2)
    inv=parse(manifest.read_bytes())
    doc=_file(parent,DOC)
    check(doc.stat().st_size<=28*1024**2)
    raw=doc.read_bytes()
    check(inv.get('schema')=='Flowline.paint-files/1' and hashlib.sha256(raw).hexdigest()==inv['files'][DOC],
          '清单与改造数据不一致','Paint data differ from the manifest')
    try:
        d=parse(raw)
        check(d['schema']=='Flowline.paint/1' and d['units']=='m' and inv['project']==d['source'] and inv['paint']==d['digest'])
        land=d['terrain'];zones=d['zones']
        check(0<len(zones)<=len(land)<=1000 and set(d['plan'])==set(land))
        check(d['assumption'] in ('uniform','targeted') and 0<=d['strength']<=1)
        n=0
        for key,z in land.items():
            check(isinstance(key,str) and 1<=len(key)<=128 and len(z['vertices'])*len(d['plan'][key])<=3000000)
            pts=z['vertices']
            check(3<=len(pts)<=20000 and all(len(v)==3 and all(map(finite,v)) for v in pts))
            check(3<=len(d['plan'][key]) and all(len(v)==2 and all(map(finite,v))for v in d['plan'][key]))
            n+=len(z['faces'])
            check(z['faces'] and n<=100000 and all(len(f)==3 and all(type(j)is int and 0<=j<len(pts) for j in f)
                  and abs(cross(*(pts[j]for j in f)))>1e-10 for f in z['faces']))
        check(len({z['id'] for z in zones})==len(zones))
        n=0
        for z in zones:
            check(z['id'] in land and isinstance(z['model'],str) and z['pieces'])
            n+=len(z['pieces']);check(n<=40000)
            for p in z['pieces']:
                check(type(p['alpha'])is int and 1<=p['alpha']<=255 and 3<=len(p['xyz'])<=7)
                check(all(len(v)==3 and all(map(finite,v)) for v in p['xyz']) and signed(p['xyz'])>0)
            check(all(finite(z[k])and z[k]>=0 for k in ('area_m2','weighted_m2','model_paint_m2','before','after','removed_m2','nonlid_m2','lid_m2','coverage_pct')))
            for k,field in [('area_m2',False),('weighted_m2',True)]:
                check(math.isclose(z[k],sum(signed(p['xyz'])*(p['alpha']/255 if field else 1)for p in z['pieces']),abs_tol=1e-6))
            check(0<=z['after']<=z['before']<=100 and math.isclose((z['before']-z['after'])*z['nonlid_m2']/100,z['removed_m2'],abs_tol=.0001))
        for tag,key in [('projected_m2','area_m2'),('weighted_m2','weighted_m2'),('removed_m2','removed_m2')]:
            check(math.isclose(d['totals'][tag],sum(z[key]for z in zones),abs_tol=.0001))
        check(0<=d['totals']['outside_fraction']<=1)
        compact(d)
        return d
    except (KeyError,TypeError,ValueError,ArithmeticError,AttributeError,IndexError,RecursionError):
        raise ValueError('改造记录与面积不一致，请重新导出 / Invalid surface geometry or totals') from None
