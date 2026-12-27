"""Project data to traceable maps, e.g. one page per variable at fixed plotting scale."""
import math,re,json,datetime as dt,hashlib,csv,os
from collections import defaultdict
from pathlib import Path
from sheet import Sheet,pdf_book,fit
INK='#133546';MUT='#53707c';LINE='#d5e1e4';MINT='#048477';BRICK='#c35b32'
BLUE=['#d8f0ea','#addfd1','#6dcabb','#369f9f','#207783','#174e67']
WARM=['#e7f1e9','#b4dbca','#72b8ae','#edca82','#e69356','#bd513e']
NODE=['JUNCTIONS','OUTFALLS','DIVIDERS','STORAGE']
LINK=['CONDUITS','ORIFICES','WEIRS','OUTLETS','PUMPS']
def number(x,default=None):
    try:
        n=float(x)
        if math.isfinite(n):return n
    except (ValueError,TypeError):pass
    return default
def fmt(x,d=2):
    if x is None:return '—'
    if not x:return '0'
    if abs(x)>1e7 or abs(x)<.001:return f'{x:.2g}'
    return f'{x:,.{d}f}'.rstrip('0').rstrip('.') if d>0 else f'{x:,.0f}'
def rgb(h):return [int(h[i:i+2],16) for i in (1,3,5)]
def section_rows(text):
    parsed=defaultdict(list);s=''
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith(';'):continue
        if line[0]=='[':s=line[1:].split(']')[0].strip().upper();continue
        a=re.findall(r'"[^"]*"|\S+',line.split(';',1)[0])
        if a:parsed[s].append(a)
    return parsed
def centre(pts):
    if not pts:return None
    p=pts[0];orig=[(a-p[0],b-p[1]) for a,b in pts];a=x=y=0
    for (u,v),(w,h) in zip(orig,orig[1:]+orig[:1]):
        k=u*h-v*w;a+=k;x+=(u+w)*k;y+=(v+h)*k
    if abs(a)<1e-8:return pts[0]
    return p[0]+x/(3*a),p[1]+y/(3*a)
def arrow(pg,a,b,col,sw=2,r=6,dashed=False):
    x,y=a;u,v=b;d=math.dist(a,b)
    if d<2:return
    dx=(u-x)/d;dy=(v-y)/d
    if dashed:
        for i in range(0,int(d),13):
            j=min(i+7,d)
            pg.line([(x+i*dx,y+i*dy),(x+j*dx,y+j*dy)],col,sw,4)
    else:pg.line([a,b],col,sw,4)
    if d>23:
        h=.65 if dashed else .54
        X=x+(u-x)*h;Y=y+(v-y)*h
        pg.poly([(X+dx*r,Y+dy*r),(X-dx*r-dy*r*.72,Y-dy*r+dx*r*.72),(X-dx*r+dy*r*.72,Y-dy*r-dx*r*.72)],col,g=4)

