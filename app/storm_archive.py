"""Self-contained matched storm inputs, tabular audit and optional editable matrix."""
import json,tempfile,csv,secrets
from pathlib import Path
from handoff import _linked,_hash
from pair_export import cell
from plan_session import digest,guard
from sheet import pdf_book

def _write_json(file,value):
    file.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,indent=2),'utf8')

def _source(text,plan):
    import storm_design,lid_variant,mixed_plan
    return {'rg':lid_variant,'deseal':storm_design,'mixed':mixed_plan}[plan['kind']].apply(text,plan)

def write(search,current,root,lang,layers):
    import storm_events,storm_plate
    p=search.proof
    report=p['storms']
    dest=root/'StormChecks';dest.mkdir()
    events=report['events']
    shown=report['options']
    selected=report['count']>0
    refs=report['references']
    guard(digest(current)==p['source_sha256'] and search.progress['stage']=='complete',
          '项目已改变，请重算','Project changed. Run again')
    index={q['id']:i for i,q in enumerate(shown,1)}
    details=[search.comparison[q['id']]for q in shown]
    inputs=[current]+[_source(current,v['score']['plan'])for v in details]
    guard(sum(len(x.encode('utf8')) for x in inputs)*len(events)<=384*1024*1024,
          '模型过大，请减少对照雨型','Reduce the storm count to export this size of model')
    files=[]
    calendar=None
    if events[0].get('grid'):
        import hour_set,storm25
        guard(hour_set.events(current)==events,'年库或时窗已改变','Grid or hourly selection changed')
        args=hour_set.metadata(current)
        calendar=storm25.get(args)
        _write_json(dest/'Source.json',dict(selection=args,timezone='UTC+8',window_end='exclusive',
             dataset={k:calendar[k] for k in ('source','version','sourceUrl','license','licenseUrl','attribution','km','lon','lat','missing','total')},
             assumption='Hourly reanalysis. Each window starts independently. Dry tail does not guarantee empty storage.'))
    for i,e in enumerate(events):
        name=f"{i+1:02d}-{e['code']}"
        sub=dest/name;sub.mkdir()
        if calendar:
            (sub/'Calendar.csv').write_bytes(storm25.table(calendar,e['grid']).encode('utf-8-sig'))
        with (sub/'Rain.csv').open('x',encoding='utf-8-sig',newline='')as f:
            table=csv.writer(f);table.writerow(['minute','mm_h'])
            for j,v in enumerate(e['values']):table.writerow([j*e['step_s']//60,v])
        for k,model in enumerate(inputs):
            record=refs[i] if k==0 else shown[k-1]['cells'][i]
            if record is None:continue
            variant=storm_events.apply(model,e) if i else model
            guard(digest(variant)==record['input_sha256'],'导出输入与模拟记录不符','Export does not match simulation input')
            tag='Reference' if not k else ('Selected' if selected else 'Diagnostic')
            path=sub/f'{k:02d}-{tag}.inp'
            path.write_bytes(variant.encode('utf8'))
            files.append(dict(event=e['code'],file=path.relative_to(dest).as_posix(),
                              candidate=shown[k-1]['id'] if k else None,sha256=_hash(path)))
    with (dest/'Checks.csv').open('x',encoding='utf-8-sig',newline='')as f:
        t=csv.writer(f)
        t.writerow(['card','candidate','kind','area_m2','event_no','storm','rain_mm','flow_unit','base_peak','peak',
                    'peak_drop_pct','base_volume_m3','volume_m3','volume_drop_pct','conservative_volume_drop_pct',
                    'event_result','eligible_all','nodes_worse','base_unconverged_pct','design_unconverged_pct','model_sha256'])
        for row in report['rows']:
            for j,z in enumerate(row['cells']):
                seq=[index.get(row['id'],''),row['id'],row['kind'],row['area_m2'],j+1,
                     events[j]['code'],refs[j]['rain_mm'],report['flow']]
                if not z:t.writerow(seq+['']*7+['failed',False,'',refs[j]['nc_pct'],'','']);continue
                t.writerow(seq+[z['base_peak'],z['peak'],z['peak_pct'],z['base_volume_m3'],z['volume_m3'],z['volume_pct'],
                        z['lower_pct'],z['reason'],row['eligible'],cell(' | '.join(z['nodes'])),
                        refs[j]['nc_pct'],z['nc_pct'],z['input_sha256']])
    page=storm_plate.overview(report,lang)
    (dest/'Matrix.svg').write_text(page.svg(),'utf8')
    with page.pixels(150)as image:image.save(dest/'Matrix.png',dpi=(150,150))
    pdf_book(dest/'Matrix.pdf',[page])
    if layers:
        from native_psd import save_editable_psd
        save_editable_psd(dest/'Matrix.psd',page,150)
    _write_json(dest/'Checks.json',dict(report,reference=p['source_sha256'],inputs=files,diagnostic_only=not selected,
           model_roles=[dict(id=q['id'],plan=v['score']['plan'],layout=v['layout'])for q,v in zip(shown,details)],
           rejected_before_comparison=p['rejected'],skipped=p['skipped'],budget_m2=p['budget_m2'],
           setback_m=p['setback_m'],minimum_piece_m2=p.get('min_piece_m2',0),constraints=p['map'],trials_per_method=p['trials_per_method'],methods=p['methods']))
    guide=('矩阵中各列是入选方案。' if selected else '没有全场次达标方案。图中对照案只供排查，不可视作推荐。')
    if calendar and selected:
        import folio_storm
        folio_storm.write(search,dest,lang,layers)
        guide+='先看 Overview.pdf 综合展板，再读 Matrix.pdf 与 Checks.csv。字母按场次目录顺序，数字按入选列。各场共同坐标，线段按时段极值简化，峰值以完整报告序列为准。Overview.json 记录绘图点、各区面积、视角和来源摘要。\n'
        guide+='Start with Overview.pdf, then Matrix.pdf and Checks.csv. Letters follow storm folders. Numbers follow the shortlist. Shared axes, with extremes retained per plotting bin. Peaks use the full output series. See Overview.json for plot points, footprints, views and input hashes.\n'
    if calendar:
        guide+='每个子目录按原日历单独计算，现状与各候选使用相同降雨。Source.json 记录查询点、格点与数据来源。Calendar.csv 使用北京时间，包含实有的无雨尾段。各场独立初始化，需检查雨前湿润与雨后退水。区域逐小时再分析不能替代实测或设计暴雨。\n'
    else:guide+='每个子目录是同一雨型的现状与对应模型。除原场和用户输入外，均为合成敏感性试验。\n'
    guide+='Rain.csv 按相对于首个雨量记录的分钟与时段雨强 mm/h 排列。累计量以 SWMM 报告为准。\n'
    guide+='Checks.csv 逐案逐场记录。减量下限仅考虑两份报告的水量舍入。缺失或失败不能算通过。请检查未收敛、节点、时步敏感性和当地降雨代表性。\n'
    guide+=('Selected columns met the screening rules.' if selected else 'No feasible shortlist. The displayed layouts are diagnostic only.')
    if calendar:guide+=' Source.json records the search point and grid. Calendar.csv gives hourly values including the dry tail in UTC+8. Each date has its own reference and starts independently. Review antecedent conditions and drainage. Reanalysis does not replace observations or design storms.\n'
    else:guide+=' Each storm folder contains the matched reference and layouts. Generated rainfall patterns are synthetic sensitivity tests.\n'
    guide+='Rain.csv lists offsets in minutes from the first rain record and interval intensity in mm/h. Checks.csv lists evaluated pairs. The volume bound covers RPT rounding only. Review convergence, nodes, timestep sensitivity and storm suitability.\n'
    (dest/'README.txt').write_text(guide,'utf-8-sig')
    _write_json(dest/'Manifest.json',{f.relative_to(dest).as_posix():_hash(f)for f in sorted(dest.rglob('*')) if f.is_file()})

def diagnostic(search,current,parent,lang,layers):
    parent=Path(parent)
    guard(parent.is_dir() and not _linked(parent.lstat()) and search.proof.get('storms') and
          not search.proof['options'],'请选择本地文件夹','Choose a local directory')
    title='Flowline_Diagnostic_'+secrets.token_hex(5)
    with tempfile.TemporaryDirectory(dir=parent,prefix='Flowline_Storm_')as temp:
        stage=Path(temp)/title;stage.mkdir()
        write(search,current,stage,lang,layers)
        guard(not (parent/title).exists(),'目录已存在','Folder exists')
        stage.rename(parent/title)
    return parent/title
