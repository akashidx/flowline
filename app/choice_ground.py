"""Original-ground checks for a site-backed search. No proposed excavation or flood surface."""
from collections import OrderedDict
import json,math
import choice_site,choice_detail as dr,choice_detail_geo as geo,opt_spatial
from sheet import Sheet,pdf_book
from handoff import _hash

def detail(source,proof,option):
    if source['reference']!=proof['source_sha256'] or proof['map']['scale']!=1:
        raise ValueError('Unmatched terrain')
    rings=proof['map']['rings']
    parts={};features=[]
    for row in option['layout']['rows']:
        key=row['id'];kind=row['kind']
        faces=[t if opt_spatial._cross(*t)>0 else (t[0],t[2],t[1]) for t in source['tin'][key]]
        for index,raw in enumerate(row['parts'],1):
            piece=choice_site._piece(raw,faces,index)
            parts[key,index]=piece
            features.append((kind=='rg',piece['max_z']-piece['min_z'],piece['area_m2'],key,index,kind))
    _,_,_,key,index,kind=max(features)
    # Only one focus location per finalist. Choose the largest vertical range,
    # preferring a rain garden. Do not depict this as a revised design.
    tin=[]
    for owner,faces in source['tin'].items():
        for f in faces:
            t=f if opt_spatial._cross(*f)>0 else (f[0],f[2],f[1])
            tin.append((geo._bounds(t),owner,t))
    label=source['names'][key].split(' ~SU')[0].strip()[:128]
    feature=parts[key,index]
    measure=geo._measure(key,feature,parts,rings,proof['map']['exclusions'])
    box=geo._frame(measure,measure)
    # Widen the area of known context to the printed drawing frame. Do not stretch XY.
    center=[(a+b)/2 for a,b in zip(box[:2],box[2:])]
    h=max(box[3]-box[1],(box[2]-box[0])*(456/680))
    half=h/2;wide=half*680/456
    box=[center[0]-wide,center[1]-half,center[0]+wide,center[1]+half]
    owners,tris=geo._local(tin,box,8000)
    low,high,step,contours=geo._contours(owners,tris)
    section=geo._section(measure,measure,owners,tris,box,key)
    section['old']=[]
    xyz=[p for tri in feature['pieces'] for p in tri['xyz']]
    elevation=lambda p:p[2]
    spots=[min(xyz,key=elevation),max(xyz,key=elevation)]
    item=dict(id=key,model=label,index=index,kind=kind,units=feature['units'],single=True,spots=spots,
              box=box,old=measure,new=measure,triangles=tris,triangle_ids=owners,contours=contours,
              interval_m=step,min_z=low,max_z=high,section=section)
    return item,feature

