"""A working courtyard kept apart from the active project, its output and undo stack."""
from pathlib import Path
import base64,hashlib,json,math,os,shutil,threading,tempfile,secrets
import webview
import yard_solver

FIELDS=('minutes','area','capture','x','y')
CHOICES=((15,30,60,120),(10,20,40,60,80),(0,25,50,75,100))
CORE=('current.inp','design.inp','current.out','design.out','current.rpt','design.rpt','Yard.csv','Summary.json')

def checksum(p):
    with Path(p).open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def valid(v,message):
    if not v:raise ValueError(message)
def inputs(args):
    valid(isinstance(args,dict),'请核对院子参数 / Invalid courtyard inputs')
    values=[args.get(k)for k in FIELDS]
    for v,choices in zip(values[:3],CHOICES):
        valid(type(v) is int and v in choices,'请使用列出的雨时、面积和接入比例 / Select listed storm, area and capture values')
    t,a,c,x,y=values
    valid(all(type(v) in (float,int) and -1000<v<1000 and math.isfinite(v) for v in (x,y))
          and x>=5 and x+a/10<=25+1e-8 and 0<=y<=10,
          '保留西侧绿地，矩形须完全落在铺装内 / Keep the garden inside the paved area')
    return dict(minutes=t,area=a,capture=c,x=float(x),y=float(y))

def notebook(v,d,en,native):
    t,a,c,x,y=(v[k] for k in FIELDS)
    rc,rd=d['current'],d['design']
    lang='en' if en else 'zh'
    pos=f'X {x:.3f} m · Y {y:.3f} m'
    edits=('''In Blender or SketchUp open a copy. Select only SWMM_YARD, keep the name and move it horizontally within the paving. You may resize east–west to 1, 2, 4, 6 or 8 m while keeping north–south at 10 m. Keep the axes, ground, boundaries and single rectangle. Save a new native file and read the rectangle from the courtyard exercise. A changed area needs a fresh run. The generated 3D overlay is raised for editing, not a design level.
''' if en else '''在 Blender 或 SketchUp 另存副本。选择 SWMM_YARD，仅在铺装上水平移动。也可以将东西宽度调整为 1、2、4、6 或 8 m，南北方向仍保持 10 m。保留名称、矩形单面和地表，不旋转。另存新文件，回到学习中心的院子实算读回该轮廓。改宽后请重新实算。三维模型里的轮廓为方便选取而抬高，不代表设计标高。
''') if native else ''
    edits+=("""For Photoshop, edit a copy of Yard-Edit.psd. Move only the visible SWMM_YARD pixel layer or transform its width to 64, 128, 256, 384 or 512 px. Height stays 640 px. Keep the background, layer names and original 8-bit RGB canvas intact. This grid is 64 px/m, so a return may round the position by up to 8 mm per axis. If present, Yard.psd is the A3 presentation sheet. Its layers cannot be read back.
""" if en else """在 Photoshop 里另存 Yard-Edit.psd 的副本。只移动可见的 SWMM_YARD 像素层，或用自由变换将宽度改为 64、128、256、384 或 512 px，高度保持 640 px。保留底图、图层名称和原 RGB 8 位画布。图上每米 64 像素，未修改就读回时每轴坐标可能受取整影响，最大约 8 毫米。若另附 Yard.psd，它是 A3 排版图，不能回读。
""")
    report=f"current   {rc['peak_lps']:.4f} L/s    {rc['volume_m3']:.4f} m³\ndesign    {rd['peak_lps']:.4f} L/s    {rd['volume_m3']:.4f} m³"
    if en:
        return f"""FLOWLINE    /    Courtyard exercise    ·    SWMM 5.1.010

A fictional 25 × 20 m courtyard, falling south at 1%. West strip 100 m² retained. Garden area {a} m², southwest corner {pos} in local coordinates. Remaining pavement {400-a} m². {c}% of its runoff is routed to the garden. A uniform 30 mm storm lasts {t} min, with 4 h for recession.

{report}

Open current.inp and design.inp separately. The INP describes one hydraulic catchment. Layout.json stores the rectangle separately. Moving the garden without changing area or capture does not change this calculation. Open Yard.csv to read the saved flows and Summary.json for assumptions and the water balance. Peak flow is the maximum saved outfall flow at {d['step_s']} s intervals. Volumes integrate those samples and the initial zero flow.

{edits}This exercise has an independent free outfall. It does not model street flooding, a sewer network, construction levels or compliance. Check the end state. Water still held in the garden is not guaranteed retention. Preserve the original results. An edited input or diagram needs its own verification.
"""
    return f"""FLOWLINE    /    院子实算    ·    SWMM 5.1.010

虚构 25 × 20 m 院子，坡度 1%，向南。保留西侧 100 m² 绿地。花园占地 {a} m²，西南角在场地局部坐标 {pos}。余下 {400-a} m² 硬地，其地表径流的 {c}% 接入花园。30 mm 合成等强雨，历时 {t} 分钟，雨后继续模拟 4 小时。

{report}

分别打开现状 current.inp 和方案 design.inp。INP 只有一个汇水分区，平面轮廓单独记录在 Layout.json。面积和接入比例不变时，在区内平移不改变计算参数。Yard.csv 可查保存时刻的流量，Summary.json 可查假设和水量平衡。峰值取间隔 {d['step_s']} 秒的排口最大保存值，体积从初始零流量起按相邻时刻梯形积分。

{edits}独立自由排口，没有模拟管网、路面积水或施工高程，不能判定是否达标。留意雨后仍未排空的部分，花园中的末存水并不等于永久消纳量。请保留原件，改过输入或图纸后另行复核。
"""

