"""Write evidence, separate working INPs and scaled editable geometry. No adoption."""
from pathlib import Path
import csv,hashlib,json,shutil,tempfile,secrets,copy
from handoff import _linked
from pair_export import cell
from plan_session import digest,guard
from station_run import _sha,_write
import choice_plan,storm_archive,focus_eval

def tables(folder,p):
    options={v['id']:i for i,v in enumerate(p['options'],1)}
    trials={(r['layout'],r['event'],r['route'],r['step']):r for r in p['data']}
    assert len(options)==len(p['options']) and len(trials)==p['summary']['paired_count']
    with (folder/'Trials.csv').open('x',encoding='utf-8-sig',newline='')as f, (folder/'Flags.csv').open('x',encoding='utf-8-sig',newline='') as g:
        w=csv.writer(f);z=csv.writer(g)
        keys='option id storm event routing_s report_s'.split()
        w.writerow(keys+'status node units limit base_flood_peak design_flood_peak delta_peak node_record surface_peak_reduction_pct volume_reduction_pct lower_pct base_nc_pct design_nc_pct base_sha256 design_sha256'.split())
        z.writerow(keys+'source reason node units before after change program_tolerance'.split())
        for layout,k in options.items():
            for route,step in p['settings']:
                for i,e in enumerate(p['events']):
                    key=[k,layout,i+1,cell(e.get('grid',{}).get('label') or e['code']),route,step]
                    record=trials.get((layout,i,route,step))
                    if not record:
                        w.writerow(key+['not_run',cell(p['node']),p['unit'],p['ceiling']]+['']*11)
                        continue
                    v=record['result'];c=v['cell']
                    status='ceiling' if v['exceeds'] and c['pass_goal'] else c['reason']
                    w.writerow(key+[status,cell(p['node']),p['unit'],p['ceiling'],v['from_node'],v['to_node'],v['difference'],
                                  v['recorded'],c['peak_pct'],c['volume_pct'],c['lower_pct'],*v['convergence'],
                                  record['input'],c['input_sha256']])
                    for flag in v['flags']:
                        z.writerow(key+[flag['source'],flag['reason'],cell(flag['node'] or ''),flag['unit'],
                            flag['base'],flag['design'],flag['change'],flag['tolerance']])
                    if v['exceeds']:
                        z.writerow(key+['RPT','ceiling',cell(p['node']),p['unit'],p['ceiling'],v['to_node'],
                                        v['to_node']-p['ceiling'],0])
    with (folder/'Layouts.csv').open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow('option id status parent catchment method area_m2 total_m2_repeated units from_imperv_pct source_inp'.split())
        for i,v in enumerate(p['options'],1):
            for z in v['rows']:
                w.writerow([i,v['id'],p['summary']['items'][i-1]['status'],v['seed'],cell(z['id']),z.get('method',v['kind']),
                            z['area_m2'],v['area_m2'],z.get('units'),z.get('from_imperv_pct'),f"{i:02d}-{v['id']}.inp"])

def verify_constraints(job,ids):
    import storm_design as sd
    proof=job.search.proof;c=job.report['constraints'];cap=proof['capacity']
    excluded=proof['map']['exclusions']
    valid=cap==sd.inspect(job.search.source,cap['protected'],caps_m2=cap['caps_m2'])
    goals={k:proof['goal'].get(k,0) for k in ('peak_pct','volume_pct')}
    guard(valid and proof.get('methods')==c['methods'] and goals==job.report['goal'] and
          proof.get('setback_m')==c['setback_m'] and proof.get('budget_m2')==c['budget_m2'] and
          proof.get('min_piece_m2',0)==c.get('min_piece_m2',0) and
          c.get('exclusion_sha256')==(digest(sd._canonical(excluded)) if excluded else None),
          '设计目标、地块或用地约束已变化，请重算','Targets, parcels or limits changed. Rerun the check')
    for code in ids:
        plan=job.choices[code]['plan']
        guard(plan['kind'] in c['methods'] and plan['protected']==cap['protected'] and
              plan['caps_m2']==cap['caps_m2'] and plan['area_m2']<=c['budget_m2']+1e-7,
              '保护分区、面积限制或措施不一致','Protected catchments, caps or measures differ')

