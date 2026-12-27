"""Local concept set. The design engine validates every INP against its trial digest."""
from pathlib import Path
import copy,json,csv,hashlib,tempfile,secrets,math
from handoff import _linked,_hash
from pair_export import cell
from choice_plate import overview
from sheet import pdf_book
from plan_session import digest,guard

def export(search,current,ticket,parent,lang='zh',layers=False,with_storms=False):
    proof=copy.deepcopy(search.proof)
    guard(proof and proof['ticket']==ticket==search.ticket and proof['source_sha256']==digest(current) and proof['options'],
          '工程已改变，或没有可保存的候选方案','The project changed or the shortlist is empty')
    parent=Path(parent)
    guard(parent.is_dir() and not _linked(parent.lstat()),'请选择本地文件夹','Choose a local folder')
    label='Flowline_Designs_'+secrets.token_hex(6)
    with tempfile.TemporaryDirectory(dir=parent,prefix='Flowline_Draft_') as tmp:
        stage=Path(tmp)/label
        stage.mkdir()
        (stage/'00-Reference.inp').write_bytes(current.encode('utf8'))
        proof.pop('ticket')
        names={}
        with (stage/'Measures.csv').open('x',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            w.writerow(['file','selection','measure','catchment','area_m2','impervious_before_pct','impervious_after_pct',
                        'new_RG_units','new_RG_unit_area_m2','new_RG_from_impervious_pct','system_peak_repeated','flow_unit','system_surface_rpt_m3_repeated'])
            for j,record in enumerate(proof['options'],1):
                score=record['score']
                plan=score['plan']
                text=search.recover(current,ticket,score['id'])
                name='%02d-%s.inp'%(j,record['role'])
                names[name]=score['id']
                (stage/name).write_bytes(text.encode('utf8'))
                assert _hash(stage/name)==score['input_sha256']
                for z in plan['rows']:
                    w.writerow([name,record['role'],z.get('method',plan['kind']),cell(z['id']),z['area_m2'],z['before'],z['after'],
                                z.get('units',''),z.get('unit_area_m2',''),z.get('from_imperv_pct',''),
                                '' if proof.get('volume_only') else score['design']['peak'],score['design']['flow'],score['design']['volume_m3']])
        page=overview(proof,lang)
        (stage/'Choices.svg').write_text(page.svg(),'utf8')
        with page.pixels(150) as img:img.save(stage/'Choices.png',dpi=(150,150))
        pdf_book(stage/'Choices.pdf',[page])
        if layers:
            from native_psd import save_editable_psd
            proof['text_layers']=save_editable_psd(stage/'Choices.psd',page,150)
        from choice_plan import write
        write(stage,proof)
        if getattr(search,'ground_source',None):
            import choice_ground
            choice_ground.write(search,proof,stage,lang,layers)
        proof['files']={f.name:_hash(f) for f in sorted(stage.iterdir()) if f.is_file()}
        proof['proposals']=names
        (stage/'Choices.json').write_text(json.dumps(proof,ensure_ascii=False,allow_nan=False,indent=2),'utf8')
        if with_storms and proof.get('storms'):
            import storm_archive
            storm_archive.write(search,current,stage,lang,layers)
        final=parent/label
        guard(not final.exists() and not final.is_symlink(),'目标位置已经存在','Destination already exists')
        stage.rename(final)
    return final