class Session:
    def __init__(self):
        self.lock=threading.Lock()
        self.runs={}
        self.last=None
    def solve(self,work,engine,arg):
        v=inputs(arg)
        path=Path(tempfile.mkdtemp(dir=work,prefix='yard-'))
        raw=yard_solver.solve(engine,path,v['minutes'],v['area'],v['capture'])
        for field in FIELDS[:3]:
            valid(raw[field]==v[field],'场景不同 / Scenario mismatch')
        files={n:checksum(path/n) for n in CORE}
        proof=secrets.token_hex(16)
        self.runs[proof]=(path,raw,files)
        return {'result':raw,'key':proof}
    def reviewed(self,arg):
        v=inputs(arg)
        key=arg.get('key')
        valid(isinstance(key,str) and key in self.runs and all(self.runs[key][1][k]==v[k] for k in FIELDS[:3]),
              '结果已过期，请按当前条件重新实算 / Results have changed. Run the current settings again.')
        self.directory,study,self.hashes=self.runs[key]
        valid(all(checksum(self.directory/k)==digest for k,digest in self.hashes.items()),
              '练习档案已改变，请重新实算 / Exercise files changed. Run again.')
        return {**study,**v}
    def preview(self,arg):
        import yard_sheet
        data=self.reviewed(arg)
        raw=yard_sheet.overview(data,arg.get('en') is True).svg().encode('utf8')
        return 'data:image/svg+xml;base64,'+base64.b64encode(raw).decode('ascii')

    def export(self,app,arg,choose):
        data=self.reviewed(arg)
        en=arg.get('en') is True
        native=arg.get('native') is True
        with_art=arg.get('art') is True
        skp,blender=app._skp,app._blender
        valid(not native or skp or blender,'需先在场地模型页指定 Blender 或 SketchUp / Locate Blender or SketchUp on the site page first')
        parent=choose()
        if not parent:return None
        valid(Path(parent).is_dir(),'请选择已有目录 / Choose an existing directory')
        staging=Path(tempfile.mkdtemp(dir=app._wd,prefix='exercise-'))
        for name in CORE:
            target=staging/name
            shutil.copyfile(self.directory/name,target)
            valid(checksum(target)==self.hashes[name],'原始记录不匹配 / Source changed')
        if with_art:
            import yard_sheet
            yard_sheet.render(staging,data,en)
            valid(all((staging/('Yard.'+k)).is_file()for k in ('png','pdf','svg','psd')),'图纸未完整生成 / Missing drawing')
        models=[]
        if native:
            import yard_models
            if skp:models.append('Yard.skp')
            if blender:models.append('Yard.blend')
            result=yard_models.create(staging,data,blender,skp)
            valid(all(checksum(staging/f)==result['files'][f]for f in models),'三维文件未完整生成 / Model export incomplete')
        (staging/'README.txt').write_text(notebook(data,data,en,native),'utf-8-sig')
        layout={k:data[k]for k in FIELDS}
        layout.update(schema='Flowline.Yard.1',units='m',source='synthetic',slope_pct=1,planting_m2=100,
                      length=10,width=data['area']/10,engine='5.1.010',native=models,
                      revision=checksum(staging/'design.inp'))
        (staging/'Layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
        import yard_notes,yard_pixels
        yard_notes.write(staging,data,en)
        mask=yard_pixels.write(staging,data,en)
        actual=yard_pixels.read(mask)
        valid(actual['area']==data['area'] and all(abs(actual[k]-data[k])<=.007814 for k in ('x','y')),
              'PSD 位置复核失败 / PSD registration check failed')
        names=list(CORE)+['README.txt','Layout.json','Walkthrough.pdf','Yard-Edit.psd']+models
        if with_art:names+=['Yard.'+k for k in ('svg','png','pdf','psd')]
        if len(self.runs)==3:
            rates=staging/'Rates'
            rates.mkdir()
            lines=['capture_pct,peak_lps,volume_m3,garden_surface_m3,baseline_peak_lps,baseline_volume_m3']
            for directory,study,checks in sorted(self.runs.values(),key=lambda row:row[1]['capture']):
                folder=rates/str(study['capture'])
                folder.mkdir()
                for k in CORE:
                    shutil.copyfile(directory/k,folder/k)
                    valid(checksum(folder/k)==checks[k],'三档数据已变动 / Three-rate exercise changed')
                    names.append((folder/k).relative_to(staging).as_posix())
                d=study['design']
                u=study['current']
                lines.append(','.join(map(str,(study['capture'],d['peak_lps'],d['volume_m3'],d['lid']['surface_m3'],u['peak_lps'],u['volume_m3']))))
            (rates/'Compare.csv').write_text('\n'.join(lines)+'\n','utf-8-sig')
            names.append('Rates/Compare.csv')
        idx={k:checksum(staging/k)for k in names}
        (staging/'Files.sha256').write_text(''.join(h+'  '+k+'\n'for k,h in idx.items()),'utf8')
        out=Path(tempfile.mkdtemp(dir=parent,prefix='Flowline_Yard_'))
        for name in names+['Files.sha256']:
            (out/name).parent.mkdir(exist_ok=True,parents=True)
            with (staging/name).open('rb')as src,(out/name).open('xb')as dst:shutil.copyfileobj(src,dst)
            valid(checksum(out/name)==checksum(staging/name),'请检查磁盘空间 / Check the destination drive')
        self.last=out
        return dict(name=out.name,files=len(names)+1,models=models,art=with_art)
    def handle(self,app,engine,a,choose):
        op=a.get('op')
        if op=='tools':return dict(blender=bool(app._blender),skp=bool(app._skp))
        valid(self.lock.acquire(False),'请等待本轮完成 / The current exercise is busy')
        try:
            if op in ('solve','compare'):
                active=inputs(a)
                old,self.runs=self.runs,{}
                try:
                    if op=='solve':return self.solve(app._wd,engine,a)
                    bundle=[self.solve(app._wd,engine,{**active,'capture':c})for c in (0,50,100)]
                    valid(all(r['result']['current']==bundle[0]['result']['current']for r in bundle),
                          '三次现状不一致 / Baselines differ')
                    return bundle
                except Exception:
                    self.runs=old
                    raise
            if op=='preview':return self.preview(a)
            if op=='save':return self.export(app,a,choose)
            if op=='read':
                import yard_models
                f=app._ask('psd blend skp','Flowline Yard')
                if not f:return None
                if f.suffix.lower()=='.psd':
                    import yard_pixels
                    valid(f.name.lower()!='yard.psd','Yard.psd 是排版图。请另存 Yard-Edit.psd 后读回 / Edit a copy of Yard-Edit.psd, not the presentation sheet')
                    site=yard_pixels.read(f)
                else:
                    site=yard_models.read(f,app._blender,app._skp)
                valid(site['area'] in CHOICES[1],'请保留允许的宽度 / Unsupported width')
                layout=inputs({**a,'area':int(site['area']),'x':site['x'],'y':site['y']})
                return dict(layout,format=f.suffix[1:].lower())
            if op=='reveal':
                valid(self.last and self.last.is_dir() and (self.last/'Files.sha256').is_file(),
                      '练习目录已移动 / The exercise folder has moved')
                os.startfile(str(self.last))
                return True
            raise ValueError('未知练习操作 / Unknown exercise action')
        finally:self.lock.release()
