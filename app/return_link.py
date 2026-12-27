"""Bring edited Flowline paint geometry back to a fresh model-registered PSD."""
from pathlib import Path
import csv,hashlib,json,math,os,shutil,tempfile
from handoff import _hash,_file,_linked,inventory,project_key
from paint_link import parse,compact,Prepared
from paint_mesh import check
import feedback,return_mask,return_psd

EXAMPLES=('Shift','Cross')
MODEL={'.blend':'Landscape.blend','.skp':'Analysis.skp'}

def is_file(path,limit=512):
    check(path.is_file() and not _linked(path.lstat()) and 0<path.stat().st_size<=limit*1024**2,
          '请选择有效的本地副本','Choose a regular local copy')

def template(folder,ext,book):
    key=MODEL[ext]
    m,r=inventory(folder)
    check(m['input_sha256']==project_key(book.source,True),
          '底图对应的是另一个 INP。请打开改图前的工程并模拟',
          'The original Design folder belongs to another INP. Open and run the model before edits.')
    check(key in m['files'],'原设计包缺少 '+key,'Missing base design '+key)
    base=_file(folder,key)
    is_file(base)
    digest=_hash(base)
    check(m['files'][key]==digest,'原始模型已变，请从未修改的 Design 文件夹读取',
          'The base model has changed. Choose the unmodified Design package.')
    return base,digest,r['digest']

def extract(studio,base,edited):
    ext=edited.suffix.lower()
    check(ext in MODEL)
    if ext=='.skp':check(studio._skp,'请在场地模型页选择 SketchUp','Select SketchUp on the Site tab')
    else:check(studio._blender,'请在场地模型页选择 Blender','Select Blender on the Site tab')
    # Give the native readers independent copies with known relative names.
    with tempfile.TemporaryDirectory(dir=studio._wd,prefix='native-') as tmp:
        temp=Path(tmp);ref=temp/base.name;model=temp/('Edited'+ext)
        shutil.copyfile(base,ref);shutil.copyfile(edited,model)
        fingerprint=_hash(model)
        if ext=='.skp':
            import skp
            target=temp/'Proposal.json'
            skp.convert(model,target,'redraw',studio._skp)
            is_file(target,64)
            doc=parse(target.read_bytes())
        else:
            import return_blend
            doc=return_blend.extract(studio._blender,ref,model)
        check(_hash(ref)==_hash(base) and _hash(model)==fingerprint==_hash(edited),
              '读取过程中模型已变化，请重选','A model changed while reading. Select it again.')
        return doc,fingerprint

def preview(session,studio,a):
    book=studio._book
    check(book and book.source==a['text'],'请先刷新图集','Refresh the atlas first')
    session.active=session.output=session.redraw=None
    studio._painting=studio._paint_art=None
    demo=a.get('example')
    how='sample' if demo else a['design']
    check(how in ('file','last','sample','folder'))
    choice=session.h.select(studio,how)
    if not choice:return
    folder=choice.folder
    if demo:
        check(demo in EXAMPLES)
        where=session.h.examples/'Return'/demo
        edited=_file(where,demo+'.skp')
    else:
        edited=session.h.pick('skp blend','FL_DESEAL')
        if not edited:return
    ext=edited.suffix.lower()
    check(ext in MODEL,'请选择改过的 SKP 或 BLEND 副本','Select an edited SKP or BLEND copy')
    is_file(edited)
    base,digest,link=template(folder,ext,book)
    check(not base.samefile(edited),'请另选已修改的模型副本','Choose an edited model copy')
    session.status='01 / 04　读取改造面 · Read geometry'
    if demo:
        # Pre-extracted model geometry enables an offline tutorial without
        # installing a 3D application. Always identify this mode in the review.
        f=_file(where,'Proposal.json')
        is_file(f,64)
        seal=_file(where,'Manifest.json')
        is_file(seal,2)
        ref=parse(seal.read_bytes())
        check(ref['schema']=='Flowline.return-example/1' and ref['link_sha256']==link
              and ref['name']==demo and ref['source']==book.key and ref['files']['Proposal.json']==_hash(f),
              '练习记录与底图不一致，请核对安装目录','Study data has changed. Check the original installation.')
        doc=parse(f.read_bytes())
        fingerprint=_hash(edited)
        check(ref['files'][edited.name]==fingerprint)
        check(doc['edit_sha256']==fingerprint,'练习稿已变化，请用实际模型重新读取','Practice copy changed. Read the actual model.')
    else:doc,fingerprint=extract(studio,base,edited)
    check(doc['source_sha256']==digest,'模型和原设计不匹配','Edited model and base design differ')
    page=a['page'];dpi=a['dpi']
    session.status='02 / 04　投影与去重 · Merge footprints'
    mask,stats=return_mask.paint(book,doc,page,dpi)
    temp=Path(tempfile.mkdtemp(dir=studio._wd,prefix='redraw-'))
    psd=temp/(page+'-FL_DESEAL.psd')
    session.status='03 / 04　生成分层 PSD · Compose layers'
    out=return_psd.write(psd,book,page,dpi,mask)
    session.status='04 / 04　校核透明度及地形 · Check opacity and terrain'
    check(studio._book is book)
    info=feedback.inspect_sheet(studio,a,book,psd)
    try:
        check(abs(stats['ink_m2']-out['mask_px']*stats['cell_m2'])<1e-5)
        check(abs(info['totals']['inside_px']-out['inside_px'])<1e-5)
        active=Prepared(folder,studio._paint_art)
        check(active.digest==link and _hash(edited)==fingerprint and active.models[base.name]==digest)
        check(studio._book is book)
    except Exception:
        studio._painting=studio._paint_art=None
        raise
    stats.update(file=edited.name,example=demo or '',layer_count=out['editable_text_layers'],
                 map_m2=sum(row['map_painted_m2']for row in info['rows']),
                 outside_m2=out['outside_px']*stats['cell_m2'])
    session.active=active
    session.redraw=dict(edited=edited,sha=fingerprint,base=digest,statistics=stats,psd=psd,output=None)
    return dict(info=info,stats=stats,token=active.token,
                blender=bool(studio._blender and MODEL['.blend'] in active.models),
                skp=bool(studio._skp and MODEL['.skp'] in active.models))

