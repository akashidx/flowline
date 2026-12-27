"""One verified packet behind the drawing, delivery folder, and five model inputs."""
from pathlib import Path
import hashlib,json,csv,copy
import folio_plate,folio_data,move_service,handoff,choice_models
from plan_session import guard,digest

def token(d,lang):
    return hashlib.sha256(json.dumps([d,lang],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def guide(d,ground,en):
    g=d['ground'];sel=d['section'];ref,a,b=sel['runs']
    t=lambda zh,us:us if en else zh
    risks=[]
    if sel['rank']['flags'][a['index']]:risks.append(folio_plate.reason(sel,en)+t('。仅供复核。','. For review only.'))
    if not a['routing']:risks.append(t('未启用管网演算，未评估溢流。','Routing disabled. Flooding not assessed.'))
    if a['flooded']:risks.append(t('A 仍有节点溢流，请查全程报告。','Nodes flood in A. Review full report.'))
    if a['unconverged_pct']:risks.append(t('A 有未收敛步。','A has unconverged steps.'))
    if not g['line']:risks.append(t('未核实进水线路。','Inlet path unverified.'))
    elif g['line']['rise_m']>0 or g['line']['excluded']:risks.append(t('探查线有回升或经过禁改区。','Probe rises or crosses an exclusion.'))
    return dict(ground=ground,terrain=bool(g.get('relief')),probe=bool(g.get('line')),zone=g['zone'],option=sel['option'],
                index=a['index']+1,alternate=b['index']+1,key=a['input_sha256'][:16],risks=risks)

def deliver(folder,s,u,ctx,task,packet,p,en,models,verify,app,edit,formats):
    import folio_press
    d=packet['section'];a=d['selected'];b=d['picks'][2]
    found=guide(packet,p.land_info['drawn'],en)
    names=folio_press.write(folder,p)
    zone_folder=folder/'Site';zone_folder.mkdir()
    choice_folder=folder/'Garden';choice_folder.mkdir()
    surface=bool(s.surface and s.line)
    intake=copy.deepcopy(packet['inflow'])
    intake['runs']=[intake['all_runs'][k] for k in (0,intake['selected'],len(intake['all_runs'])-1)]
    s.save(zone_folder,ctx,intake,en,relief=surface,models=models if surface else None)
    u.write(choice_folder,copy.deepcopy(d),models,en)
    sequence=[
       ('01-Existing',task.source,packet['plan']['baseline'],d['site_sha256']),
       ('02-Shortlist',s.text,packet['plan']['design'],d['option_sha256']),
       ('03-Inflow',u.models[4],u.rows[4],d['source']),
       ('04-Choice-A',u.models[a],u.rows[a],u.rows[a]['input_sha256']),
       ('05-Choice-B',u.models[b],u.rows[b],u.rows[b]['input_sha256'])]
    with (folder/'Folio.csv').open('x',encoding='utf-8-sig',newline='')as f:
        writer=csv.writer(f)
        writer.writerow(['model','rain_mm','report_step_s','site_saved_peak_lps','site_runoff_m3','garden_out_m3','share_pct','flooded_nodes','unconverged_pct','input_sha256'])
        for idx,(stem,text,r,h)in enumerate(sequence):
            guard(digest(text)==h,'模型输入已变','INP changed')
            (folder/(stem+'.inp')).write_bytes(text.encode('utf8'))
            row=r if idx!=1 else s.samples[-1]
            writer.writerow([stem+'.inp',r['rain_mm'],d['step_s'],r['peak_lps'],r['volume_m3'] if idx<2 else r['runoff_m3'],
                             *(row.get(k) for k in ['surface_m3','pct','flooded','unconverged_pct']),h])
    guard((zone_folder/'Trial.inp').read_bytes()==(choice_folder/'Models/05.inp').read_bytes() and
          (folder/'04-Choice-A.inp').read_bytes()==(choice_folder/'Section.inp').read_bytes(),
          '全场与构造的副本不一致','Different copies of the selected input')
    if edit:
        import folio_edit,folio_native
        edits=folder/'Edit'
        edits.mkdir()
        folio_edit.write(edits,ctx,s,en)
        if formats:folio_native.write(edits,app,task,ctx,s,formats)
    explain(folder,found,en,surface,edit,formats)
    files={q.relative_to(folder).as_posix():handoff._hash(q)for q in folder.rglob('*')if q.is_file()}
    choice_models.dump(folder/'Folio.json',dict(schema='Flowline.folio/1',language='en'if en else 'zh',source=token(packet,en),
            summary=found,projection=p.land_info,notes=p.notes,packet=packet,files=files))
    verify()
    return len(files)+1

def explain(folder,f,en,surface,edit,formats):
    if en:
        lines=['FLOWLINE   /   ONE GARDEN AT THREE SCALES','','01   Print Folio.pdf at 840 × 594 mm. Open a copy of Folio.psd to edit the labelled layers. The water figures are tied to these inputs, not to subsequent drawing edits.',
               '02   Compare 01 to 04 for the complete design. Compare 03 to 04 to isolate the section. 05 is the alternate B. These file prefixes indicate comparison stages, not grid positions. Blanks in Folio.csv are unavailable, not zero.',
               '03   Site contains the layout DXF for all concepts and the inflow trial. Read the selected option only. Garden contains the A/B section study and all nine model inputs. The 1 m slices illustrate parameters. They do not represent whole parcels.',
               '04   Site and Garden SKP and BLEND files are for review. To change locations, use the original placement workflow. Recompute after edits.',
               '05   Review original terrain, inflow, physical constraints, overflow and the whole storm report. Sampled peaks may miss short events.']
        if not surface:lines.append('No verified site probe. The terrain drawings and ground models are omitted.')
    else:
        lines=['FLOWLINE   /   一座花园，三种尺度','','01   按 840 × 594 mm 打印 Folio.pdf。复制 Folio.psd 再改图，07 Type 组可以改文字。改图不会更新模型和水量。',
               '02   比较 01 和 04 看整套改造。比较 03 和 04 只看构造变化。05 是讨论用的 B 案。文件前缀表示比较顺序，和九格编号分开读。Folio.csv 的空白表示无该项读数。',
               '03   Site 内含多套落位的 DXF 和接水试算。只看图签所选方案图层。Garden 内含构造比选图及九格输入。1 m 见方的示意切片不能代替整座花园。',
               '04   Site 和 Garden 内的 SKP、BLEND 仅供量测。移动位置应回到原落位工程用分块改图，改动后重新模拟。',
               '05   核实原地面、入口、物理边界、溢流与原降雨全程报告。保存峰值可能漏掉短时过程。']
        if not surface:lines.append('尚无完整地形探查线，本套不含地形图或地形核查模型。')
    if edit:
        lines+=['','06   Edit   /   '+', '.join(['Move.psd']+['Choices.'+k for k in formats])]
        if en:
            lines+=['Keep the originals. Duplicate Edit as a whole and keep each JSON with your work copy. In the copy, save a new filename in the same format. Translate only FL_MOVE by whole pixels in Move.psd, or the selected footprint in one native model on XY. Do not scale, rotate or redraw.',
                    'Return to Move Part for the same shortlist and piece. For native edits keep the original 3D link. Import ONE edited copy. Its position is relative to the original shortlist. Routing and soil choices do not travel with it. Check clearances, rerun inflow and regenerate the section.']
        else:
            lines+=['保留原件。整份复制 Edit，在副本目录保留全部 JSON，改图另存同格式新文件。Move.psd 只整像素平移 FL_MOVE，原生场地模型只沿 XY 平移该分块。勿缩放、旋转或重绘。','回到原入选方案的同一分块，原生模型还需保留原三维关联。在「分块改图」读回一种改图副本，偏移以原入选位置为准。回传只带位置，需复核净距，再做接水、构造试算。']
    (folder/'Readme.txt').write_text('\n'.join(lines+['',*f['risks'],'',f['key']]),'utf-8-sig')

def handle(s,u,ctx,task,app,a,choose,doc,en):
    lang=a.get('sheetLanguage')
    guard(lang in ['zh','en'],'请选择图纸语言','Choose the sheet language')
    ui_en=en
    en=lang=='en'
    rev=u.rev
    def result():
        guard(task.shift is ctx and ctx.study is s and s.sections is u and rev==u.rev and ctx.doc is task.proof and task.source==ctx.source,
              '图纸来源已变，请重新预览','Source changed. Preview again.')
        s.validate(app,task,ctx)
        return folio_data.make(s,u,ctx,doc)
    packet=result()
    key=token(packet,en)
    p=folio_plate.draw(packet,en)
    if a['action']=='sectionFolio':
        return dict(image=move_service.contents(p),key=key,lang=lang,info=dict(guide(packet,p.land_info['drawn'],ui_en),bound=move_service.ops(app,task)))
    guard(a['action']=='sectionIssue' and key==a.get('preview'),'预览与当前选择不符，请先重新出图','Review the current drawing before saving')
    resources={k:getattr(app,'_'+('blender'if k=='blend'else 'skp'))for k in ('skp','blend')if a.get(k)is True}
    guard(set(resources)<=set(s.formats) and all(resources.values()),'三维软件连接已变','Verify the design application paths')
    edit=a.get('edit')is True
    def editable():
        return [k for k in resources if edit and '.'+k in move_service.ops(app,task)]
    formats=editable()
    guard(not edit or a.get('editModels')==formats,'可改图的模型已变，请重新预览','Linked models changed. Preview again.')
    parent=choose()
    if not parent:return None
    def check():
        guard(formats==editable() and key==token(result(),en),'预览和当前数据不符，请重新出图','Inputs changed. Preview again.')
    check()
    out={}
    def build(root):out['count']=deliver(root,s,u,ctx,task,packet,p,en,resources,check,app,edit,formats)
    folder=move_service.new_folder(parent,'Folio',build)
    app._concept_output=folder
    return dict(folder=folder.name,key=key,count=out['count'])