class Atlas:
    def __init__(self,inp,out,report,opts):
        self.compare=None;self.source=inp;self.rows=r=section_rows(inp);self.opt=opts
        self.en=opts.get('lang')=='en';t=self.t
        self.name=opts.get('title') or 'Flowline'; self.note=opts.get('scenario') or ''
        self.key=hashlib.sha256(inp.encode('utf8')).hexdigest()[:10]
        self.out=out
        self.report=report or ''
        self.sub={a[0]:a for a in r['SUBCATCHMENTS'] if len(a)>=7}
        self.nodes={a[0]:s for s in NODE for a in r[s]}
        self.links={a[0]:(s,a) for s in LINK for a in r[s] if len(a)>=3}
        self.lid=defaultdict(float)
        for a in r['LID_USAGE']:
            if len(a)>3:self.lid[a[0]]+=number(a[2],0)*number(a[3],0)
        self.poly=defaultdict(list);self.xy={};self.bend=defaultdict(list)
        for s,p in [('COORDINATES',self.xy),('POLYGONS',self.poly),('VERTICES',self.bend)]:
            for a in r[s]:
                if len(a)<3 or number(a[1]) is None or number(a[2]) is None:continue
                pt=float(a[1]),float(a[2])
                if s=='COORDINATES':p[a[0]]=pt
                else:p[a[0]].append(pt)
        self.pipes={}
        for k,(_,a) in self.links.items():
            if a[1] in self.xy and a[2] in self.xy:self.pipes[k]=[self.xy[a[1]],*self.bend[k],self.xy[a[2]]]
        self.mapunit=next((a[1].upper() for a in r['MAP'] if a[0].upper()=='UNITS' and len(a)>=2),'NONE')
        self.u={a[0].upper():a[1] for a in r['OPTIONS'] if len(a)>1}
        self.flow=self.u.get('FLOW_UNITS','CFS').upper()
        self.si=self.flow in ['LPS','CMS','MLD']
        self.areas='ha' if self.si else 'ac'
        self.area={k:number(a[3]) for k,a in self.sub.items()}
        self.imp={k:number(a[4]) for k,a in self.sub.items()}
        self.slope={k:number(a[6]) for k,a in self.sub.items()}
        self.total=sum(x for x in self.area.values() if x is not None)
        self.themes=[
            ('01-Catchments',t('汇水分区与排水组织','Catchments & drainage'),t('汇水面积','Area'),self.areas,self.area,'sub',BLUE),
            ('02-Impervious',t('不透水面与低影响开发设施','Impervious cover & LID'),t('不透水率','Impervious cover'),'%',self.imp,'sub',WARM),
            ('03-Slope',t('地表坡度与汇流方向','Surface slope & routing'),t('分区坡度','Slope'),'%',self.slope,'sub',BLUE)]
        import rainboard
        self.daily=rainboard.daily(self)
        import eventboard
        self.hourly=eventboard.recognize(self)
        self.event=None
        self.hydro=None; self.errors=[];self.rain=None
        self.routing=self.u.get('IGNORE_ROUTING','NO').upper()!='YES'
        self.has_outfall=self.routing and bool(r['OUTFALLS'])
        if out:
            self.flow=out.meta['flow']
            for typ,var,key,title,label,unit,pal in [
                ('sub',4,'04-Runoff',t('汇水区径流峰值','Peak surface runoff'),t('径流峰值','Peak flow'),self.flow,BLUE),
                ('node',5,'05-Overflow',t('节点溢流峰值','Node flooding'),t('溢流峰值','Peak flooding'),self.flow,WARM),
                ('link',4,'06-Fill',t('管道充满度','Conduit fullness'),t('过水面积比','Area ratio'),'%',WARM)]:
                if self.daily is not None or not out.meta['ids'][typ] or (typ!='sub' and not self.routing):continue
                vals={}
                for k in out.meta['ids'][typ]:
                    if typ=='link' and self.links.get(k,('?',))[0]!='CONDUITS':continue
                    arr=out.series(typ,k,var)
                    m=max((v for v in arr if v is not None),default=None)
                    if m is not None:vals[k]=m*(100 if typ=='link' else 1)
                if vals:self.themes.append((key,title,label,unit,vals,typ,pal))
            self.hydro=out.series('sys','System',4)
            self.rain=out.series('sys','System',1)
            self.event=eventboard.measure(self)
            self.errors=re.findall(r'Continuity Error \(%\)\s*\.+\s+([-\d.]+)',self.report)
        self.water={k:number(v) for k,v in re.findall(r'(?m)^\s*(Total Precipitation|Surface Runoff|Infiltration Loss|Evaporation Loss|Final Storage)\s*\.+\s+\S+\s+([-\d.]+)\s*$',self.report.split('Continuity Error')[0])}
        import gardenboard
        self.garden=gardenboard.measure(self)
    def t(self,a,b):return b if self.en else a
    def names(self):
        items=[dict(id=k,title=name) for k,name,*_ in self.themes]
        if self.daily is not None:
            import rainboard
            if self.daily:items.append(dict(id=rainboard.ID,title=rainboard.title(self)))
            return items
        if self.hydro:items.append(dict(id='07-Hydrograph',title=self.t('降雨、产流与排放过程','Storm response')))
        if self.compare:
            import paired_sheet
            items.append(dict(id=paired_sheet.ID,title=paired_sheet.title(self)))
        if self.poly:
            import boards
            items.append(dict(id='09-Landscape',title=boards.name(self)))
        if self.event:
            import eventboard
            items.append(dict(id=eventboard.ID,title=eventboard.title(self)))
        if self.garden:
            import gardenboard
            for key,design in self.garden['sheets'].items():
                items.append(dict(id=key,title=gardenboard.title(self) if self.garden['options']==1 else self.t('雨水花园','Rain garden')+' · '+design))
        return items
    def header(self,title,code):
        t=self.t;p=Sheet(title)
        p.r(62,48,10,91,MINT,g=1)
        p.text(90,65,'FLOWLINE    /    SWMM 5.1.010      +      '+t('水文分析图集','HYDROLOGY ATLAS'),16,MINT,True)
        p.text(88,126,title,43,INK,True,limit=840)
        p.text(1560,74,self.name,24,INK,True,'end',limit=510)
        p.text(1560,111,self.note,18,MUT,False,'end',limit=515)
        p.text(1620,119,code[:2],40,MINT,True,'end')
        p.line([(62,162),(1618,162)],INK,2)
        p.line([(62,1083),(1618,1083)],INK,1.5)
        p.text(62,1121,t('模型','MODEL')+'   '+self.key+'      /      '+self.flow+'      /      '+self.u.get('FLOW_ROUTING','KINWAVE')+'      /      '+self.u.get('INFILTRATION','HORTON'),15,MUT,True,limit=725)
        start=self.u.get('START_DATE','')+' '+self.u.get('START_TIME','00:00')
        end=self.u.get('END_DATE','')+' '+self.u.get('END_TIME','00:00')
        p.text(1618,1121,start+'   —   '+end,16,INK,False,'end')
        foot=t('数据来源  ·  当前 INP 工程与 SWMM 计算输出，结果需结合场地实测复核。','Source  /  Current INP and available SWMM outputs. Verify against field observations.') if self.out else t('数据来源  ·  当前 INP 输入，尚未关联模拟输出。','Source  /  INP only. No simulation output attached.')
        if self.hourly:foot='NASA POWER  /  MERRA-2   ·   CC BY 4.0   ·   UTC+8    /    '+t('逐小时区域估算，未指定重现期。','Hourly reanalysis. No return period assigned.')
        if self.daily is not None:foot=t('日量筛查    /    单日雨量均匀分配在 24 h 内，结果仅用于水量初筛。','Daily screening   /   Uniform 24 h rainfall for preliminary water-budget studies only.')
        p.text(62,1152,foot,14,MUT,limit=1185)
        p.text(1618,1152,'FL    '+code.upper()+'    /    A3',14,MUT,True,'end')
        return p
    def plotbox(self,p):
        t=self.t
        pts=list(self.xy.values())+[p for shape in list(self.poly.values())+list(self.bend.values()) for p in shape]
        p.r(62,194,1054,765,'#f5f8f7',LINE,g=1)
        for x in range(87,1100,38):
            for y in range(216,950,38):p.circle(x,y,1,'#d9e5e4',g=2)
        if not pts:
            p.text(589,560,t('模型缺少平面坐标','Map geometry not provided'),25,MUT,True,'middle')
            return None
        a,b=zip(*pts)
        width=max(a)-min(a);height=max(b)-min(b)
        s=min(932/max(.01,width),633/max(.01,height))
        x0=min(a)+width/2;y0=min(b)+height/2
        if self.mapunit in ('METERS','FEET') and max(width,height)>0:
            v=10**math.floor(math.log10(150/s));distance=max(u*v for u in [1,2,5,10] if u*v<=150/s+1e-10)
            p.r(86,921,distance*s/2,6,INK,g=5);p.r(86+distance*s/2,921,distance*s/2,6,'#ffffff',INK,g=5)
            p.text(86,910,'0',14,MUT);p.text(86+distance*s,910,fmt(distance,3)+(' m' if self.mapunit=='METERS' else ' ft'),14,MUT,True,'end')
        else:p.text(84,929,t('示意图 · 地图单位未定','Diagram · unspecified map units'),14,MUT)
        p.text(1072,232,'+Y',14,INK,True,'middle')
        p.poly([(1072,242),(1063,271),(1072,265),(1081,271)],INK,g=5)
        return lambda xy:(589+(xy[0]-x0)*s,576-(xy[1]-y0)*s)
    def page(self,key):
        t=self.t
        if self.garden and key in self.garden['sheets']:
            import gardenboard
            return gardenboard.board(self,key)
        if key=='11-Event' and self.event:
            import eventboard
            return eventboard.board(self)
        if key=='10-Rainfall' and self.daily:
            import rainboard
            return rainboard.board(self)
        if key=='09-Landscape':
            import boards
            return boards.board(self)
        if key=='08-Comparison':
            import paired_sheet
            return paired_sheet.plate(self)
        if key=='07-Hydrograph':return self.storm()
        key,title,label,unit,vals,kind,pal=next(x for x in self.themes if x[0]==key)
        if self.opt.get('palette')=='blue':pal=BLUE
        p=self.header(title,key);xf=self.plotbox(p)
        mx=max((v for v in vals.values() if v is not None),default=0);top=100 if key[:2]=='02' else max(mx,0)
        def colour(v):
            if v is None:return '#dde3e6'
            return pal[min(5,max(0,int(6*v/(top or 1))))]
        occupied=[];skipped=0
        def stamp(x,y,s,sz=15,col=INK,back='white'):
            nonlocal skipped
            s=fit(s,16);w=sum(1 if ord(c)>255 else .62 for c in s)*sz+13;h=sz+10
            if not self.opt.get('labels',True):return
            for dx,dy in [(0,0),(0,25),(0,-25),(34,0),(-34,0),(37,-20)]:
                a=x+dx-w/2;b=y+dy-h/2
                if a<67 or a+w>1110 or b<200 or b+h>952 or any(a<X+4 and a+w>A-4 and b<Y+2 and b+h>B-2 for A,B,X,Y in occupied):continue
                occupied.append((a,b,a+w,b+h))
                p.r(a,b,w,h,back,g=5);p.text(a+w/2,b+h*.71,s,sz,col,True,'middle',5);return
            skipped+=1
        if xf:
            for k,poly in self.poly.items():
                if len(poly)<3:continue
                pts=[xf(x) for x in poly]
                p.poly(pts,colour(vals.get(k)) if kind=='sub' else '#ebf0ef','#ffffff',2.8)
                p.line(pts+[pts[0]],'#739f98' if kind=='sub' else '#b3c9c8',1,3)
            if key[:2] in ('01','03'):
                for k,a in self.sub.items():
                    target=self.xy.get(a[2]) or centre(self.poly.get(a[2],[]))
                    origin=centre(self.poly.get(k,[]))
                    if origin and target:arrow(p,xf(origin),xf(target),'#456b71',1.8,6,True)
            for k,path in self.pipes.items():
                pts=list(map(xf,path))
                v=vals.get(k)
                is_pipe=kind=='link' and k in vals
                if is_pipe:p.line(pts,'#809e9c',10,4)
                for a,b in zip(pts,pts[1:]):arrow(p,a,b,colour(v) if is_pipe else '#305971',7 if is_pipe else 2.8,7)
            for k,(u,v) in self.xy.items():
                x,y=xf((u,v));value=vals.get(k)
                if kind=='node':
                    p.circle(x,y,7+18*math.sqrt(max(0,(value or 0)/(top or 1))),colour(value),INK,1.6)
                elif self.nodes.get(k)=='OUTFALLS':
                    p.poly([(x-10,y-8),(x+10,y-8),(x,y+11)],BRICK,'white',2,4)
                else:p.circle(x,y,5,'white',INK,2)
            for k,v in sorted(vals.items(),key=lambda x:-(x[1] or 0))[:1000]:
                pos=centre(self.poly.get(k,[])) if kind=='sub' else self.xy.get(k) if kind=='node' else (centre(self.pipes[k][:2]) if k in self.pipes else None)
                if not pos:continue
                if kind=='link':
                    path=self.pipes[k];a,b=max(zip(path,path[1:]),key=lambda pair:math.dist(*pair));pos=((a[0]+b[0])/2,(a[1]+b[1])/2)
                x,y=xf(pos)
                stamp(x,y+(-26 if kind=='node' else -17 if kind=='link' else 0),str(k)+'   '+fmt(v,2))
            if kind!='node':
                for k in list(self.xy)[:450]:
                    if self.nodes.get(k)=='OUTFALLS':x,y=xf(self.xy[k]);stamp(x,y+20,k,14,BRICK)
            if key[:2]=='02':
                for k,v in self.lid.items():
                    if v>0 and self.poly.get(k):
                        x,y=xf(centre(self.poly[k]));p.circle(x,y+27,10,INK,'white',2)
                        p.text(x,y+32,'+',16,'#ffffff',True,'middle',5)
        n_objects=len(self.sub) if kind=='sub' else len(self.nodes) if kind=='node' else sum(s=='CONDUITS' for s,a in self.links.values())
        n_drawn=sum(bool(self.poly.get(k) if kind=='sub' else self.xy.get(k) if kind=='node' else self.pipes.get(k)) for k in vals)
        p.text(1152,214,t('分析指标','MEASURE'),16,MINT,True)
        p.text(1152,252,label+'  /  '+unit,24,INK,True)
        for i,col in enumerate(pal):p.r(1152+i*77,278,77,18,col if top>0 else pal[0])
        p.text(1152,321,'0',15,MUT)
        if top>0:
            for i in [2,4,6]:p.text(1152+i*77,321,fmt(top*i/6,2),15,MUT,False,'end' if i==6 else 'middle')
        else:p.text(1614,321,t('本次无正值','No positive values'),15,MUT,False,'end')
        p.text(1152,375,t('数值排序','RANKED VALUES'),16,MINT,True);p.text(1615,375,'TOP  08',15,MUT,True,'end')
        ranked=sorted(((k,v) for k,v in vals.items() if v is not None),key=lambda a:-a[1])
        for i,(k,v) in enumerate(ranked[:8]):
            y=421+42*i
            p.text(1152,y,k,17,INK,True,limit=96)
            p.r(1263,y-13,231,13,'#eaf0ef')
            if top>0 and v>0:p.r(1263,y-13,231*v/top,13,colour(v))
            p.text(1615,y,fmt(v,3),17,INK,False,'end',limit=112)
        p.line([(1152,759),(1615,759)])
        p.text(1152,801,t('图上对象 / 模型对象','Mapped / model objects'),17,MUT)
        p.text(1615,801,f'{n_drawn} / {n_objects}',20,INK,True,'end')
        p.text(1152,855,t('汇水面积合计','Catchment area'),17,MUT);p.text(1615,855,fmt(self.total,4)+' '+self.areas,20,INK,True,'end')
        if key[:2]=='02':
            p.text(1152,909,t('标记 +  设施布设面积','+  LID footprint'),17,MUT);p.text(1615,909,fmt(sum(self.lid.values()))+(' m²' if self.si else ' ft²'),20,INK,True,'end')
        else:
            p.text(1152,909,t('最大值对象','Highest value'),17,MUT);p.text(1615,909,(' · '.join(k for k,v in ranked if v==mx)) if ranked and mx>0 else '—',20,MINT,True,'end',limit=230)
        notes={
        '01':t('虚线表示汇水区至指定出口的连接，实线箭头表示管段定义方向。','Dashed lines connect catchments to assigned outlets. Solid arrows follow link definitions.'),
        '02':t('按汇水区显示不透水率。加号表示该区布设了 LID，并不表示设施的准确位置。','Shading shows impervious percentage. Plus signs identify catchments with LID, not exact facility locations.'),
        '03':t('坡度为汇水区平均坡度输入值。虚线连接出口，不能据此推断地表真实流路。','Mean slope is a catchment input. Dashed outlet connections do not delineate surface flow paths.'),
        '04':t('各区分别取报告时刻最大径流量。峰值时刻可能不同，不应将这些峰值相加。','Each peak is taken independently across saved periods. Do not sum non-coincident peaks.'),
        '05':t('圆点表示报告时刻节点溢流流量峰值。图上没有地表积水范围或积水深度。','Circles show peak reported node flooding rates. Surface inundation extent and depth are not represented.'),
        '06':t('以过水断面面积与满管面积之比表示充满度。100% 可能出现满管，需结合节点水头复核。','Wetted cross-section / full area. At 100% check node head for possible surcharge.')}
        p.text(62,1003,notes[key[:2]],18,INK,True,limit=1545)
        tip=t('浅灰表示没有对应数值。标注按空间避让择优显示，完整数据见随图清单。','Grey indicates missing values. Labels may be omitted for legibility. See the accompanying data table.')
        if self.out and key[:2] in ['04','05','06']:tip+=t('  报告间隔 ','  Output step ')+str(self.out.meta['step'])+' s'
        p.text(62,1044,tip,16,MUT,limit=1540)
        return p
    def storm(self):
        t=self.t;d=self.out.meta;page=self.header(t('降雨、产流与排放过程','Storm response'),'07-Hydrograph')
        series=[self.hydro,self.out.series('sys','System',11) if self.has_outfall else [],self.out.series('sys','System',10) if self.routing and self.nodes else []]
        colors=[MINT,'#285780',BRICK]; captions=[t('地表径流','Runoff'),t('排口出流','Discharge'),t('节点溢流','Flooding')]
        x,y,w,h=152,464,950,423
        for i,s in enumerate(captions):
            if not series[i]:continue
            page.r(71+i*330,218,17,17,colors[i]);page.text(98+i*330,233,s+'  /  '+self.flow,18,INK,True)
        page.text(x,298,t('降雨强度','Rainfall')+('  mm/h' if self.si else '  in/h'),16,MUT,True)
        N=len(self.rain);mx=max((v or 0 for v in self.rain),default=0) or 1
        bucket=max(1,math.ceil(N/350))
        for j in range(0,N,bucket):
            val=max(v or 0 for v in self.rain[j:j+bucket])
            x1=x+max(0,j-.46)*w/max(1,N-1)
            x2=x+min(N-1,j+min(bucket,N-j)-.54)*w/max(1,N-1)
            if val>0:page.r(x1,315,max(1,x2-x1),103*val/mx,'#689db2')
        page.line([(x,315),(x+w,315)],INK)
        page.text(x-12,325,'0',15,MUT,False,'end');page.text(x-12,418,fmt(mx),15,MUT,False,'end')
        high=max([0]+[max((v or 0 for v in a),default=0) for a in series])
        low=min([0]+[min((v or 0 for v in a),default=0) for a in series])
        if low==high:high=1
        if low<0:page.line([(x,y+h*high/(high-low)),(x+w,y+h*high/(high-low))],MUT,1.5)
        for i in range(6):
            v=y+h-h*i/5;page.line([(x,v),(x+w,v)],LINE)
            page.text(x-12,v+6,fmt(low+(high-low)*i/5),15,MUT,False,'end')
        for i,ar in enumerate(series):
            stride=max(1,math.ceil(len(ar)/1800))
            pts=[]
            for start in range(0,len(ar),stride):
                idx=range(start,min(len(ar),start+stride))
                samples=[start] if stride==1 else sorted({start,idx.stop-1,min(idx,key=lambda j:ar[j] or 0),max(idx,key=lambda j:ar[j] or 0)})
                for j in samples:
                    pts.append((x+w*j/max(1,N-1),y+h-h*((ar[j] or 0)-low)/(high-low)))
            if len(pts)>1:page.line(pts,colors[i],4)
            elif pts:page.circle(*pts[0],4,colors[i])
        begin=dt.datetime.fromisoformat(d['start']);duration=dt.timedelta(seconds=d['step'])
        for j in sorted({round(i*(N-1)/4) for i in range(5)}):
            xx=x+w*j/max(1,N-1)
            page.text(xx,923,(begin+j*duration).strftime('%m/%d %H:%M'),15,MUT,False,'middle')
        page.text(1165,233,t('报告时刻峰值','SAMPLED PEAKS'),18,MINT,True)
        for i,a in enumerate(series):
            z=300+i*125
            page.text(1165,z,captions[i],20,colors[i],True)
            if not a:
                page.text(1615,z,t('无可用序列','Unavailable'),17,MUT,False,'end')
                page.line([(1165,z+69),(1615,z+69)])
                continue
            k=max(range(len(a)),key=lambda j:a[j] or 0)
            page.text(1615,z,fmt(a[k],3)+' '+self.flow,24,INK,True,'end')
            page.text(1615,z+39,(begin+duration*k).strftime('%m/%d %H:%M:%S') if a[k] else '—',17,MUT,False,'end')
            page.line([(1165,z+69),(1615,z+69)])
        page.text(1165,695,t('径流水量平衡','WATER BALANCE'),17,MINT,True)
        for i,(k,label) in enumerate(zip(['Total Precipitation','Infiltration Loss','Evaporation Loss','Surface Runoff'],[t('总降水','Precipitation'),t('下渗损失','Infiltration'),t('蒸发损失','Evaporation'),t('地表径流','Runoff')])):
            yy=748+i*49;page.text(1165,yy,label,17,MUT)
            page.text(1615,yy,fmt(self.water.get(k),3)+(' mm' if self.si else ' in'),20,INK,True,'end')
        page.text(62,1003,t('柱形为各报告时刻的系统降雨强度，折线显示同步流量。采样峰值可能低于内部计算步峰值。','Bars show reported system rain intensity. Hydrographs use the same reporting clock. Internal peaks can be higher.'),18,INK,True,limit=1544)
        page.text(62,1044,t('报告时刻数 ','Saved periods  ')+str(N)+'     /     Δt  '+str(d['step'])+' s      '+(t('长序列按列保留流量峰谷，雨量柱取区间峰值。','Long series retain high and low flows. Rain bars use interval maxima.') if N>350 else t('逐时刻绘制。','All samples shown.')),16,MUT)
        return page