def render(d,part,proof,entries,lang):
    number,o=entries[0]
    shared=len(entries)>1
    t=lambda zh,en:en if lang=='en' else zh
    section=d['section'];key=d['id'];meta=d['new']
    rating=o['score'];before=rating['baseline'];after=rating['design']
    rg=d['kind']=='rg'
    title=t('雨水花园','Rain garden') if rg else t('去硬化','Depaving')
    label=d['model'].replace('\n',' ').replace('\r',' ')
    if not label or label==key:label=title
    roles={'peak':t('削峰优先','Peak reduction'),'volume':t('减量优先','Volume reduction'),
           'balanced':t('综合平衡','Balanced'),'least_area':t('少占地','Small footprint')}
    role=roles.get(o['role'],t('备选','Alternative'))
    s=Sheet(t('竖向核查','Ground review')+'   '+key+' / '+title)
    s.groups=OrderedDict(zip(('01 Paper','02 Relief','03 Topography','04 Footprint','05 Section','06 Dimensions','07 Type'),s.groups.values()))
    ink,green,muted,light=dr.ink,dr.green,dr.sub,dr.light
    s.r(0,0,1680,1188,light,g=1)
    s.r(55,35,15,15,dr.orange,g=2)
    s.text(85,50,'FLOWLINE    /    GROUND STUDY     •     '+proof['source_sha256'][:10].upper(),16,green,True)
    lead=(t('共同部位    /    方案 ','Shared footprint    /    Options ')+' + '.join(f'{v:02d}' for v,r in entries)) if shared else t('方案 ','Option ')+f'{number:02d}   /   '+role
    s.text(1624,50,lead+'       •       '+t('原位地形核查','Original ground'),16,muted,True,'end')
    s.text(54,113,key+'    '+label,40,ink,True,limit=930)
    s.text(1626,111,title+t('    /    原位高差 ','    /    Relief ')+f"{meta['max_z']-meta['min_z']:.3f} m",27,green,True,'end',limit=600)
    s.line([(54,142),(1626,142)],ink,1.7)
    s.text(55,183,t('01    占地与剖切位置','01    Footprint and transect'),22,ink,True)
    s.r(510,168,27,15,'#36947c',g=4)
    s.text(548,182,t('核查范围','Footprint'),15,green,True)
    dr.dash(s,(694,175),(734,175),ink,1.7,10)
    s.text(745,182,t('剖切线','Section'),15,muted,True)
    s.text(1003,183,t('02    地形与约束','02    Ground and constraints'),22,ink,True)
    s.text(1626,183,t('部位 ','Part ')+str(d['index'])+t('    /    局部放大','    /    Detail'),16,muted,True,'end')
    levels=list(dr.bands(d['triangles'],d['min_z'],d['max_z']))
    cut=dr.draw_plan(s,d,proof,t,levels)
    _,axon=dr.draw_axon(s,d,(None,part),levels,t)
    s.line([(1003,465),(1625,465)],ink,1.5)
    for i,(caption,value) in enumerate([
        (t('最低点','Lowest Z'),f"{meta['min_z']:.3f} m"),
        (t('最高点','Highest Z'),f"{meta['max_z']:.3f} m"),
        (t('最陡面坡度','Steepest facet'),f"{meta['max_slope_pct']:.2f}%"),
        (t('最近净距','Clearance'),f"{meta['clearance_m']:.2f} m")]):
        x=1004+159*i
        s.text(x,495,caption,15,muted,limit=144)
        s.text(x,531,value,22,ink,True,limit=146)
    s.r(1003,555,622,79,'#f4e8d6',g=2)
    s.r(1003,555,5,79,dr.orange,g=3)
    first=t('花园按平底、表面蓄水 0.15 m 试算。','Garden model assumes a level bed and 0.15 m storage.') if rg else t('模型将占地折算为等效新增透水面积。','Modelled as an equivalent increase in pervious area.')
    second=t('复核现状使用、竖向设计、溢流路径与地下设施。','Check land use, grading, overflow routes and utilities.') if rg else t('现场核实真实铺装边界、承载要求与入渗条件。','Verify pavement limits, load requirements and infiltration.')
    s.text(1023,586,first,17,'#884628',True,limit=578)
    s.text(1023,616,second,16,'#70452c',limit=578)
    if shared:
        s.text(1004,662,t('全案  /  原雨 ','Design  /  ')+f"{before['rain_mm']:.2f} mm",15,muted,True,limit=220)
        s.text(1333,662,t('总占地 m²','Area m²'),15,muted,True,'end')
        s.text(1480,662,t('峰值 L/s','Peak L/s'),15,muted,True,'end')
        s.text(1623,662,t('总量 m³','Volume m³'),15,muted,True,'end')
        s.line([(1003,673),(1625,673)],dr.line,1)
        for idx,rec in enumerate([(None,None),*entries]):
            n,option=rec
            y=696+idx*24
            label=t('现状','Reference') if not n else f'{n:02d}    '+roles.get(option['role'],t('备选','Alternative'))
            score=option['score'] if n else rating
            r=score['design'] if n else before
            color=green if n else muted
            for x,v,width in [(1004,label,217),(1333,f"{score['area_m2']:,.2f}" if n else '—',102),
                               (1480,f"{r['peak']:,.2f}",131),(1623,f"{r['volume_m3']:,.2f}",136)]:
                s.text(x,y,v,16,color,bool(n),'start' if x==1004 else 'end',limit=width)
    else:
        s.text(1004,672,t('全案地表径流   /   工程原雨','Whole design   /   project storm'),17,green,True)
        s.text(1623,672,f"{before['rain_mm']:.2f} mm     ·     {rating['area_m2']:.2f} m²",16,muted,True,'end',limit=262)
        s.line([(1004,685),(1624,685)],dr.line,1)
        rows=[(t('峰值','Peak'),before['peak'],after['peak'],'L/s'),
              (t('总量','Volume'),before['volume_m3'],after['volume_m3'],'m³')]
        for i,(name,base,revised,unit) in enumerate(rows):
            y=716+i*37
            s.text(1004,y,name,16,muted)
            s.text(1204,y,f'{base:,.2f}',17,ink,False,'end',limit=118)
            s.text(1230,y,'→',17,muted)
            s.text(1424,y,f'{revised:,.2f} {unit}',17,green,True,'end',limit=165)
            resolved=i==0 or rating['volume_resolved']
            s.text(1625,y,f'{revised-base:+,.2f} {unit}' if resolved else t('差值不可辨','Within rounding'),16,green if resolved else muted,True,'end',limit=168)
    s.line([(54,787),(1625,787)],ink,1.6)
    gain,axes=dr.section_plot(s,d,t)
    s.line([(54,1070),(1625,1070)],ink,1.6)
    s.text(54,1105,t('本图优先核查花园中起伏最大的一块。无花园时选起伏最大的去硬化地块。绿色标示占地，剖面按原始三角网插值。','The largest relief among gardens is shown. If none, the largest relief among depaved areas is shown. Green marks the footprint on existing terrain.'),17,ink,True,limit=1560)
    s.text(54,1143,t('高程沿用场地基准。剖面留白处没有地形数据。图中未设计挖填方，不能推算积水深度。全案数值按现状 → 方案列示，峰值取保存时刻，总量来自报告。','Source elevations. Gaps have no data. No earthworks or flood depths inferred. Whole design reads reference → proposal. Peaks use saved times, volumes use RPT.'),15,muted,limit=1560)
    return s,dict(axes=axes,cut=cut,axon=axon)

