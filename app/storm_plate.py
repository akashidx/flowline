"""Multistorm screening sheet for the recorded, fixed layouts. No ranking here."""
import math
from datetime import datetime,timedelta
from functools import lru_cache
from sheet import Sheet,FONTS

INK='#153d39'
SUB='#476560'
PAPER='#fdfcf7'
GRID='#cbdad4'
GREEN='#087965'
BLUE='#355e83'
AMBER='#a24e1c'
RUST='#a53625'
ACCENT=(GREEN,BLUE,'#bc5528')
RAIN={'record':('原始雨型','Original'),'reverse':('时序逆转','Reversed'),
      'front':('前峰递减','Front-loaded'),'back':('后峰递增','Back-loaded'),
      'flat':('均匀分配','Uniform'),'high':('雨强增加','Higher intensity'),
      'low':('雨强降低','Lower intensity')}
KINDS={'rg':('雨水花园','Rain garden'),'deseal':('去硬化','Depaving'),'mixed':('去硬化 + 花园','Depave + garden')}
ROLE={'peak':('削峰','Peak'),'volume':('减量','Volume'),'balanced':('综合平衡','Balanced'),
      'least_area':('占地最小','Least area'),'alternative':('备选','Alternative')}
UNIT={'LPS':'L/s','CMS':'m³/s','CFS':'ft³/s','GPM':'US gpm','MGD':'MGD','IMGD':'Imp MGD'}
LEFT=52
RIGHT=1628
DIV=504
TOP=273
BOTTOM=843


@lru_cache(maxsize=2)
def _font(bold):
    try:
        from PIL import ImageFont
        return ImageFont.truetype(str(FONTS/('msyhbd.ttc' if bold else 'msyh.ttc')),100)
    except (ImportError,OSError):return None


@lru_cache(maxsize=1536)
def _ems(text,bold):
    font=_font(bold)
    return font.getlength(text)*.01 if font else sum(.68 if ord(c)<128 else 1. for c in text)


def _safe(s):
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in str(s)).split())


def _num(v):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v)


def _trim(v,places=3):
    if not _num(v):return '—'
    if not v:return '0'
    if abs(v)>=1e7 or abs(v)<10**(-places):return f'{v:.3g}'
    return f'{v:.{places}f}'.rstrip('0').rstrip('.')


def _pct(v,goal=None,places=3):
    """Avoid displaying a pass-equivalent rounded value for a near miss."""
    if not _num(v):return '—'
    if abs(v)>9999:return f'{v:.4g}'
    for digits in range(places,7):
        text=f'{v:.{digits}f}'
        shown=float(text)
        if v!=0 and shown==0:continue
        if _num(goal) and (v>=goal)!=(shown>=goal):continue
        return text
    if _num(goal) and v<goal and abs(v-goal)<1e-6:return '<'+_trim(goal,7)
    return f'{v:.6g}'


def _span(secs):
    if secs==0:return '0'
    if secs%3600==0:return f'{secs/3600:g} h'
    if secs%60==0:return f'{secs/60:g} min'
    return f'{secs:g} s'


def _pair(cell,metric,flow):
    a,b,unit=('base_peak','peak',flow) if metric==0 else ('base_volume_m3','volume_m3','m³')
    if not (_num(cell.get(a)) and _num(cell.get(b))):return ''
    p,q=cell[a],cell[b]
    digits=2 if max(abs(p),abs(q))<1000 else 1
    while digits<5 and p!=q and round(p,digits)==round(q,digits):digits+=1
    return f'{_trim(p,digits)} → {_trim(q,digits)} {unit}'


def _grid(events):
    """Use source dates, never the runoff peak timestamp, for a grid window."""
    if not any(e.get('grid') or e.get('code','').startswith('grid') for e in events):
        return None
    bad='逐小时格点时段或尾段不一致 / Check the hourly grid dates and zero tails'
    if not 2<=len(events)<=4:raise ValueError(bad)
    zero=datetime(2025,1,1)
    source=None
    try:
        for i,event in enumerate(events):
            g=event['grid']
            if event['code']!=('record' if i==0 else f'grid{i+1:02d}'):raise ValueError(bad)
            span,tail=g['span'],g['tail']
            a,b=g['start'],g['end']
            if (not all(type(x) is int for x in (span,tail,a,b)) or not 0<=a<b<=8760
                    or b-a!=span+tail or span<=0 or tail<0 or event['step_s']!=3600):
                raise ValueError(bad)
            for key,h in (('label',a),('wet_end_exclusive',a+span),('end_exclusive',b)):
                if datetime.fromisoformat(g[key])!=zero+timedelta(hours=h):raise ValueError(bad)
            seq=event['values']
            if len(seq) not in (span,span+tail) or any(seq[span:]):raise ValueError(bad)
            if not (_num(g['lon']) and _num(g['lat']) and g['source']):raise ValueError(bad)
            now=(g['lon'],g['lat'],g['source'])
            if source is not None and source!=now:raise ValueError(bad)
            source=now
    except (KeyError,TypeError,ValueError,OverflowError) as exc:
        raise ValueError(bad) from exc
    return events[0]['grid']


