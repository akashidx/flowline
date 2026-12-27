"""A single, offline proof of the selected plates. No INP, arbitrary relative files or service URLs."""
import base64, datetime as dt, hashlib, json, math, re
from io import BytesIO
from pathlib import Path
from sheet import Sheet

NAME='Review.html'
BASE=Path(__file__).parent/'ui'
TITLES={
   '01':['汇水分区与排水组织','Catchments & drainage'],
   '02':['不透水面与设施','Impervious cover & LID'],
   '03':['地表坡度及流向','Slope & routing'],
   '04':['汇水区径流峰值','Peak runoff'],
   '05':['节点溢流峰值','Node flooding'],
   '06':['管道充满度','Conduit fullness'],
   '07':['降雨与径流过程','Storm response'],
   '08':['方案比选','Design comparison'],
   '09':['场地水文总图','Site water atlas'],
   '10':['逐日降水历','Daily rainfall calendar'],
   '11':['小时降雨与响应','Hourly rainfall & response'],
   '12':['雨水花园','Rain garden']
}
TABLE={
   '01':['汇水面积','Catchment area'],'02':['不透水率','Impervious cover'],'03':['分区坡度','Slope'],
   '04':['径流峰值','Peak runoff'],'05':['溢流峰值','Peak flooding'],'06':['充满度','Fullness']
}

def b64(data):return base64.b64encode(data).decode('ascii')
def figure(s):
    return 'data:image/svg+xml;base64,'+b64(s.svg().encode('utf8'))
def web_picture(buf):
    from PIL import Image
    with Image.open(BytesIO(buf)) as im:
        im.thumbnail((2600,3260),Image.Resampling.LANCZOS)
        new=BytesIO()
        im.convert('RGB').save(new,format='WEBP',quality=94,method=4)
    return 'data:image/webp;base64,'+b64(new.getvalue())
def safejson(d):
    raw=json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(',',':'))
    for c in '<>&\u2028\u2029':
        raw=raw.replace(c,'\\u%04x'%ord(c))
    return raw
def allowed(folder,files):
    def test(name):
        if name not in files:return False
        if not re.fullmatch(r'(?:Design/)?[A-Za-z0-9_-]+\.[a-zA-Z0-9]+',name):return False
        path=folder/name
        return path.is_file() and path.resolve().is_relative_to(folder.resolve())
    return test
def map_records(a,names):
    sources={key:(TABLE[key[:2]],unit,values,kind) for key,_,_,unit,values,kind,_ in a.themes if key in names}
    if not sources:return {},{}
    project=a.plotbox(Sheet(''))
    geometry={};tables={}
    for key,(metric,unit,values,kind) in sources.items():
        if kind not in geometry:
            coords={}
            if project:
                objects=a.poly if kind=='sub' else a.pipes if kind=='link' else a.xy
                for oid,points in objects.items():
                    if kind=='node':points=[points]
                    if len(points)<{'sub':3,'node':1,'link':2}[kind]:continue
                    coords[oid]=[[round(x,3),round(y,3)] for x,y in map(project,points)]
            geometry[kind]=coords
        rows=[[oid,v if v is not None and math.isfinite(v) else None] for oid,v in values.items()]
        tables[key]=dict(metric=metric,unit=unit,kind=kind,rows=rows)
    return geometry,tables

