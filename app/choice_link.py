"""Desktop-only bridge. The caller supplies the same local folder chooser as Handoff."""
import os
from plan_session import Search,Cancelled,portable,guard,digest,sd,opt_spatial
from choice_save import export

def dispatch(app,engine,expected,a,choose,home=None):
    op=a['op']
    text=a.get('text')
    if op=='inspect':
        portable(text)
        meta=sd.inspect(text)
        shapes,areas,scale=opt_spatial._inp(text)
        guard(shapes and sum(map(len,shapes.values()))<=120000,
              '请导入含分区边界的场地，最多 12 万个顶点','Use catchment boundaries up to 120,000 vertices')
        import lid_variant
        rg_error=''
        try:rg=lid_variant.inspect(text)
        except ValueError as exc:rg=None;rg_error=str(exc)[:300]
        import scenario,hydraulic_qa
        model=scenario._sections(text)
        try:
            used={r[1].casefold() for r in model['SUBCATCHMENTS']}
            steps=[hydraulic_qa._interval(r[2]) for r in model['RAINGAGES'] if r[0].casefold() in used]
            report=next((r[1] for r in model['OPTIONS'] if r[0].upper()=='REPORT_STEP'),'00:15:00')
            a,b,c=(int(v) for v in report.split(':'))
            daily=max(steps)>=86400
            coarse=3600*a+60*b+c>min(steps)
        except (KeyError,ValueError,IndexError,TypeError):daily=coarse=False
        profile=None;reason=''
        import storm_events,hour_set
        grid=hour_set.events(text) if hour_set.metadata(text) else None
        try:profile=storm_events.inspect(text)
        except ValueError as exc:reason=str(exc)[:550]
        return dict(rain=profile,rain_error=reason,grid=grid,capacity=meta,rings=shapes,map_scale=scale,rg=rg,rg_error=rg_error,daily=daily,coarse=coarse)
    if op=='stormCSV':
        import storm_events,handoff
        from pathlib import Path
        source=app._ask('csv','Flowline')
        if not source:return None
        f=Path(source)
        guard(f.is_file() and not handoff._linked(f.lstat()) and f.stat().st_size<=512*1024,
              '请选择不超过 512 KB 的本地 CSV 文件','Choose a local CSV up to 512 KB')
        profile=storm_events.inspect(text)
        encodings=('utf-8-sig','gb18030') if 'site_window' in profile else ('utf-8-sig',)
        data=f.read_bytes()
        for encoding in encodings:
            try:raw=data.decode(encoding);break
            except UnicodeError:continue
        else:raise ValueError('请用 UTF-8 编码保存 CSV / Save the CSV as UTF-8')
        values=storm_events.parse_csv(raw,profile)
        return dict(name=f.stem[:45],values=values)
    if op=='run':
        guard(app._lock.acquire(False),'已有计算在运行','Another run is active')
        try:
            task=Search(engine,expected,app._wd)
            app._concept=task
            app._focus_job=app._focus_done=None
            app._concept_output=None
            app._choice_binding=None
            app._placement_pages=None
            try:
                response=task.run(text,a['budget'],protected=a.get('protected',[]),caps=a.get('caps',{}),
                          kinds=a.get('kinds',['deseal','rg']),trials=a.get('trials',8),
                          setback=a.get('setback',1.),avoid=a.get('avoid',[]),goal=a.get('goal',{}),sweep=a.get('sweep'),min_piece=a.get('minPiece',0))
                import site_origin
                relief=site_origin.ground(app,task,response)
                if relief:response['ground']=relief
                return response
            except Cancelled:
                task.progress=dict(stage='cancelled',done=0,total=0)
                return dict(cancelled=True)
            except Exception:
                task.progress=dict(stage='failed',done=0,total=0)
                raise
        finally:app._lock.release()
    task=getattr(app,'_concept',None)
    if op=='progress':return task.progress if task else dict(stage='ready',done=0,total=0)
    if op=='cancel':
        if task and task.progress['stage'] not in ('complete','failed'):task.cancel()
        return True
    guard(task and a.get('ticket')==task.ticket and text==task.source,'请重新生成方案','Run the search again')
    if op in ('recover','draft'):
        option=task.recover(text,task.ticket,a['id'])
        # Detach the absolute save target only upon explicit adoption of an editable copy.
        if op=='draft':
            app._model=None
            app._enc='utf-8'
        return dict(text=option,name='Option-'+a['id'][:8]+'.inp')
    if op in ('recoverIntake','draftIntake'):
        import intake_service
        guard(app._lock.acquire(False),'请稍候','Please wait')
        try:return intake_service.restore(app,task,a)
        finally:app._lock.release()
    if op=='intakeStop':
        import intake_service
        return intake_service.stop(task,a)
    if op in ('intake','moveOpen','moveClose','moveTemplate','moveRead','moveCheck','moveSheet','moveSave'):
        import move_service
        guard(app._lock.acquire(False),'请等待当前操作完成','Please wait for the current job')
        try:
            guard(task is app._concept,'请重新选案','Run the search again')
            return move_service.handle(app,task,a,choose,home)
        finally:app._lock.release()
    if op=='stormBoard':
        import folio_storm
        guard(app._lock.acquire(False),'请等待当前计算结束','Please wait for the current job')
        try:
            guard(task is app._concept,'请重新生成方案','Run the search again')
            return folio_storm.preview(task,a.get('lang','zh'))
        finally:app._lock.release()
    if op=='groundPage':
        import choice_ground
        guard(app._lock.acquire(False),'请稍候再查看','Please try again after the current job')
        try:
            task.recover(text,task.ticket,a['id'])
            guard(task is app._concept,'请重新选案','Run the search again')
            return choice_ground.preview(task,a['id'],a.get('lang','zh'))
        finally:app._lock.release()
    if op in ('modelInfo','models','readModel','resumeModel','detailPage'):
        import choice_models
        guard(app._lock.acquire(False),'请先完成当前任务','Another job is running')
        try:
            guard(task==app._concept and not task.proof['volume_only'],'请使用短历时基准工程','Use a subdaily reference model')
            return choice_models.execute(app,task,a,choose,home)
        finally:app._lock.release()
    if op=='save':
        guard(app._lock.acquire(False),'请先完成当前任务','Another job is running')
        try:
            guard(task==app._concept,'请重新生成方案','Run the search again')
            parent=choose()
            if not parent:return None
            if task.proof.get('storms') and not task.proof['options']:
                import storm_archive
                result=storm_archive.diagnostic(task,text,parent,a.get('lang'),a.get('psd') is True)
            else:
                result=export(task,text,task.ticket,parent,a.get('lang'),a.get('psd') is True,with_storms=True)
            app._concept_output=result
            return dict(folder=result.name,count=sum(1 for p in result.rglob('*') if p.is_file()),
                        overview=(result/'StormChecks/Overview.pdf').is_file(),
                        terrain=len(list((result/'Terrain').glob('Ground-*.png'))),checked=(result/'Ground.json').is_file())
        finally:app._lock.release()
    if op=='reveal' and app._concept_output:
        out=app._concept_output
        guard(out.is_dir() and not out.is_symlink(),'未找到保存位置','Output folder unavailable')
        os.startfile(str(out))
        return True
    guard(False,'操作无效','Invalid operation')
