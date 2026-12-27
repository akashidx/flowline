"""Keep an exact terrain-to-model association only within the active desktop session."""
from pathlib import Path
import handoff
from plan_session import digest,guard

def file_sha(file):
    p=Path(file)
    guard(p.is_file() and not handoff._linked(p.lstat()),
          '请选择普通本地场地文件。','Choose a regular local site file.')
    return handoff._hash(p)

def load(app,site,file,scale,checksum,original_faces=None):
    guard(file_sha(file)==checksum,'场地在载入期间已改变，请重开。','Site changed while loading. Reopen the source file.')
    app._site_source=(file,scale)
    app._site=site
    app._origin=dict(site=site,file=file,scale=scale,checksum=checksum,generated=set(),tin=original_faces)

def check(app):
    ctx=getattr(app,'_origin',None)
    guard(ctx and ctx['site'] is app._site and app._site_source==(ctx['file'],ctx['scale']),
          '场地已切换。请重新生成。','The active site has changed. Rebuild the model.')
    guard(file_sha(ctx['file'])==ctx['checksum'],
          '原始模型在导入后已改变。请重新导入场地并重算。','Site file changed since import. Reload the site and run again.')
    return ctx

def register(app,source):
    site=app._site
    if site.get('cad') or not getattr(app,'_origin',None):return
    ctx=check(app)
    ctx['generated'].add(digest(source))

def available(app,task):
    ctx=getattr(app,'_origin',None)
    if not ctx or ctx['site'] is not app._site or app._site_source!=(ctx['file'],ctx['scale']):return
    if digest(task.source) not in ctx['generated']:return
    if ctx['site'].get('partition') or ctx['file'].suffix.lower() not in ('.json','.skp','.blend'):return
    return ctx['file'].name

def write(app,task,dest,lang,formats):
    from atlas import Atlas
    import exchange
    guard(available(app,task),'本轮现状与导入场地不一致。','The active site does not match this reference.')
    ctx=check(app)
    binding=[]
    def output(out,report,snap):
        # The private render must use exactly the reference rain and simulation of this search.
        ref=task.proof['options'][0]['score']['baseline']
        import storm_design
        guard(storm_design._summary(snap)==ref,'基准复算不同，请重新比选。','Reference results changed. Rerun the search.')
        book=Atlas(task.source,out,report,dict(title=ctx['file'].stem,
             scenario='Reference' if lang=='en' else '现状',lang=lang))
        meta=exchange.write(book,(ctx['file'],ctx['scale']),dest,
          dict(style='landscape',pixels=2400,solid='.skp' in formats,placement_skp_only='.blend' not in formats),
          app._skp,app._blender,lambda s:None)
        guard(check(app) is ctx and meta['sha256']==ctx['checksum'] and
              meta['input_sha256']==handoff.project_key(task.source,full=True),
              '出图时场地或基准已改变。请重新导入。','Site or reference changed during export. Reload first.')
        for fmt in formats:
            key={'.skp':'Analysis.skp','.blend':'Landscape.blend'}[fmt]
            guard(key in meta['files'],key+' 缺失，请检查三维软件配置。',key+' missing. Check your 3D software setup.')
        binding.append(meta)
    task._simulate(task.source,on_verify=output)
    return binding[0]

def ground(app,task,response):
    """Post-search view of the imported surfaces. Never alter the hydraulic score or its proof."""
    ctx=getattr(app,'_origin',None)
    if not ctx or ctx['site'] is not app._site or digest(task.source) not in ctx['generated']:return
    if not response.get('options'):return
    if not ctx.get('tin'):return {'unavailable':True}
    import choice_site,opt_spatial
    measured={}
    try:
        # The drape routine used by the 3D package clips the original triangles
        # before measuring heights. Never infer a footprint from a zone mean.
        for option in response['options']:
            by_zone={}
            for row in option['layout']['rows']:
                key=row['id']
                triangles=ctx['tin'][key]
                triangles=[(t[0],t[2],t[1]) if opt_spatial._cross(*t)<0 else t for t in triangles]
                relief=[]
                for i,part in enumerate(row['parts'],1):
                    part3=choice_site._piece(part,triangles,i)
                    relief.append(dict(number=i,area=part3['area_m2'],lo=part3['min_z'],hi=part3['max_z'],
                                       delta=part3['max_z']-part3['min_z'],slope=part3['max_slope_pct']))
                by_zone[key]=relief
            measured[option['score']['id']]=by_zone
        task.ground_source=dict(reference=digest(task.source),sha=ctx['checksum'],scale=ctx['scale'],
                                names={z['id']:z['name'] for z in ctx['site']['zones']},tin=ctx['tin'])
        return dict(options=measured)
    except (ValueError,KeyError,TypeError,IndexError,ArithmeticError):
        return {'unavailable':True}

def example(home,base,format):
    """The lesson's defaults are keyed to these exact fabricated surfaces."""
    expected={'json':'5dc8ec23faf10a94486c510f29791454efeed0094f67e2a612d46cf91030695a',
              'png':'539d7ecd4f4468589fe18c8a24837f27ed0f0ded3f97df5c58c8dddfe597f398'}[format]
    for root in [home,base]:
        p=Path(root)/'blender'/'FoldedVale'/('FoldedVale.'+format)
        if p.is_file() and p.stat().st_size<2*1024**2 and file_sha(p)==expected:return p
    raise ValueError('未找到原始栖谷里示例，请使用完整软件包。 / Original Folded Vale example missing. Use the complete application package.')