def response(a,names):
    if not a.hydro or not set(names).intersection({'07-Hydrograph','08-Comparison','11-Event'}):return None
    paired='08-Comparison' in names and a.compare and a.compare.get('ok')
    curves={'design':a.hydro}
    if paired:
        base=a.compare['baseline']['curves']['runoff']
        if len(base)==len(a.hydro):curves['base']=base
    if ('07-Hydrograph' in names or '11-Event' in names) and a.has_outfall:
        out=a.out.series('sys','System',11)
        if len(out)==len(a.hydro) and any(v is not None and math.isfinite(v) for v in out):curves['outfall']=out
    n=len(a.hydro)
    # Preserve the sample index, the first/last reading and both local extrema of each trace.
    # Long traces are overviewed; no interpolated value is offered as a solver result.
    step=max(1,math.ceil(n/2400)) if n>24000 else 1
    take={0,n-1}
    if step==1:take.update(range(n))
    else:
        for start in range(0,n,step):
            end=min(start+step,n)
            take.update([start,end-1])
            for values in curves.values():
                valid=[i for i in range(start,end) if values[i] is not None and math.isfinite(values[i])]
                if len(valid)<end-start:
                    invalid=next(i for i in range(start,end) if values[i] is None or not math.isfinite(values[i]))
                    take.add(invalid)
                if valid:take.update([min(valid,key=values.__getitem__),max(valid,key=values.__getitem__)])
    ix=sorted(take)
    values={k:[v[i] if v[i] is not None and math.isfinite(v[i]) else None for i in ix] for k,v in curves.items()}
    return dict(n=n,indices=ix,flow=a.flow,start=a.out.meta['start'],step=a.out.meta['step'],values=values)

def a3_payload(a,names,pages):
    import briefing
    geometry,tables=map_records(a,names)
    cards=[]
    for i,(key,page) in enumerate(zip(names,pages)):
        code=key[:2]
        if code not in TITLES or not re.fullmatch(r'[0-9]{2}-[A-Za-z0-9_-]+',key):raise ValueError('Unknown sheet')
        title=TITLES[code]
        if code=='12':
            title=[s+' · '+a.garden['sheets'][key] for s in title]
        card=dict(key=key,no=code,title=title,src=figure(page),page=i+1,**briefing.describe(a,key))
        if hasattr(page,'review_areas') and code in ('08','09'):
            layout=code+'-sub'
            geometry[layout]={k:[[round(x,3),round(y,3)] for x,y in pts] for k,pts in page.review_areas.items()}
            if code=='08':
                rows=[[k,x['peak']['reduction_pct']] for k,x in a.compare['sub'].items()]
                label=['径流峰值削减率','Peak runoff reduction']
            else:
                rows=[[k,100-v if v is not None and math.isfinite(v) else None] for k,v in a.imp.items()]
                label=['透水面占比','Pervious cover']
            tables[key]=dict(metric=label,unit='%',kind='sub',layout=layout,rows=rows)
        if code=='09' and getattr(page,'review_profile',None):card['profile']=page.review_profile
        if code in ('10','11'):
            day=code=='10'
            if day:
                rows=[[d.isoformat(),v] for d,v in a.daily]
                label=['日降水量','Daily precipitation']
            else:
                src=a.hourly
                rows=[[(src['start']+dt.timedelta(hours=i)).strftime('%Y-%m-%d %H:%M'),v] for i,v in enumerate(src['values'])]
                label=['小时降水量 · UTC+8','Hourly depth · UTC+8']
            kind='date' if day else 'hour'
            geometry[kind]={k:[[x,y],[x+w,y],[x+w,y+h],[x,y+h]] for k,(x,y,w,h) in page.review_cells.items()}
            tables[key]=dict(metric=label,unit='mm',kind=kind,rows=rows,stride=getattr(page,'review_stride',1))
        if code=='12':
            control=next(o for o in a.garden['controls'] if o['id']==a.garden['sheets'][key])
            byid={k.casefold():k for k in a.sub}
            host={}
            for use in control['uses']:
                name=use['subcatchment']
                host.setdefault(byid.get(name.casefold(),name),[]).append(use.get('area_m2'))
            rows=[[k,math.fsum(vals) if all(v is not None and math.isfinite(v) for v in vals) else None] for k,vals in host.items()]
            geometry[key]={k:[[round(x,3),round(y,3)] for x,y in pts] for k,pts in getattr(page,'review_areas',{}).items()}
            label=[control['id']+' · 设施面积',control['id']+' · Footprint']
            tables[key]=dict(metric=label,unit='m²',kind='sub',layout=key,frame=getattr(page,'review_frame',None),rows=rows)
        cards.append(card)
    return dict(name=a.name,scenario=a.note,lang='en' if a.en else 'zh',model=a.key,
                geometry=geometry,tables=tables,curves=response(a,names),cards=cards,flow=a.flow,
                records=a.out.meta['n'] if a.out else 0)

