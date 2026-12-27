"""Write a fresh design folder. Export only model coordinates, never invent a CRS."""
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
import shutil,datetime,math,csv,json,os
from atlas import centre,BLUE,rgb,fmt
from sheet import pdf_book
import skp

def safe(x):
    if isinstance(x,str) and x.startswith(('=','+','-','@','\t','\r')):return "'"+x
    return x
def dxf(a,path):
    layers={'SUBCATCH':3,'LINK':5,'NODE':4,'OUTFALL':1,'LABEL':7,'OUTLET':8}
    out=[]
    def emit(*args):out.extend(str(v) for v in args)
    emit(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1009',0,'ENDSEC',0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,len(layers))
    for k,v in layers.items():emit(0,'LAYER',2,k,70,0,62,v,6,'CONTINUOUS')
    emit(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')
    bounds=list(a.xy.values())+[xy for poly in a.poly.values() for xy in poly]
    size=max(max(q)-min(q) for q in zip(*bounds))/350 if bounds else 1;size=max(.001,size)
    def text(p,name):
        if not p:return
        emit(0,'TEXT',8,'LABEL',10,p[0]+size*.6,20,p[1]+size*.6,30,0,40,size,1,name)
    def poly(pts,layer,closed):
        if len(pts)<2:return
        emit(0,'POLYLINE',8,layer,66,1,10,0,20,0,30,0,70,int(closed))
        for x,y in pts:emit(0,'VERTEX',8,layer,10,x,20,y,30,0)
        emit(0,'SEQEND',8,layer)
    for k,points in a.poly.items():
        poly(points,'SUBCATCH',True);mid=centre(points);text(mid,k)
        if k in a.sub:
            dest=a.sub[k][2];endpoint=a.xy.get(dest) or centre(a.poly.get(dest,[]))
            if endpoint and mid:poly([mid,endpoint],'OUTLET',False)
    for k,points in a.pipes.items():
        poly(points,'LINK',False)
        p,q=points[0],points[1];text(((p[0]+q[0])/2,(p[1]+q[1])/2),k)
    for k,(x,y) in a.xy.items():
        emit(0,'CIRCLE',8,'OUTFALL' if a.nodes.get(k)=='OUTFALLS' else 'NODE',10,x,20,y,30,0,40,size*.55);text((x,y),k)
    emit(0,'ENDSEC',0,'EOF')
    encode=lambda s:''.join(c if ord(c)<128 else '\\U+'+format(ord(c),'04X') for c in s)
    path.write_text(encode('\n'.join(out)+'\n'),encoding='ascii')

def gis(a,folder):
    import shapefile
    folder.mkdir(exist_ok=True)
    types={'Catchments':(shapefile.POLYGON,a.poly),'Links':(shapefile.POLYLINE,a.pipes),'Nodes':(shapefile.POINT,a.xy)}
    vals={k[:2]:values for k,_,_,_,values,*_ in a.themes}
    for name,(s,items) in types.items():
        if not items:continue
        p=folder/name
        with shapefile.Writer(str(p),shapeType=s,encoding='utf-8') as w:
            w.field('SWMM_ID','C',size=100);w.field('TYPE','C',size=25);w.field('UNIT','C',size=16);w.field('PEAK','F',size=20,decimal=6)
            if name=='Catchments':
                w.field('AREA','F',size=22,decimal=8);w.field('IMP_PCT','F',size=14,decimal=5);w.field('SLOPE_PCT','F',size=16,decimal=6);w.field('OUT_ID','C',size=100)
            if name=='Links':
                w.field('FROM_ID','C',size=100);w.field('TO_ID','C',size=100)
            for k,pts in items.items():
                if name=='Catchments':
                    if len(pts)<3:continue
                    signed=sum(x*v-y*u for (x,y),(u,v) in zip(pts,pts[1:]+pts[:1]))
                    w.poly([pts[::-1] if signed>0 else pts])
                    w.record(k,'SUBCATCH',a.flow,vals.get('04',{}).get(k),a.area.get(k),a.imp.get(k),a.slope.get(k),a.sub[k][2] if k in a.sub else '')
                elif name=='Nodes':
                    w.point(*pts);w.record(k,a.nodes.get(k,''),a.flow,vals.get('05',{}).get(k))
                else:
                    w.line([pts]);kind,row=a.links[k];w.record(k,kind,'%',vals.get('06',{}).get(k),row[1],row[2])
        p.with_suffix('.cpg').write_text('UTF-8',encoding='ascii')
    (folder/'Fields.txt').write_text('XY = '+a.mapunit+' (project coordinates, no CRS inferred)\nCatchments.PEAK = runoff ('+a.flow+'); AREA = '+a.areas+'\nNodes.PEAK = flooding ('+a.flow+')\nLinks.PEAK = conduit wetted area / full area (%)\nPeaks use saved report periods. Null means unavailable.\n',encoding='utf8')

def sketch(a,path,dll):
    theme=next((x for x in a.themes if x[0]=='04-Runoff'),a.themes[1])
    key,title,label,unit,vals,kind,pal=theme
    mx=max([0]+[v for v in vals.values() if v is not None]) or 1
    if a.mapunit not in ('FEET','METERS'):raise ValueError('请设定地图单位 METERS 或 FEET / Specify MAP units')
    factor=.3048 if a.mapunit=='FEET' else 1
    zones=[]
    for k,pts in a.poly.items():
        poly=[]
        for p in pts:
            if not poly or math.dist(p,poly[-1])*factor>.0001:poly.append(p)
        if len(poly)>1 and math.dist(poly[0],poly[-1])*factor<.0001:poly.pop()
        if len(poly)<3:continue
        v=vals.get(k)
        cc=pal[max(0,min(5,int(6*(v or 0)/mx)))] if v is not None else '#dde3e6'
        zones.append(dict(name=f'{k} | {label} {fmt(v,4)} {unit}',vertices=[[x*factor,y*factor,0] for x,y in poly],faces=[list(range(len(poly)))],rgb=rgb(cc)))
    if not zones:raise ValueError('无可用分区边界 / No polygons for SketchUp')
    with TemporaryDirectory(prefix='skp-') as wd:
        inp=Path(wd)/'zones.json';inp.write_text(json.dumps(dict(zones=zones)),encoding='utf8')
        skp.convert(inp,path,'create',dll)
def save(a,folder,config,dll=None,progress=None,review_pending=None):
    selected=set(config['formats']);ids=set(config['pages'])
    dpi=int(config.get('dpi',150))
    if dpi not in (150,200,300):raise ValueError('DPI')
    names=[item['id'] for item in a.names() if item['id'] in ids]
    if not names:raise ValueError('请选择图纸 / Select a sheet')
    pages=[];files=[];errors=[];text_layers={}
    if '09-Landscape' in names and a.opt.get('profile'):
        import profile_path
        route=profile_path.info(a)
        if not route or 'error' in route:raise ValueError((route or {}).get('error') or 'Invalid profile')
    def attempt(p,fn):
        try:
            if progress:progress(p)
            fn();files.append(p)
        except Exception as e:errors.append(p+' • '+str(e))
    for name in names:
        pg=a.page(name);pages.append(pg)
        if 'svg' in selected:attempt(name+'.svg',lambda:(folder/(name+'.svg')).write_text(pg.svg(),'utf8'))
        if 'png' in selected:attempt(name+'.png',lambda:pg.pixels(dpi).save(folder/(name+'.png'),dpi=(dpi,dpi)))
        if 'psd' in selected:
            def psd():
                if 'native' in selected:
                    from native_psd import save_editable_psd
                    text_layers[name]=save_editable_psd(folder/(name+'.psd'),pg,dpi)
                else:pg.psd(folder/(name+'.psd'),dpi)
            attempt(name+'.psd',psd)
            if 'type' in selected and name+'.psd' in files:
                import type_bridge
                def script():
                    scripts=folder/'Photoshop'
                    scripts.mkdir(exist_ok=True)
                    (scripts/(name+'.jsx')).write_text(type_bridge.build(pg,name+'.psd',dpi),encoding='utf-8-sig')
                attempt('Photoshop/'+name+'.jsx',script)
    if 'pdf' in selected:attempt('Flowline-A3.pdf',lambda:pdf_book(folder/'Flowline-A3.pdf',pages))
    if 'dxf' in selected:attempt('Network.dxf',lambda:dxf(a,folder/'Network.dxf'))
    if 'shp' in selected:attempt('GIS',lambda:gis(a,folder/'GIS'))
    if 'skp' in selected:attempt('Catchments.skp',lambda:sketch(a,folder/'Catchments.skp',dll))
    with (folder/'Data.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['sheet','kind','id','variable','unit','value'])
        for key,title,label,u,data,kind,pal in a.themes:
            for obj,v in data.items():w.writerow([key,kind,safe(obj),label,u,v])
    files.append('Data.csv')
    if a.out:
        with (folder/'System.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);d=a.out.meta;start=datetime.datetime.fromisoformat(d['start'])
            w.writerow(['model_time','rain_'+('mm_h' if a.si else 'in_h'),'runoff_'+a.flow,'outflow_'+a.flow,'flooding_'+a.flow])
            outflow=a.out.series('sys','System',11) if a.has_outfall else [None]*len(a.hydro)
            flooded=a.out.series('sys','System',10) if a.routing and a.nodes else [None]*len(a.hydro)
            for i,values in enumerate(zip(a.rain,a.hydro,outflow,flooded)):
                w.writerow([(start+datetime.timedelta(seconds=i*d['step'])).isoformat(),*values])
        files.append('System.csv')
    if a.event and '11-Event' in names:
        import eventboard
        files.extend(eventboard.save(a,folder))
    if a.garden and any(k in a.garden['sheets'] for k in names):
        import gardenboard
        files.extend(gardenboard.save(a,folder,names))
    if a.daily and '10-Rainfall' in names:
        with (folder/'Daily2025.csv').open('w',encoding='utf-8-sig',newline='') as f:
            w=csv.writer(f);w.writerow(['date','precip_mm','usage'])
            for day,rain_mm in a.daily:w.writerow([day.isoformat(),rain_mm,'Water budget screening only'])
        files.append('Daily2025.csv')
    if a.compare and '08-Comparison' in names:
        import paired_sheet
        paired_sheet.save(a.compare,folder)
        files.extend(['Comparison.csv','Comparison.json'])
    log=dict(project=a.name,scenario=a.note,source=a.key,units=a.flow,xy=a.mapunit,engine='5.1.010',periods=a.out.meta['n'] if a.out else None,continuity_pct=a.errors,generated=datetime.datetime.now().isoformat(timespec='seconds'),files=files,errors=errors,editable_text_layers=text_layers,notes=['XY is local, no coordinate system assigned. DXF R12 numeric units = '+a.mapunit+'.','SKP is a flat grouped overlay at Z=0. Runoff peaks if available, otherwise impervious cover.','Native type for the separate text group. Map marks are raster. See editable_text_layers.' if text_layers else 'PSD text is on raster layers. SVG and PDF contain vector text.'])
    if '09-Landscape' in names:
        import profile_path
        profile=getattr(pages[names.index('09-Landscape')],'review_profile',None)
        if profile:
            unit=profile['unit']
            with (folder/'Profile.csv').open('w',encoding='utf-8-sig',newline='') as f:
                writer=csv.writer(f)
                writer.writerow(['node','distance_'+unit,'invert_'+unit,'rim_'+unit,'head_'+unit,'time_peak_system_runoff','downstream_conduit','length_'+unit])
                for point in profile['points']:
                    writer.writerow([safe(point['id']),point['distance'],point['invert'],point['rim'],point['head'],profile['time'],safe(point['pipe'] or ''),point['length']])
            files.append('Profile.csv')
            log['profile']=profile_path.info(a)
    if a.daily is not None:
        log['rain_source']=[v.lstrip('; ') for v in a.source.splitlines() if v.startswith(('; Source:','; Requested WGS84'))]
        log['notes'].append('Daily screening model with a uniform distribution over 24 h. Do not infer design peaks or recurrence intervals.')
    if a.hourly:
        log['rain_source']=[v.lstrip('; ') for v in a.source.splitlines()[:8] if v.startswith(';')]
        log['notes'].append('Hourly reanalysis estimates. Model inputs can be edited after the original scenario was created. No return period assigned.')
    if 'RainGardens.csv' in files:
        rg=a.garden
        log['gardens']=dict(sheets={k:v for k,v in rg['sheets'].items() if k in names},report=rg['report_status'],issues=rg['issues'])
        log['notes'].append('Rain garden depth uses the LID footprint. Volumes depend on the precision of the status report. Section and planting are schematic.')
    if 'html' in selected:
        try:
            import reviewbook
            if progress:progress('离线审图 / Offline viewer')
            core=reviewbook.a3_payload(a,names,pages)
            if review_pending is not None:
                review_pending.append(core)
            else:
                log['review']=reviewbook.render(a,folder,core,files)
                files.append(reviewbook.NAME)
        except Exception as ex:errors.append('Review.html · '+str(ex))
    (folder/'Manifest.json').write_text(json.dumps(log,indent=2,ensure_ascii=False),'utf8')
    return dict(folder=str(folder),files=files,errors=errors)