def recheck(session):
    snap=session.redraw
    check(snap and session.active,'请重新选择改图','Select the edited model again')
    is_file(snap['edited'])
    check(_hash(snap['edited'])==snap['sha'],'三维稿已变，请重新读取','The edited file has changed. Read it again.')
    session.active.recheck()

def thumbnail(session):
    from PIL import Image
    import io,base64
    recheck(session)
    out=io.BytesIO()
    with Image.open(session.redraw['psd']) as pic:
        pic.thumbnail((1754,1360),Image.Resampling.LANCZOS)
        pic.convert('RGB').save(out,'JPEG',quality=94,subsampling=0)
    return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode('ascii')

def compare_data(session):
    from paint_link import open_paint
    snap=session.redraw
    if snap['statistics']['example']:path=session.h.examples/'Paint/Paint.json'
    else:path=session.h.pick('json','Paint.json')
    if not path:return
    before=open_paint(path)
    after=session.active.data
    # The old snapshot is a design intention on the exact same source, not
    # necessarily the one used to produce the edited copy.
    for key in ('source','input_sha256','link_sha256','files','terrain','plan','strength','assumption'):
        check(before[key]==json.loads(compact(after[key])),
              '请使用同一原场地、模式和改造比例的 Paint.json · '+key,
              'Use Paint.json for the same design, treatment and mode · '+key)
    return before,_hash(path)

def save(session,parent,compare=None,lang='zh'):
    from pair_export import cell
    recheck(session)
    a=session.active
    snap=session.redraw
    stats=snap['statistics'].copy()
    stats.pop('file',None)
    p=snap['psd'];info=a.art[2]
    check(parent.is_dir() and not _linked(parent.lstat()) and not parent.resolve().is_relative_to(a.folder.resolve()),
          '请选择原设计目录以外的路径','Choose a folder outside Design')
    fields=('id','before','after','coverage_pct','map_painted_m2','area_m2','lid_m2','nonlid_m2','removed_m2')
    with tempfile.TemporaryDirectory(dir=parent,prefix='Flowline_Edit_') as stage:
        src=Path(stage);draft=src/'Return';draft.mkdir()
        shutil.copyfile(p,draft/p.name)
        check(_hash(draft/p.name)==info['digest'])
        with (draft/'Zones.csv').open('x',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f);writer.writerow(fields)
            for row in info['rows']:writer.writerow([cell(row[k]) if k=='id' else row[k]for k in fields])
        if compare:
            import move_plate
            session.status='A3 · 位置对比 / Placement study'
            with tempfile.TemporaryDirectory(dir=src) as plates:
                move_plate.write(Path(plates),compare[0],json.loads(compact(a.data)),lang)
                for ext in ('.png','.pdf','.psd','.svg'):
                    name='Flowline-Move-'+lang.upper()+ext
                    file=Path(plates)/name
                    is_file(file)
                    file.rename(draft/name)
        doc=dict(schema='Flowline.return/1',comparison_sha256=compare[1]if compare else None,source=info['source'],link_sha256=a.digest,
                 input_sha256=a.data['input_sha256'],model_sha256=snap['base'],edit_sha256=snap['sha'],
                 page=info['page_id'],dpi=info['dpi'],units='m',blend='max',raster=stats,totals=info['totals'],
                 sheet_values='baseline',require_new_run=True,
                 strength=info['strength'],assumption=info['assumption'],
                 files={f.name:_hash(f) for f in draft.iterdir()})
        (draft/'Return.json').write_text(json.dumps(doc,indent=2,allow_nan=False),'utf8')
        recheck(session)
        dest=parent/('Flowline_Return_'+os.urandom(6).hex())
        check(not dest.exists() and not dest.is_symlink())
        draft.rename(dest)
    snap['output']=dest
    return dict(folder=dest.name,psd=p.name)