def identity(report,files):
    """Seal the correspondence between the rows, settings, node and raw evidence."""
    return digest(json.dumps([report,files],ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')))

def verify(job):
    p=job.report
    guard(job.progress['stage']=='complete' and p and digest(job.search.source)==p['source_sha256'] and
          _sha(job.engine)==p['engine'],'来源或程序已变化，请重算','Source or engine changed. Recompute')
    guard(getattr(job,'completed_digest',None)==identity(p,job.files) and job.node==p['node'] and
          job.ceiling==p['ceiling'],'复核条件、逐场记录或原始文件对应关系已变化','Review settings or trial associations changed')
    ids=[v['id'] for v in p['options']]
    verify_constraints(job,ids)
    actual=focus_eval.aggregate(p['events'],p['settings'],ids,p['data'])
    guard(p['summary']==actual and p['reversals']==focus_eval.rank_changes(actual['items'],p['flow']),
          '复核统计已变化','Review summary changed')
    handles={t['input']for t in p['data']}|{t['result']['cell']['input_sha256']for t in p['data']}
    guard(len(handles)==p['performed'] and set(job.files)=={sha+'/'+name for sha in handles for name in
        ('model.inp','model.rpt','model.out')},'原始资料数量不符','Missing raw evidence')
    for name,sha in job.files.items():
        f=job.folder/name
        guard(f.is_file() and not _linked(f.parent.lstat()) and not _linked(f.lstat()) and _sha(f)==sha and
              (f.suffix!='.inp' or f.parent.name==sha),'复算文件有改动，请重算','Trial file changed. Rerun the check')

def package(job,parent,lang,selected,renderer):
    verify(job)
    p=copy.deepcopy(job.report)
    p['initial_default']=p['default']
    p['chosen_by_user']=bool(selected)
    if selected:
        guard(selected in job.choices,'请重新选择重点方案','Choose a layout in this study')
        p['default']=selected
    parent=Path(parent)
    guard(lang in ('zh','en') and parent.is_dir() and not _linked(parent.lstat()),'请指定本地目录','Choose a local folder')
    guard(shutil.disk_usage(parent).free>job.used+250*1024**2,'导出位置空间不足','Not enough free space to export')
    name='Flowline_NodeDesign_'+secrets.token_hex(5)
    guard(len(str(parent/name))<144,'保存路径太长，请选更短的位置','Choose a shorter path')
    stage=Path(tempfile.mkdtemp(dir=parent,prefix='Flowline_Partial_'))
    source=job.search.source
    (stage/'Source.inp').write_bytes(source.encode('utf8'))
    proof=job.search.proof
    p['constraints'].update(protected=proof['capacity']['protected'],caps_m2=proof['capacity']['caps_m2'],
                            exclusions=proof['map']['exclusions'])
    maps=dict(capacity=proof['capacity'],map=proof['map'],options=[])
    designs=stage/'Layouts';designs.mkdir()
    for i,o in enumerate(p['options'],1):
        key=o['id'];v=job.choices[key]
        inp=storm_archive._source(source,v['plan'])
        guard(inp==job.designs[key] and digest(inp)==v['plan']['input_sha256'] and o['layout']==v['layout'],
              '候选已变化，请重算','Layout changed. Rerun the check')
        label=f'{i:02d}-{key}'
        (designs/(label+'.inp')).write_bytes(inp.encode('utf8'))
        _write(designs/(label+'.json'),v['plan'])
        maps['options'].append(dict(layout=o['layout'],score=dict(kind=o['kind'])))
    choice_plan.write(stage,maps)
    _write(stage/'Focus.json',p)
    tables(stage,p)
    if p['events'][0].get('grid'):
        import hour_set,storm25
        guard(hour_set.events(source)==p['events'],'格点时窗已变化','The rainfall data changed')
        selection=hour_set.metadata(source)
        grid=storm25.get(selection)
        _write(stage/'Grid.json',dict(selection=selection,timezone='UTC+8',window_end='exclusive',
              dataset={k:grid[k]for k in ('source','version','sourceUrl','license','licenseUrl','attribution','km','lon','lat','missing','total')}))
        for i,e in enumerate(p['events'],1):
            (stage/f'Window-{i:02}.csv').write_bytes(storm25.table(grid,e['grid']).encode('utf-8-sig'))
    if renderer:
        names=renderer(stage,source,p,lang)
        guard(names and all((stage/n).is_file() for n in names) and {Path(n).suffix.lower() for n in names}>={'.svg','.pdf','.png','.psd'},
              '图纸输出不完整','Incomplete drawings')
    (stage/'README.txt').write_text(
        'Flowline · 关注节点与方案复查 / Node design review\n'
        '这是一套复核资料。Layouts 含未通过、提前停止或待复核的计算副本，不得直接用作工程结论。\n'
        'These are study copies. Layouts include rejected and incomplete trials. Do not use as construction approval.\n'
        'Source.inp 是初始工程。Layouts 按原雨和原设置保存，提前停止时可能未验证原雨。编号对应 Footprints.dxf 图层和 Layouts.csv。\n'
        'Source.inp is the base project. Layouts retain original rain and settings, which may be untested after early stop. Match IDs in Layouts.csv to DXF layers.\n'
        'Trials.csv 每行是一场雨、一组设置、一种布局。not_run 是未计算。按两侧 SHA 在 Models 中找到对应的 INP、RPT 和 OUT。\n'
        'Trials.csv lists each storm, setting and layout. not_run means untested. Use the two hashes to find both models, reports and binary results in Models.\n'
        'Flags.csv 分列节点、系统和采样值，程序门限只用于筛查。RPT 取内部峰值，OUT 仅为保存的读数。未收敛、结果反转和微小变化需结合实测复核。\n'
        'Flags.csv separates nodes, system and sampled data. Tolerances are screening rules. Compare RPT internal peaks and saved OUT samples. Check convergence and rank changes against observations.\n'
        'Focus.json 记录全部设置、状态及排序变化。地表径流量下限只考虑报告舍入。节点溢流不能直接换算为地面淹水深度。\n'
        'Focus.json records settings, states and order changes. The volume bound covers report rounding only. Node flooding does not give street water depth.\n',
        'utf-8-sig')
    files={f.relative_to(stage).as_posix():_sha(f) for f in stage.rglob('*') if f.is_file()}
    for path,sha in job.files.items():
        out=stage/'Models'/path
        out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(job.folder/path,out)
        guard(_sha(out)==sha,'复制后摘要不符','Evidence copy mismatch')
        files['Models/'+path]=sha
    _write(stage/'Manifest.json',dict(schema='Flowline.focus-manifest/1',files=files))
    final=parent/name
    guard(not final.exists() and not final.is_symlink(),'目标位置已存在','Destination exists')
    stage.rename(final)
    return final

def save(job,parent,lang,selected):
    import focus_art
    return package(job,parent,lang,selected,focus_art.write)
