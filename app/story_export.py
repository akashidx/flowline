"""A locally staged, verified A1 exhibition sheet with an editable 3D section."""
import base64,csv,hashlib,json,os,secrets,tempfile
from pathlib import Path
from io import BytesIO
from PIL import Image
from handoff import _file,_linked,_hash
from paint_mesh import check
from pair_export import cell
from paint_link import open_paint
import story_models,story_stats,story_board,story_proof,story_section

def key():
    return secrets.token_hex(12)

def _source(path):
    doc=_file(path.parent,'Paint.json')
    index=_file(path.parent,'Manifest.json')
    check(doc.stat().st_size<=28*1024**2 and index.stat().st_size<=1024**2)
    return [_hash(doc),_hash(index)]

def xyz(section,part,j):
    u=part['d'+j]/section['length_m']
    return [a+u*(b-a) for a,b in zip(section['a'],section['b'])]+[part['z'+j]]

def section_files(folder,section):
    """The DXF carries *only* true XYZ line segments. Never span a gap or apply display exaggeration."""
    lines=[]
    def put(*args):lines.extend(str(v)for v in args)
    put(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,6,
        9,'$MEASUREMENT',70,1,0,'ENDSEC',0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,3)
    for label,code in [('0',7),('FL_TERRAIN',94),('FL_DESEAL',30)]:
        put(0,'LAYER',2,label,70,0,62,code,6,'CONTINUOUS')
    put(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    with (folder/'Section.csv').open('x',newline='',encoding='utf-8-sig') as stream:
        writer=csv.writer(stream)
        writer.writerow(['segment','zone','start_m','end_m','x0_m','y0_m','z0_m','x1_m','y1_m','z1_m','alpha_255','layer'])
        for i,r in enumerate(section['segments'],1):
            a=xyz(section,r,'0');b=xyz(section,r,'1')
            layer='FL_DESEAL' if r['alpha']>0 else 'FL_TERRAIN'
            writer.writerow([i,cell(r['id']),r['d0'],r['d1'],*a,*b,r['alpha'],layer])
            put(0,'LINE',8,layer)
            for j,v in enumerate((a,b)):
                for k,c in enumerate(v):put(10+k*10+j,format(c,'.16g'))
    put(0,'ENDSEC',0,'EOF')
    (folder/'Section.dxf').write_bytes(('\r\n'.join(lines)+'\r\n').encode('ascii'))

def hydro(folder,meta,info):
    series=meta['series'];zid=info['zone'];q=series['zones'][zid]
    with (folder/'Runoff.csv').open('x',newline='',encoding='utf-8-sig') as stream:
        writer=csv.writer(stream)
        writer.writerow(['report','model_time','zone','unit','zone_A','zone_B','zone_B_A','system_A','system_B','system_B_A','selected'])
        for i in range(series['n']):
            a,b=q[0][i],q[1][i];c,d=series['system'][0][i],series['system'][1][i]
            writer.writerow([i+1,story_stats.keytime(series,i),cell(zid),meta['flow'],a,b,b-a,c,d,d-c,int(i==info['index'])])

class Study:
    def __init__(self,session,path,sample):
        self.slots=session.slots[:]
        self.meta,self.images=session.current
        self.output=None
        self.path=path
        self.stamps=_source(path)
        self.paint=open_paint(path)
        self.proof=story_proof.validate(*self.slots,self.meta,self.paint)
        self.recheck()
        self.sample=sample
        self.ticket=None
        self.section=None
        self.zones=sorted(self.proof['zones'],key=lambda z:(-abs(next(row['removed'] for row in self.meta['rows'] if row['id']==z)),z))
        self.current=None
    def recheck(self):
        for part in self.slots:part.recheck()
        check(self.stamps==_source(self.path),'改造包已变，请重新选择','The paint package has changed. Select again.')
    def preview(self,opts,initial=False):
        m,proof=self.meta,self.proof
        zid=opts.get('id')
        if initial and zid not in self.zones:zid=self.zones[0]
        check(zid in self.zones,'请选择改造区','Select a treated catchment')
        idx=opts.get('index')
        choice=opts.get('peak')
        if choice:
            check(choice in ('localA','localB','allA','allB'))
            idx=story_stats.peak_index(m,zid if choice.startswith('local') else None,int(choice.endswith('B')))
        if idx is None:idx=story_stats.peak_index(m)
        check(type(idx)is int and 0<=idx<m['series']['n'])
        title=opts.get('title','')
        check(isinstance(title,str) and len(title)<=64 and all(c.isprintable() or c=='　'for c in title),
              '图名限 64 个可打印字符','Sheet title must be at most 64 printable characters')
        lang='en' if opts.get('lang')=='en' else 'zh'
        angle=opts.get('angle')
        check(angle is None or type(angle) in (int,float) and -180<=angle<=180,'角度须在 −180° 到 180° 之间','Use −180 to 180 degrees')
        note=self.current
        if not note or (zid,angle)!=(note['id'],note['angle']):
            cut=story_section.solve(self.paint,zid,angle)
        else:cut=self.section
        page,values=story_board.draw(m,self.images,self.paint,self.proof,cut,zid,idx,lang,title.strip())
        data=BytesIO()
        with page.pixels(59) as raster:
            raster.convert('RGB').save(data,'JPEG',quality=94,subsampling=0)
        self.ticket=key()
        self.page=page
        self.lang=lang
        self.values=values
        self.section=cut
        self.current=dict(id=zid,index=idx,angle=angle,title=title,lang=lang)
        self.output=None
        return dict(self.current,ticket=self.ticket,preview='data:image/jpeg;base64,'+base64.b64encode(data.getvalue()).decode('ascii'),
                    measures=values['measures'],actual=cut['angle'],length=cut['length_m'],elevation=[cut['min_z'],cut['max_z']],
                    context=story_models.review(self.paint,m['series'],idx,cut),hosts=getattr(self,'hosts',{}),
                    zones=self.zones,sample=self.sample,inputs=proof['inputs'],titleOnPage=page.title)
    def restore(self,path,lang):
        from paint_link import parse
        self.recheck()
        check(path.name.lower()=='study.json' and _file(path.parent,'Study.json').stat().st_size<=32*1024**2,
              '请选择导出目录中的 Study.json','Select Study.json in the export folder')
        doc=parse(path.read_bytes())
        check(isinstance(doc,dict) and doc.get('schema')=='Flowline.study/1'
              and doc.get('packages')==[v.digest for v in self.slots] and doc.get('paint_sha256')==self.stamps[0]
              and doc.get('mask_sha256')==self.paint['digest'],
              '请使用与两版设计和改造包相匹配的排版记录','Select a sheet for these two designs and this paint package')
        settings=doc.get('settings')
        check(isinstance(settings,dict) and all(k in settings for k in ('id','index','title','angle')))
        # Keep the user's current language. Recompute geometry and numbers from the verified inputs.
        return self.preview(dict(lang=lang,**{k:settings[k] for k in ('id','index','title','angle')}))
    def save(self,parent,jobs=()):
        check(parent.is_dir() and not _linked(parent.lstat()) and
              all(not parent.resolve().is_relative_to(d.resolve()) for d in [self.path.parent,*[s.root for s in self.slots]]),
              '请在原始设计与改造目录之外保存','Save outside the original design and paint folders')
        self.recheck()
        self.output=None
        with tempfile.TemporaryDirectory(prefix='Flowline_page_',dir=parent) as tmp:
            stage=Path(tmp)/'Study'
            stage.mkdir()
            paper=story_board.render(stage,self.page,self.lang)
            section_files(stage,self.section)
            hydro(stage,self.meta,self.values['measures'])
            digest={f.name:_hash(f) for f in sorted(stage.iterdir())}
            record=dict(schema='Flowline.study/1',sheet=paper,settings=self.current,printed_title=self.page.title,
                        section=self.section,proof=self.proof,values=self.values,packages=[v.digest for v in self.slots],
                        paint_sha256=self.stamps[0],mask_sha256=self.paint['digest'],files=digest)
            (stage/'Study.json').write_text(json.dumps(record,indent=2,ensure_ascii=False,allow_nan=False),'utf8')
            extra=story_models.write(stage/'Study.json',record,stage/'Models',jobs) if jobs else []
            self.recheck()
            target=parent/('Flowline_Study_'+key()[:12])
            check(not target.exists() and not target.is_symlink())
            stage.rename(target)
            self.output=target
        return dict(folder=target.name,files=list(digest)+['Study.json']+['Models/'+k for k in extra],sheet=paper)

def dispatch(session,a,studio=None):
    check(session.current and session.current[0].get('series'),'请先对照有时序的两个设计包','Compare two designs with time series first')
    op=a['op']
    if op=='studyOpen':
        demo=bool(a.get('sample'))
        if demo:
            check(session.h.examples is not None)
            where=session.h.examples/'Paint'/'Paint.json'
        else:
            where=session.h.pick('json','Paint.json')
            if not where:return
        study=Study(session,where,demo)
        study.hosts=story_models.available(study.slots,studio)
        if demo and a.get('fromLibrary'):
            result=study.restore(session.h.examples/'Study/Study.json',a.get('lang'))
        else:result=study.preview(a,True)
        session.study=study
        return result
    story=session.study
    check(story and story.ticket==a.get('ticket'),'请先重新预览展板','Refresh the board preview')
    if op=='studyPreview':return story.preview(a)
    if op=='studyRestore':
        path=session.h.pick('json','Study.json')
        return story.restore(path,a.get('lang')) if path else None
    if op=='studySave':
        jobs=story_models.selection(story.slots,studio,a)
        target=session.h.choose()
        if not target:return
        return story.save(target,jobs)
    if op=='studyReveal' and story.output:
        check(story.output.is_dir() and not _linked(story.output.lstat()))
        os.startfile(str(story.output));return True
    if op=='studyClose':
        session.study=None
        return True
    check(False)