def _coords(g):
    def show(value,dirs):
        return _trim(abs(value),6)+'°'+dirs[int(value<0)]
    return show(g['lon'],'EW')+'  ·  '+show(g['lat'],'NS')


class _Page:
    def __init__(self,d,lang):
        self.en=lang=='en'
        self.d=d
        self.events=d['events']
        self.options=d['options']
        if d['count']:
            self.options=[o for o in self.options if all(
                cell and cell['pass_goal'] and cell['clear'] for cell in o['cells'])]
        self.goals=(d['goal']['peak_pct'],d['goal']['volume_pct'])
        self.keys=('peak_pct','lower_pct')
        self.flow=UNIT.get(d['flow'].upper(),d['flow'])
        self.passed=d['count']>0
        self.cols=len(self.options)
        if not 2<=len(self.events)<=8 or self.cols>3 or any(len(o['cells'])!=len(self.events) for o in self.options):
            raise ValueError('雨型或对照列数量有误 / Invalid storm matrix dimensions')
        if not all(e['values'] and e['step_s']>0 and all(_num(n) and n>=0 for n in e['values']) for e in self.events):
            raise ValueError('降雨序列应为有限非负值 / Invalid rainfall intensities')
        self.max_r=max(max(e['values']) for e in self.events)
        self.extent=max(len(e['values'])*e['step_s'] for e in self.events)
        self.grid=_grid(self.events)
        if self.grid:self.extent=max(e['grid']['end']-e['grid']['start'] for e in self.events)*3600
        self.w=(RIGHT-DIV)/max(1,self.cols)
        self.h=(BOTTOM-TOP)/len(self.events)
        self.s=Sheet(self.t('2025 年逐小时格点降雨比选','2025 hourly grid rainfall') if self.grid else
                     self.t('固定方案的多雨型比选','Multiple storms, fixed layouts'))
        # Within each metric the axis is common to every event and layout.
        self.limits=[]
        for key,g in zip(self.keys,self.goals):
            values=[v[key] for o in self.options for v in o['cells'] if v and _num(v.get(key))]
            lo,hi=min([0.,*values]),max([0.,g,*values])
            self.limits.append((lo,hi if hi>lo else lo+1))
        # Never let display rounding manufacture a tie around the limiting
        # storm when another digit separates the modelled percentages.
        self.digits=[]
        for o in self.options:
            places=[]
            for key in self.keys:
                vs={c[key] for c in o['cells'] if c and _num(c.get(key))}
                size=3
                if self.grid:
                    for size in range(3,6):
                        if len({round(v,size) for v in vs})==len(vs):break
                places.append(size)
            self.digits.append(places)
        self.ref=next((e for e in self.events if e['code']=='record'),None)
        # Retain the 07 Type identifier for editable Photoshop type.
        cls=type(self.s.groups)
        self.s.groups=cls(zip(('01 Paper','02 Grid','03 Rainfall','04 Targets','05 Checks','06 Summary','07 Type'),
                              self.s.groups.values()))

    def t(self,a,b):
        return b if self.en else a

    def rain_name(self,e):
        if self.grid:return e['grid']['label'].replace('T',' ')
        code=e['code']
        if code in ('high','low') and self.ref:
            src=self.ref['values']
            v=e['values']
            if len(src)==len(v) and self.ref['step_s']==e['step_s'] and sum(src)>0:
                factor=sum(v)/sum(src)
                if all(math.isclose(x*factor,y,rel_tol=1e-7,abs_tol=1e-9) for x,y in zip(src,v)):
                    amount=100*(factor-1)
                    label=('+' if amount>0 else '')+_trim(amount)+'%'
                    return self.t('雨强 ','Intensity ')+label
        return self.t(*RAIN[code]) if code in RAIN else e.get('name') or self.t('自定义','Custom')

    def label(self,x,y,v,size=16,c=INK,bold=False,align='start',width=None):
        v=_safe(v)
        if not v:return
        if width:
            ems=max(.01,_ems(v,bold))
            size=max(13,min(size,int(.982*width/ems)))
            if size*ems>width:
                n=min(len(v),max(1,int(len(v)*width/(size*ems))))
                while n>1 and size*_ems(v[:n]+'…',bold)>width:n-=1
                v=v[:n]+'…'
        self.s.text(x,y,v,size,c,bold,align)

    def header(self):
        s=self.s;t=self.t;txt=self.label
        d=self.d
        s.r(0,0,1680,1188,PAPER,g=1)
        for i,h in enumerate((7,13,21,16,9)):
            s.r(LEFT+i*5,53-h,3.2,h,BLUE if i==2 else GREEN,g=3)
        txt(88,52,'FLOWLINE    /    RUNOFF     +     STORM MATRIX',16,GREEN,True)
        if self.grid:
            txt(856,52,self.grid['source'],16,BLUE,True,'end',417)
        txt(LEFT,108,self.s.title,42,INK,True,width=808)
        if self.passed and not self.cols:
            note=t('未提供完整的入选方案明细，请核对各场结果。','The qualifying layouts have no complete results here. Check each storm.')
        elif self.passed:
            note=t(f'展示 {self.cols} 个通过全部场次的固定方案。每场分别与同场现状比较。',
                   f'{self.cols} qualifying '+('layout' if self.cols==1 else 'layouts')+' shown. Each comparison uses the baseline for that storm.')
        else:
            note=t('没有候选通过全部场次。下列方案仅供对照，每场分别与同场现状比较。' if self.cols else '没有候选通过全部场次，且原场无方案可供对照。',
                   'No layout passed every storm. Each column is a comparison only.'
                   if self.cols else 'No layout passed every storm. No original-storm comparison is available.')
        txt(LEFT,144,note,18,GREEN if self.passed and self.cols else RUST,True,width=822)
        for j,(a,b) in enumerate((('最低削峰','Peak target'),('最低减量','Volume target'),('跨场通过 / 候选','Passed all / total'))):
            x=(913,1141,1375)[j]
            s.line([(x-26,42),(x-26,145)],GRID,1.25,2)
            txt(x,54,t(a,b),17,SUB,True,width=195 if j<2 else 245)
            if j<2:
                txt(x,106,_trim(self.goals[j],7)+'%',35,INK,True,width=186)
                txt(x,142,t('报告时刻的峰值','Reported peak') if j==0 else (
                    t('按减量下限判定','Lower bound') if self.goals[1] else t('要求总量不增','No volume rise')),16,SUB)
            else:
                color=GREEN if self.passed else RUST
                txt(x,106,f"{d['count']} / {d['generated']}",35,color,True,width=245)
                n=len(self.events)
                txt(x,142,t(f'共 {n} 场降雨',f'{n} storms'),16,SUB)
        s.line([(LEFT,168),(RIGHT,168)],INK,2,2)

    def grid_rain(self):
        """A single time and intensity scale. Hatched areas are actual zero intervals."""
        s=self.s;t=self.t;txt=self.label
        txt(LEFT,207,t('原始格点时窗','Source windows'),22,INK,True,width=230)
        txt(DIV-18,207,_coords(self.grid),17,BLUE,True,'end',193)
        txt(LEFT,233,t('北京时间 UTC+8   ·   终点不含','UTC+8   ·   End times excluded'),15,SUB,True,width=424)
        txt(LEFT,257,t('逐小时雨强','Hourly intensity')+f'   0–{_trim(self.max_r,4)} mm/h',15,SUB,width=242)
        txt(DIV-18,257,t('斜线为零降雨尾段','Hatch = zero tail'),15,SUB,False,'end',159)
        for j,e in enumerate(self.events):
            g=e['grid'];top=TOP+j*self.h;mid=top+.5*self.h
            if j%2==0:s.r(LEFT,top,RIGHT-LEFT,self.h,'#f1f5f0',g=2)
            s.line([(LEFT,top),(RIGHT,top)],GRID,1,2)
            span,tail=g['span'],g['tail']
            a=LEFT+8;x0=270;x1=DIV-18
            hh=min(151,self.h-39)
            head=mid-hh*.5+14
            txt(a,head,f'R{j+1:02d}',19,BLUE,True)
            txt(a+48,head,t(f'主段 {span} h  +  零降雨 {tail} h',f'{span} h main  +  {tail} h dry tail'),16,INK,True,width=222)
            txt(x1,head,f"{e['rain_mm']:.4f} mm",18,INK,True,'end',149)
            y0=head+19;y1=mid+hh*.5
            for k,(key,zh,en) in enumerate((('label','开始','Start'),('wet_end_exclusive','主段止','Split'),
                                          ('end_exclusive','全段止','End'))):
                y=y0+10+(y1-y0-10)*k*.5
                txt(a,y,t(zh,en),14,SUB,False,width=48)
                txt(x0-15,y,g[key][:16].replace('T',' '),15,INK,k==0,'end',145)
            # All windows share elapsed durations on paper, not a calendar date.
            dx=(x1-x0)*3600/self.extent
            split=x0+span*dx;end=split+tail*dx
            h=y1-y0
            s.line([(x0,y0+h*.5),(end,y0+h*.5)],'#d1dfdf',.75,2)
            s.line([(x0,y0),(end,y0)],'#d1dfdf',.75,2)
            if tail:
                s.r(split,y0,end-split,h,'#e2ebe8',g=3)
                # Clip each hatch segment to the exact dry interval.
                v=split-h
                while v<end:
                    lo=max(v,split);hi=min(end,v+h)
                    if hi>lo:s.line([(lo,y1-(lo-v)),(hi,y1-(hi-v))],'#bdcfca',.95,3)
                    v+=7
                s.line([(split,y0-1),(split,y1+2)],'#608786',1,3)
            values=e['values'][:span]
            gap=min(dx*.16,1.8) if dx>3 else 0.
            peak=max(values)
            if not gap:
                steps=[(x0,y1)]
                for k,value in enumerate(values):
                    y=y1-h*value/(self.max_r or 1)
                    steps.extend(((x0+k*dx,y),(x0+(k+1)*dx,y)))
                steps.append((split,y1))
                s.poly(steps,'#78a7ac',g=3)
            for k,value in enumerate(values):
                if value and (gap or value==peak):
                    height=value*h/self.max_r
                    s.r(x0+k*dx+gap*.5,y1-height,dx-gap,height,
                        BLUE if value==peak else '#78a7ac',g=3)
            s.line([(x0,y1),(end,y1)],'#6a918f',1,3)
            if self.h>214:
                txt(a,y1+30,t('最大小时雨强 ','Hourly maximum ')+_trim(peak,4)+' mm/h',15,BLUE,True,width=254)
                txt(x1,y1+30,t('全段 ','Duration ')+_span((span+tail)*3600),15,SUB,False,'end',158)
        s.line([(LEFT,BOTTOM),(RIGHT,BOTTOM)],INK,1.6,2)

    def rain(self):
        if self.grid:return self.grid_rain()
        s=self.s;t=self.t;txt=self.label
        txt(LEFT,207,t('降雨时序','Rainfall profiles'),23,INK,True)
        txt(DIV-20,207,t('雨量  mm','Depth  mm'),17,INK,True,'end')
        txt(LEFT,233,t('纵轴共用','Shared scale')+f'   0 – {_trim(self.max_r)} mm/h',15,SUB,width=425)
        txt(LEFT,257,t('从左至右','Left to right')+'   0 – '+_span(self.extent),15,SUB,width=425)
        x0=206;x1=381
        for j,e in enumerate(self.events):
            top=TOP+self.h*j;mid=top+self.h*.5
            if j%2==0:s.r(LEFT,top,RIGHT-LEFT,self.h,'#f1f5f0',g=2)
            s.line([(LEFT,top),(RIGHT,top)],GRID,1,2)
            vals=e['values'];step=e['step_s'];n=len(vals)
            label=self.rain_name(e)
            tag=f'R{j+1:02d}'
            txt(LEFT+8,mid-2,label,19 if self.h<120 else 21,INK,True,width=141)
            txt(LEFT+8,mid+20,f'{tag}  ·  {n} × {_span(step)}',14,SUB,width=142)
            txt(DIV-20,mid+6,_pct(e.get('rain_mm')),20,INK,True,'end',width=95)
            if self.h>=120:
                origin=t('输入序列','Input series') if e['code']=='record' else (
                     t('自定义','Custom') if e['code']=='custom' else t('合成变化','Variant'))
                txt(LEFT+8,mid-31,origin,14,BLUE,True,width=145)
                txt(LEFT+8,mid+42,t('历时  ','Duration  ')+_span(n*step),14,SUB,width=145)
            height=min(self.h*.63,135)
            bottom=mid+height/2
            s.line([(x0,bottom-height*.5),(x1,bottom-height*.5)],'#dce6e3',.8,2)
            s.line([(x0,bottom),(x1,bottom)],'#96b4b6',1.1,2)
            dx=(x1-x0)*step/self.extent
            gap=min(2.4,dx*.15) if dx>=3 else 0
            peak=max(vals)
            # Every interval keeps its original extent. Use one continuous
            # step silhouette at high density so no artificial gaps appear.
            if not gap:
                p=[(x0,bottom)]
                for i,v in enumerate(vals):
                    y=bottom-height*v/(self.max_r or 1)
                    p.extend(((x0+dx*i,y),(x0+dx*(i+1),y)))
                p.append((x0+dx*n,bottom))
                s.poly(p,'#79a8ad',g=3)
            if peak:
                for i,v in enumerate(vals):
                    if v and (gap or v==peak):
                        h=height*v/self.max_r
                        s.r(x0+i*dx+gap*.5,bottom-h,dx-gap,h,BLUE if v==peak else '#79a8ad',g=3)
            if self.h>165:
                txt((x0+x1)*.5,bottom+25,t('峰强 ','Max ')+_trim(peak)+' mm/h',15,BLUE,True,'middle',181)
        s.line([(LEFT,BOTTOM),(RIGHT,BOTTOM)],INK,1.6,2)

    def verdict(self,c):
        t=self.t
        if not c:return t('无结果','No result'),SUB
        why=c.get('reason')
        if why=='worse':return t('径流增加','Increase'),RUST
        if why=='no_gain':return t('无明显改善','No gain'),AMBER
        if not c['clear']:
            return (t('溢流加重','Flooding') if c.get('nodes') else t('水力未过','Hydraulic')),RUST
        if not c['pass_goal']:return t('未达标','Below'),AMBER
        return t('通过','Pass'),GREEN

    def flags(self,cell,bar_width):
        """Locate the exact decision in this layout, without borrowing another node."""
        if not cell:return []
        t=self.t
        nodes=cell.get('nodes') or []
        if not cell.get('clear') and nodes:
            suffix=f' +{len(nodes)-1}' if len(nodes)>1 else ''
            lines=[str(nodes[0])+suffix]
            for entry in cell.get('node_values') or []:
                if entry.get('id')!=nodes[0]:continue
                a=(entry.get('base') or {}).get('peak')
                b=(entry.get('design') or {}).get('peak')
                if _num(a) and _num(b) and b>a:
                    lines.append(t('峰值 +','Peak +')+_trim(b-a,5)+' '+self.flow)
                break
            return lines
        if not cell.get('clear') or cell.get('pass_goal'):return []
        lines=[]
        for k,goal in enumerate(self.goals):
            v=cell.get(self.keys[k])
            lo,hi=self.limits[k]
            if goal>0 and _num(v) and v<goal and bar_width*(goal-v)/(hi-lo)<=2:
                name=t('削峰','Peak') if k==0 else t('减量','Vol.')
                lines.append(name+' <'+_trim(goal,7)+'%')
        return lines

    def metric(self,a,mid,w,v,goal,cell,k,digits):
        s=self.s;txt=self.label
        valid=_num(v)
        color=((GREEN,BLUE)[k] if v>=goal or (not goal and k==1) else AMBER) if valid else SUB
        size=23 if self.h<105 else 28
        if self.cols==1:size+=3
        txt(a,mid-1,_pct(v,goal,digits),size,INK if valid else SUB,True,width=w)
        y=mid+11
        if valid:
            lo,hi=self.limits[k]
            width=max(18,w-6)
            pos=lambda q:a+width*(q-lo)/(hi-lo)
            s.r(a,y,width,5,'#d5e0dc',g=4)
            if v:s.r(pos(min(0,v)),y,abs(pos(v)-pos(0)),5,color,g=4)
            else:s.circle(pos(0),y+2.5,2.2,color,g=4)
            if lo<0:s.line([(pos(0),y-1),(pos(0),y+6)],SUB,1,4)
            if goal>0:
                xx=pos(goal)
                s.line([(xx,y-3),(xx,y+8)],PAPER,3.8,4)
                s.line([(xx,y-3),(xx,y+8)],INK,1.5,4)
        if self.cols==1 and cell:
            txt(a+w-6,mid-2,_pair(cell,k,self.flow),17,SUB,False,'end',w-180)

    def options_body(self):
        s=self.s;txt=self.label;t=self.t
        if not self.cols:
            x=(DIV+RIGHT)/2
            s.r(DIV,TOP+1,RIGHT-DIV,BOTTOM-TOP-2,'#f1f5f0',g=3)
            txt(x,(TOP+BOTTOM)/2,t('无可显示的对照方案','No layouts available for comparison'),26,SUB,True,'middle')
            return
        for i,o in enumerate(self.options):
            x=DIV+i*self.w;edge=x+self.w;col=ACCENT[i]
            s.line([(x,185),(x,BOTTOM)],GRID,1,2)
            start=x+19;end=edge-19
            check_w=103 if self.cols==3 else 129
            pitch=(self.w-30-check_w)*.5
            txt(start,208,f'{i+1:02d}',23,col,True)
            txt(start+41,208,t(*KINDS[o['kind']]),21,INK,True,width=self.w-194)
            txt(end,207,_trim(o['area_m2'],2)+' m²',17,INK,True,'end',width=126)
            role=t(*ROLE.get(o.get('role'),ROLE['alternative']))
            passed=sum(bool(c and c['clear'] and c['pass_goal']) for c in o['cells'])
            role+=t(f'  ·  通过 {passed}/{len(self.events)} 场',f'  ·  {passed}/{len(self.events)} passed')
            txt(start,232,role,15,col,True,width=self.w-190)
            txt(end,232,o['id'],13,SUB,False,'end',width=143)
            txt(start,257,t('削峰 %','Peak cut %'),15,SUB,True,width=pitch-5)
            txt(start+pitch,257,t('减量下限 %','Vol. cut* %'),15,SUB,True,width=pitch-5)
            if self.cols==1:
                for k,title in enumerate((t('现状 → 方案峰值','Peak flow'),t('现状 → 方案总量','Runoff volume'))):
                    txt(start+pitch*(k+1)-24,257,title,15,SUB,True,'end',width=223)
            txt(end,257,t('逐场核查','Check'),15,SUB,True,'end')
            for j,cell in enumerate(o['cells']):
                mid=TOP+self.h*(j+.5)
                details=self.h>=116 and self.cols>=2
                number_y=mid-(45 if self.h>=164 else 27) if details else mid
                for k,(field,goal) in enumerate(zip(self.keys,self.goals)):
                    a=start+pitch*k
                    self.metric(a,number_y,pitch-18,cell.get(field) if cell else None,goal,cell,k,self.digits[i][k])
                label,c=self.verdict(cell)
                notes=self.flags(cell,pitch-24)
                status_y=number_y+6-9*len(notes)
                txt(end,status_y,label,17 if notes else 18,c,True,'end',width=check_w-14)
                for line,z in enumerate(notes,1):
                    full=len(notes)==2
                    txt(end,status_y+line*(18 if full else 21),z,14 if full else 15,
                        c,False,'end',check_w-3)
                # The end mark repeats a verdict in shape and colour.
                if c==GREEN:
                    sx=end-min(82,_ems(label,True)*18)-18
                    s.line([(sx-8,number_y),(sx-4,number_y+4),(sx+4,number_y-6)],GREEN,2.3,5)
                elif c==RUST:
                    s.r(edge-7,number_y-14,3,28,RUST,g=5)
                if details and cell:
                    for k,name in enumerate((t('峰值','Peak flow'),t('总量','Volume'))):
                        y=number_y+49+k*24
                        txt(start,y,name,15,SUB)
                        txt(end,y,_pair(cell,k,self.flow),16,INK,False,'end',self.w-130)
                    if self.h>=164:
                        y=number_y+102
                        if _num(cell.get('volume_pct')):
                            txt(start,y,t('报告减量 ','Vol. cut ')+_pct(cell['volume_pct'])+'%',14,SUB,width=(self.w-44)*.5)
                        if _num(cell.get('nc_pct')):
                            txt(end,y,t('未收敛 ','Non-conv. ')+_trim(cell['nc_pct'])+'%',14,SUB,False,'end',(self.w-44)*.5)

    def insight(self):
        """Illustrate close calls without replacing the upstream check."""
        t=self.t
        limits=[]
        flood=[]
        rounded=[]
        for idx,o in enumerate(self.options,1):
            for j,c in enumerate(o['cells'],1):
                if not c:continue
                tag=t(f'{idx:02d} 案 R{j:02d}',f'Layout {idx:02d} R{j:02d}')
                for k,(key,g) in enumerate(zip(self.keys,self.goals)):
                    v=c.get(key)
                    if g>0 and _num(v) and c.get('clear'):
                        limits.append((v>=g,abs(v-g),tag,k,v,g))
                a,b=c.get('volume_pct'),c.get('lower_pct')
                if _num(a) and _num(b):rounded.append((a-b,tag,a,b))
                for item in c.get('node_values') or []:
                    base,design=item.get('base') or {},item.get('design') or {}
                    a,b=base.get('peak'),design.get('peak')
                    if _num(a) and _num(b) and b>a and item.get('id') in (c.get('nodes') or []):
                        flood.append((b-a,tag,str(item['id']),a,b))
        out=[]
        if limits:
            _,_,tag,k,v,g=min(limits)
            value=t('削峰','peak cut') if k==0 else t('减量下限','volume cut*')
            symbol=' < ' if v<g else ' ≥ '
            exact=_pct(v,g)
            if not exact.startswith('<'):
                exact=_trim(v,5) if not (v<g and float(_trim(v,5))>=g) else exact
                out.append(f'{tag}    {value}  {exact}%{symbol}{_trim(g,7)}%')
        if flood:
            _,tag,node,a,b=max(flood)
            if len(node)<=24:
                label=t('溢流峰值','peak flooding')
                out.append(f'{tag}    {node} {label}  {_trim(a,5)} → {_trim(b,5)} {self.flow}')
        elif rounded:
            _,tag,a,b=max(rounded)
            out.append(tag+t(f'    报告减量 {_trim(a,4)}%，下限 {_trim(b,4)}%',
                          f'    Volume cut {_trim(a,4)}%, lower bound {_trim(b,4)}%'))
        return '     /     '.join(out)

    def summary(self):
        txt=self.label;s=self.s;t=self.t
        top=862
        s.r(LEFT,top,RIGHT-LEFT,147,'#e7efea',g=2)
        s.r(LEFT,top,DIV-LEFT,147,INK,g=6)
        title=t('逐案看最低值','Lowest values by layout') if self.cols!=1 else t('各指标的高低值','Range by metric')
        txt(LEFT+19,top+38,title,22,PAPER,True,width=414)
        txt(LEFT+19,top+69,t('R 为场次编号，两个最低值可能来自不同场次。',
                            'The two minima may come from different storms.'),15,'#e0ece7',width=415)
        txt(LEFT+19,top+96,t('现状 → 方案    地表径流峰值及报告总量',
                           'Baseline → layout    Peak flow and reported volume'),15,'#e0ece7',width=415)
        cells=[v for opt in self.options for v in opt['cells']]
        valid=[v['nc_pct'] for v in cells if v and _num(v.get('nc_pct'))]
        missing=sum(not c for c in cells)
        tail=t('仅统计有结果的场次','Available results only') if missing else t('按原始精度判定','Decisions use unrounded figures')
        txt(LEFT+19,top+123,tail,15,'#bddbcf',True,width=407)
        for i,o in enumerate(self.options):
            x=DIV+i*self.w
            if i:s.line([(x,top+12),(x,top+135)],'#becec6',1.3,6)
            for k,(key,goal) in enumerate(zip(self.keys,self.goals)):
                a=x+18+self.w*k*.5
                w=self.w*.5-27
                items=[(cell[key],j) for j,cell in enumerate(o['cells']) if cell and _num(cell.get(key))]
                m,row=min(items) if items else (None,None)
                name=t('削峰','Peak cut') if k==0 else t('减量下限','Vol. cut*')
                if self.cols==1:
                    name=t('最低','Min. ')+name
                    if k:s.line([(a-18,top+13),(a-18,top+135)],'#becec6',1.3,6)
                txt(a,top+32,name+(f'    R{row+1:02d}' if items else ''),16,SUB,True,width=w)
                color=SUB if not items else (GREEN,BLUE)[k] if m>=goal or (not goal and k==1) else AMBER
                txt(a,top+78,_pct(m,goal,self.digits[i][k])+'%' if items else '—',30,color,True,width=w)
                if items:
                    pair=_pair(o['cells'][row],k,self.flow)
                    txt(a,top+109,pair,15,INK,width=w)
                    if self.h>=105 or self.cols<3:
                        e=self.events[row]
                        txt(a,top+132,self.rain_name(e),14,SUB,width=w)
                    if self.cols==1:
                        # A second, independent comparison: extreme values for
                        # this layout, with the event of each endpoint.
                        peak,idx=max(items,key=lambda p:p[0])
                        b=a+w*.57
                        txt(b,top+32,t('最高值','Highest')+f'    R{idx+1:02d}',16,SUB,True,width=w*.4)
                        txt(b,top+78,_pct(peak,goal,self.digits[i][k])+'%',26,INK,True,width=w*.4)
                        txt(b,top+109,_pair(o['cells'][idx],k,self.flow),15,INK,width=w*.4)
                        txt(b,top+132,self.rain_name(self.events[idx]),14,SUB,width=w*.4)
        if not self.cols:txt((DIV+RIGHT)/2,top+86,'—',25,SUB,True,'middle')
        sample=_span(self.d['report_s'])
        scale=t('条长在同一指标内可比，黑线标正目标。','Bars share a scale per metric. Ticks mark positive targets. ') if max(self.goals)>0 else (
              t('条长在同一指标内可比。零目标仍需有可辨改善。','Each metric has one scale. Zero targets still require measurable gains. '))
        captions=[scale+t('按 '+sample+' 间隔读取系统地表径流峰值。减量下限只扣除两份报告的舍入余量。',
                          'Peak runoff uses '+sample+' samples. * The volume cut is a lower bound allowing only for report rounding.'),
                  t('两项指标达标仍需通过水力核查。','Both targets and hydraulic checks must pass. ')]
        failed=len(self.d.get('failures') or [])
        if failed:captions[1]+=t(f'共有 {failed} 次计算失败。',f'{failed} failed runs. ')
        if valid:
            captions[1]+=t('表内方案未收敛步占比最高 ','Maximum reported non-convergence rate shown here is ')+_trim(max(valid),5)+'%'
            captions[1]+=t('，建议复核水力时步和节点过程。','. Check the hydraulic time step and node series.') if max(valid)>0 else t('。','.')
        else:captions[1]+=t('未提供未收敛步占比。','No non-convergence rate supplied.')
        if self.grid:
            captions[0]=scale+t('各场按原日期独立对照，系统地表径流按 '+sample+' 间隔取峰值。减量下限只扣除报告舍入余量。',
                'Each run uses its source dates. Peak runoff uses '+sample+' samples. * Volume cut allows for report rounding only.')
            captions.append(t('逐小时格点再分析不能代替站点实测。末段零降雨来自原序列，不能证明退水完成。不能推断小时内雨峰、重现期或管网安全。',
                'Grid reanalysis cannot replace station data. Source zeros do not prove full drainage. No inference of sub-hourly rain peaks, return periods or network safety.'))
        elif any(e['code']=='custom' for e in self.events):
            captions.append(t('原始为模型输入，自定义为外部序列。请核对时段、单位与来源。本表不用于推断重现期、达标概率或管网安全。',
                'Check the source, timing and units of custom rainfall. These comparisons cannot establish a return period, probability of success or network safety.'))
        else:
            captions.append(t('本表只比较所选雨型。原始为模型输入，变体为合成试验。不能据此推断重现期、达标概率或管网安全。',
                            'Only the selected storms were tested. An input storm and its synthetic variants cannot establish a return period, probability of success or network safety.'))
        rows=[(t('判读','Reading'),captions[0],SUB),
              (t('核查','Checks'),captions[1],RUST if valid and max(valid)>0 else SUB),
              (t('适用范围','Scope'),captions[2],SUB)]
        insight=self.insight()
        if insight:rows.insert(0,(t('读数示例','Detail'),insight,INK))
        for j,(tag,caption,color) in enumerate(rows):
            y=1043+33*j if len(rows)==4 else 1053+39*j
            txt(LEFT,y,tag,16,INK,True,width=95)
            txt(LEFT+109,y,caption,16,color,j==0 and bool(insight),width=RIGHT-LEFT-110)

    def compose(self):
        self.header()
        self.rain()
        self.options_body()
        self.summary()
        return self.s


def overview(report,lang='zh'):
    """Return a regular A3 sheet, preserving vectors and the editable 07 Type group."""
    return _Page(report,lang).compose()