def collect(search,proof):
    source=search.ground_source
    records=[];groups={}
    for i,o in enumerate(proof['options'],1):
        try:
            d,part=detail(source,proof,o)
        except (ValueError,KeyError,ArithmeticError,IndexError) as err:
            records.append(dict(id=o['score']['id'],unavailable=True,note=str(err)[:250]))
            continue
        key=json.dumps([d['id'],d['index'],d['kind'],d['units'],d['new']],sort_keys=True,allow_nan=False)
        groups.setdefault(key,(d,part,[]))[2].append((i,o))
    return records,list(groups.values())


def preview(search,selected,lang):
    import base64,io
    if not getattr(search,'ground_source',None):raise ValueError('请载入原始地形。 / Load the original terrain.')
    proof=search.proof
    records,groups=collect(search,proof)
    for i,(d,part,entries) in enumerate(groups,1):
        if not any(o['score']['id']==selected for _,o in entries):continue
        page,display=render(d,part,proof,entries,lang)
        display['map_cut']=display.pop('cut')
        out=io.BytesIO()
        with page.pixels(150) as im:im.save(out,'PNG')
        return dict(name='Ground-%02d'%i,trace=dict(section=d['section'],display=display),
                    image='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode())
    raise ValueError('局部地形过密或覆盖不足，请核对场地。 / Terrain too dense or incomplete. Check the site.')


def write(search,proof,root,lang,layers):
    source=search.ground_source
    folder=root/'Terrain';folder.mkdir()
    records,groups=collect(search,proof)
    pages=[]
    for i,(d,part,entries) in enumerate(groups,1):
        stem='Ground-%02d'%i
        s,display=render(d,part,proof,entries,lang)
        pages.append(s)
        (folder/(stem+'.svg')).write_text(s.svg(),'utf8')
        with s.pixels(150) as im:im.save(folder/(stem+'.png'),dpi=(150,150))
        if layers:dr.save_editable_psd(folder/(stem+'.psd'),s,150)
        rec={k:d[k]for k in ('id','index','model','kind','units','interval_m','box')}
        rec.update(options=[o['score']['id'] for _,o in entries],label=stem,footprint=d['new'],display=display,
                   transect={k:v for k,v in d['section'].items() if k not in ('old','new')},
                   transect_inside_m=d['section']['new'])
        records.append(rec)
    if pages:pdf_book(folder/'Ground.pdf',pages)
    index=dict(schema='Flowline.ground/1',source=source['reference'],terrain=source['sha'],
        scale=source['scale'],units='m',selection='Maximum relief among rain gardens if present, otherwise depaving.',
        limit='Original site. First rainfall only. No grading, feasibility or flood depth computed.',
        drawings=records,files={p.name:_hash(p) for p in sorted(folder.iterdir())})
    (root/'Ground.json').write_text(json.dumps(index,ensure_ascii=False,indent=2,allow_nan=False),'utf8')
    return len(pages)