def links(card,exists):
    key=card['key'];code=card['no']
    files=[]
    def add(filename,zh,en=None,fragment=''):
        if exists(filename):files.append([filename,zh,en or zh,fragment])
    if 'page' in card:
        add('Flowline-A3.pdf','PDF · '+str(card['page']),fragment='#page='+str(card['page']))
        for suffix in ('svg','psd','png'):add(key+'.'+suffix,suffix.upper())
        for k in {'08':['Comparison.csv'],'10':['Daily2025.csv'],'11':['Hourly2025.csv','Response.csv'],'12':['RainGardens.csv']}.get(code,[]):
            add(k,k)
        if code=='09':add('Profile.csv','剖面表','Profile')
        if code in TABLE:add('Data.csv','指标表','Values')
        if code in ('07','08','11'):add('System.csv','系统时序','Series')
        if code in TABLE or code in ('08','09'):
            add('Network.dxf','DXF')
            add('Catchments.skp','平面 SKP','Plan SKP')
    else:
        for suffix in ('pdf','psd','svg','png'):add('Design/'+key+'.'+suffix,suffix.upper())
        for item,zh,en in [('Landscape.blend','BLEND','BLEND'),('Analysis.skp','分析 SKP','Analysis SKP'),
                           ('Overlay.skp','叠图 SKP','Overlay SKP'),('ModelSite.json','模型 JSON','Model JSON'),
                           ('Parameters.csv','核对参数','Parameters')]:
            add('Design/'+item,zh,en)
    return files

def design_cards(a,design,folder,exists):
    if not design:return []
    if design.get('inp')!=a.key:raise ValueError('三维结果与当前输入不同 / Design input mismatch')
    codes=[('Flowline-A1','A1',['景观分析展板','Landscape poster']),
           ('Landscape','3D',['场地轴测','Site axonometric'])]
    cards=[]
    for key,no,title in codes:
        if no=='A1' and not design.get('poster'):continue
        name=key+'.png'
        path=folder/'Design'/name
        if name not in design['files'] or not exists('Design/'+name):continue
        image=path.read_bytes()
        if hashlib.sha256(image).hexdigest()!=design['files'][name]:
            raise ValueError('三维预览文件发生变化 / Design preview changed')
        n=design['count'];area=design['area_m2'];k=design['catchments']
        size=f"{area:,.2f} m²"
        cap=[f"{n} 个场地对象　/　{k} 个汇水区　/　{size}",
             f"{n} surfaces　/　{k} catchments　/　{size}"]
        desc=['投影面积按三维模型统计。植被和设施位置仅为示意。请核对分区与计算值。',
              'Projected area from the site model. Planting and LID positions are illustrative. Check assignments and inputs.']
        cards.append(dict(key=key,no=no,title=title,caption=cap,desc=desc,src=web_picture(image)))
    return cards

def render(a,folder,core,files,design=None):
    exists=allowed(folder,set(files))
    cards=design_cards(a,design,folder,exists)+core['cards']
    if not cards:raise ValueError('缺少预览图纸 / Missing proof sheets')
    for card in cards:card['links']=links(card,exists)
    return write(folder,dict(core,cards=cards))

def write(folder,content):
    cards=content['cards']
    # Only the immutable UI code is allowed to execute. Model data is plain text.
    app=(BASE/'proof.js').read_text('utf8')
    checksum=b64(hashlib.sha256(app.encode('utf8')).digest())
    template=(BASE/'proof.html').read_text('utf8')
    page=template.replace('%%SHA%%',checksum).replace('%%SCRIPT%%',app).replace('%%STYLE%%',(BASE/'proof.css').read_text('utf8'))
    page=page.replace('%%PAYLOAD%%',safejson(content)).encode('utf8')
    path=folder/NAME
    with path.open('xb') as f:f.write(page)
    return dict(filename=NAME,count=len(cards),bytes=len(page),sha256=hashlib.sha256(page).hexdigest(),
                sheets=[c['key'] for c in cards],standalone=True)

def verify(path,sha):
    if path.is_symlink() or not path.is_file() or path.name!=NAME:return False
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==sha
