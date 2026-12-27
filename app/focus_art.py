"""Read-only A3 plate for a Flowline.focus/1 review. No scoring or simulation."""
from pathlib import Path
from math import isfinite
from hydraulic_qa import node_rate_digits, node_rate_quantum

from node_context import _map, _label_slot, _inside
from node_plate import BLUE, GREEN, GRID, INK, MUTED, PALE, PAPER, WARM, _show, _scale
from storm_plate import _ems, _num, _safe, _trim, UNIT
from sheet import Sheet, pdf_book
from native_psd import save_editable_psd


L, R, DIV, X = 52, 1628, 598, 632
SLATE = '#e7edea'
RUST = '#b83e27'
GOLD = '#ebc379'
VIOLET = '#dbd5ee'
MINT = '#d4e9df'
ORANGE = '#a44c1b'
HATCH = '#895e25'
SAND = '#f7ecd6'
PLOT = {'deseal': ('#bcd5e8', BLUE), 'rg': ('#a7d7c1', GREEN)}
STATUS = {
    'stopped': ('提前淘汰', 'Stopped'), 'incomplete': ('缺项', 'Incomplete'),
    'failed': ('未通过', 'Failed'), 'unstable': ('结果变化', 'Sensitive'),
    'insufficient': ('步长不足', 'One limit'), 'unresolved': ('难分辨', 'Unresolved'),
    'review': ('复核收敛', 'Check solver'), 'consistent': ('筛查一致', 'Consistent'),
}
RAIN = {
    'record': ('原雨', 'Original'), 'reverse': ('逆序', 'Reversed'),
    'front': ('前峰', 'Early peak'), 'back': ('后峰', 'Late peak'),
    'flat': ('均匀', 'Uniform'), 'high': ('增雨', 'Higher'),
    'low': ('减雨', 'Lower'),
}


def _pair_key(d):
    return d.get('layout'), d.get('route'), d.get('step'), d.get('event')


def _measures(option):
    totals = {}
    for r in option.get('rows', []):
        method = r.get('method') or option['kind']
        if method in PLOT and _num(r.get('area_m2')):
            totals[method] = totals.get(method, 0) + r['area_m2']
    return totals


def _area(v):
    return _trim(round(v, 2), 2) if _num(v) and v >= .01 else _trim(v, 3)


def _bins(values, count=26):
    """Peak in each time bin. Never interpolate or plot averages as rain data."""
    n = len(values)
    count = min(n, count)
    return [max(values[j*n//count:(j+1)*n//count]) for j in range(count)]


def _status(d, issue):
    if not d:
        return 'error' if issue else 'missing'
    if d['passed']:
        return 'pass'
    flags = {v.get('source') for v in d.get('flags', [])}
    if 'RPT' in flags:
        return 'rpt'
    if 'OUT' in flags:
        return 'out'
    return 'other'


def _tiny(d):
    return d and (d.get('at_resolution') or 0 < abs(d['difference']) <= node_rate_quantum(d.get('unit')) + 1.e-8)


class _Board:
    def __init__(self, text, report, lang):
        self.r = r = report
        self.en = lang == 'en'
        self.node = _safe(r['node'])
        self.events, self.options = r['events'], r['options']
        self.steps = [tuple(pair) for pair in r['settings']]
        self.n, self.m, self.k = len(self.options), len(self.events), len(self.steps)
        self.digits=node_rate_digits(r['flow'])
        self.tick=str(node_rate_quantum(r['flow']))
        self.unit = _safe(r.get('unit') or UNIT.get(r['flow'], r['flow']))
        if not (1 <= self.n <= 7 and 2 <= self.m <= 8 and 1 <= self.k <= 4):
            raise ValueError('复核矩阵大小异常 / Invalid review dimensions')
        self.codes = [a['id'] for a in self.options]
        self.id = r.get('default') or self.codes[0]
        self.index = self.codes.index(self.id)
        self.option = self.options[self.index]
        self.area = _measures(self.option)
        self.summary = {q['layout']: q for q in r['summary']['items']}
        self.data = {_pair_key(row): row['result'] for row in r['data']}
        self.errors = {_pair_key(row) for row in r.get('issues', [])}
        allowed = {(code,a,b,j) for code in self.codes for a,b in self.steps for j in range(self.m)}
        if (len(self.data) != len(r['data']) or not set(self.data) <= allowed or
                len(self.summary) != self.n or len(allowed) != self.m*self.n*self.k):
            raise ValueError('配对重复或超出范围 / Duplicate or unmatched comparison')
        self.selected = [self.data.get((self.id,*self.steps[-1],j)) for j in range(self.m)]
        self.cases = [q for q in self.data.values() if q]
        self.check_conv = any(item.get('convergence_warning') for item in self.summary.values())
        self.total = len(allowed)
        self.sep = 649 + (7-self.n)*26
        self.sheet = Sheet(self.t('节点溢流复核','Node flooding review') + ' / ' + self.node)
        self.sheet.groups = type(self.sheet.groups)(zip(('01 Paper', '02 Grid', '03 Catchments',
            '04 Network', '05 Layout', '06 Comparisons', '07 Type'), self.sheet.groups.values()))
        # _map reads the original coordinate, polygon and link sections only.
        self.geom = _map({'node': self.node, 'network': {'base': {'node': self.node, 'links': []}}}, text)

    def t(self, zh, en):
        return en if self.en else zh

    def txt(self, x, y, value, size=16, color=INK, bold=False, align='start', w=None):
        value = _safe(value)
        if not value:
            return
        if w:
            size = max(13, min(size, int(w*.985/max(.01, _ems(value, bold)))))
            if size*_ems(value, bold) > w:
                value = value[:int(w/3)]
                while value and _ems(value+'…', bold)*size > w:
                    value = value[:-1]
                value += '…'
        self.sheet.text(x, y, value, size, color, bold, align)

    def intro(self):
        s,t,txt = self.sheet,self.t,self.txt
        s.r(0,0,1680,1188,PAPER,g=1)
        for i,h in enumerate((6,12,21,15,8)):
            s.r(L+i*5,47-h,3.5,h,BLUE if i == 2 else GREEN,g=3)
        txt(87,47,'FLOWLINE    /    NODE REVIEW     ·     '+self.r.get('source_sha256','')[:10],16,GREEN,True)
        txt(R,47,t('动态波     /     配对复核     ·     仅供筛查，请勿直接采用',
                   'Dynamic wave    /    Paired review    ·    Screening only. No automatic adoption.'),16,MUTED,False,'end',820)
        title = t('逐场复核节点溢流','Node flooding across storms')
        if self.r.get('geometry_review'):
            title=t('轮廓已改绘 · 水文未重算','Edited layout · no new simulation')
        txt(L,101,title+'    /    '+self.node,38,INK,True,w=977)
        incomplete = len(self.cases) < self.total
        passing = sum(all(self.data.get((code,a,b,j),{}).get('passed')
                          for a,b in self.steps for j in range(self.m)) for code in self.codes)
        label = t('通过全部配对筛查','passed every paired screen')
        no_signal = passing>0 and not any(it.get('status') in ('review','consistent') for it in self.summary.values())
        if not self.cases:
            head = t('暂无有效配对','No valid pairs')
        elif incomplete and not passing:
            head = t('尚无全组通过的方案','No layout passed all groups')
        else:
            head = f'{passing} / {self.n}   '+label
        if no_signal:head=t('达到门槛，节点改善尚不明确','Thresholds met · node benefit unclear')
        txt(R,101,head,30,WARM if not passing or incomplete or self.check_conv or no_signal else GREEN,True,'end',550)
        name = t('重点方案','Focus layout')+f'   {self.index+1:02}    /    '+self.id
        areas = '     +     '.join(k+'  '+_area(self.area[m])+' m²' for m,k in
                 [('deseal',t('去硬化','Depaving')), ('rg',t('雨水花园','Rain gardens'))] if m in self.area)
        txt(L,143,name+('     ·     '+areas if areas else ''),17,MUTED,True,w=922)
        nt = t(f'{self.n} 案 × {self.m} 场 × {self.k} 组设置   ·   已核 {len(self.cases)} / {self.total} 对',
               f"{self.n} layout{'s' if self.n>1 else ''} × {self.m} storms × {self.k} setting{'s' if self.k>1 else ''}   ·   {len(self.cases)} / {self.total} pairs checked")
        txt(R,143,nt,17,WARM if incomplete else MUTED,True,'end',619)
        s.line([(L,166),(R,166)],INK,1.8,2)
        s.line([(DIV,187),(DIV,self.sep-21)],GRID,1.3,2)

    def location(self):
        s,t,txt = self.sheet,self.t,self.txt
        g = self.geom
        if not g:
            return self.without_plan()
        node = self.node.casefold()
        rows = self.option.get('rows', [])
        methods = {row['id'].casefold():row.get('method') or self.option['kind'] for row in rows}
        txt(L,205,t('01    重点方案与关注点','01    Location and layout'),23,INK,True,w=390)
        txt(DIV-26,205,'INP    /    +Y ↑',15,MUTED,True,'end',116)
        direct = [q[0] for q in g['params'].values() if len(q)>2 and q[2].casefold()==node]
        label = (t('直接汇入该点的分区','Draining directly to node')+'    '+', '.join(direct)) if direct else (
                t('按原模型坐标等比例绘制','Drawn to scale from model coordinates'))
        txt(L,235,label,16,MUTED,w=517)
        top,bottom=254,self.sep-84
        left,right=L,DIV-26
        xl,yl,xr,yr=g['extent']
        k=min((right-left-35)/(xr-xl or 1.e-15),(bottom-top-32)/(yr-yl or 1.e-15))
        def pt(pair):
            return (left+right)/2+(pair[0]-(xl+xr)/2)*k, (top+bottom)/2-(pair[1]-(yl+yr)/2)*k
        rings={key:[pt(p) for p in r] for key,r in g['rings'].items()}
        coords={key:pt(p) for key,p in g['coords'].items()}
        busy=[]
        def clear(box):
            a,b,c,d=box
            return (left<a and top<b and c<right and d<bottom and not any(
                min(c,x2)+2>max(a,x1) and min(d,y2)+2>max(b,y1) for x1,y1,x2,y2 in busy))
        for key,ring in sorted(rings.items(),key=lambda kv:kv[0] in methods):
            fill=PLOT.get(methods.get(key),('#e2ece5',None))[0]
            s.poly(ring,fill,PAPER,2.1,3)
        for v in g['links'].values():
            near=v[0]==g['coords'][node] or v[-1]==g['coords'][node]
            s.line([pt(p) for p in v],INK if near else '#608980',2.9 if near else 1.4,4)
        # Parts are stored in metres, including for a map originally in feet.
        geo=self.option.get('layout') or {}
        scale=geo.get('map_scale')
        footprints=0
        if _num(scale) and scale>0:
            for r in geo.get('rows', []):
                key=r['id'].casefold()
                if key not in rings or methods.get(key) not in PLOT:
                    continue
                for part in r.get('parts', []):
                    shape=[pt((x/scale,y/scale)) for x,y in part.get('xy',[])]
                    if len(shape)<3 or not all(isfinite(x+y) and left<x<right and top<y<bottom for x,y in shape):
                        continue
                    s.poly(shape,PLOT[methods[key]][1],PAPER,.7,5)
                    footprints+=1
                    xmin,ymin=map(min,zip(*shape));xmax,ymax=map(max,zip(*shape))
                    busy.append((xmin,ymin,xmax,ymax))
        for name,(x,y) in coords.items():
            if name!=node:
                s.circle(x,y,3.3,PAPER,INK,1.1,5)
                busy.append((x-4,y-4,x+4,y+4))
        x,y=coords[node]
        s.circle(x,y,8,WARM,PAPER,2,5)
        busy.append((x-9,y-9,x+9,y+9))
        w=min(146,_ems(self.node,True)*17+13)
        found=False
        for dy in (22,-22,44,-44,0):
            if found:
                break
            for sign in (1,-1):
                u=x+sign*(38+w/2);v=y+dy
                tile=(u-w/2,v-13,u+w/2,v+13)
                if clear(tile):
                    s.line([(x,y),(x+sign*25,v),(u,v)],WARM,1.7,5)
                    s.r(tile[0],tile[1],w,26,PAPER,g=5)
                    txt(u,v+6,self.node,17,WARM,True,'middle',w-7)
                    busy.append(tile);found=True
                    break
        for key in methods:
            if key not in rings:
                continue
            title=g['subs'][key]
            w=_ems(title,True)*17+9
            if w>136:
                continue
            slot=_label_slot(rings[key],w,25,clear)
            if slot:
                x,y=slot
                busy.append((x-w/2,y-13,x+w/2,y+13))
                txt(x,y+6,title,17,INK,True,'middle')
                continue
            # Label small zones on the outside. Keep a real interior point for
            # the leader and never hide a tiny footprint with the text.
            ring=rings[key]
            slot=_label_slot(ring,4,4,clear)
            if not slot or len(ring)>500:
                continue
            x,y=slot
            for sign in ((-1,1) if x<(left+right)/2 else (1,-1)):
                placed=False
                for offset in (28,41,57,74):
                    u=x+sign*(offset+w/2)
                    for v in (y,y-18,y+18,y-34,y+34):
                        box=(u-w/2,v-12,u+w/2,v+12)
                        if not clear(box) or any(_inside(ring,u+i*w/2,v+j*11) for i in (-1,0,1) for j in (-1,0,1)):
                            continue
                        stop=u-sign*w/2
                        if any(not clear((a-1,b-1,a+1,b+1)) for a,b in
                               ((x+(stop-x)*j/10,y+(v-y)*j/10) for j in range(1,10))):
                            continue
                        s.line([(x,y),(stop,v)],INK,1.1,5)
                        s.r(box[0],box[1],w,24,PAPER,g=5)
                        txt(u,v+5,title,16,INK,True,'middle')
                        busy.append(box);placed=True
                        break
                    if placed:
                        break
                if placed:
                    break
        yy=self.sep-56
        for a,method,label in ((L,'deseal',t('去硬化','Depaving')),(220,'rg',t('雨水花园','Rain garden'))):
            names=[row['id'] for row in rows if methods.get(row['id'].casefold())==method]
            if len(names)==1 and len(names[0])<=5:
                label=names[0]+'    '+label
            s.r(a,yy-13,19,15,PLOT[method][0])
            if footprints:
                s.r(a+5,yy-10,9,9,PLOT[method][1])
            txt(a+29,yy,label,16,INK,True,w=132)
        s.circle(413,yy-6,6,WARM,g=6)
        txt(430,yy,t('关注节点','Focus node'),16,INK,True,w=134)
        note=t('浅色为所在分区，深色为候选位置。图示不表示积水。','Pale areas host the dark footprints. No inundation is mapped.') if footprints else (
             t('浅色仅示措施所在分区，不代表改造范围或积水。','Tinted areas locate measures, not their extent or ponding.'))
        if not rings:
            note=t('无分区边界，仅示可定位的节点与连接。','No boundaries. Only known nodes and links are shown.')
        txt(L,self.sep-23,note,15,MUTED,w=518)

    def without_plan(self):
        s,t,txt=self.sheet,self.t,self.txt
        txt(L,205,t('01    重点方案的峰值范围','01    Focus layout by setting'),23,INK,True,w=515)
        txt(L,235,t('定位数据不足，改列各设置的跨场最大值。','No usable location. Maxima across storms are shown.'),16,MUTED,w=511)
        labels=(t('水力 / 保存','Route / save'),t('现状','Base'),t('方案','Layout'),t('通过','Passed'))
        for x,a,q,w in zip((L,300,435,566),('start','end','end','end'),labels,(130,103,119,112)):
            txt(x,286,q,16,MUTED,True,a,w)
        s.line([(L,300),(568,300)],GRID,1.4,2)
        for j,(a,b) in enumerate(self.steps):
            vals=[self.data.get((self.id,a,b,i)) for i in range(self.m)]
            y=300+(j+.5)*(self.sep-485)/self.k
            complete=all(vals)
            txt(L,y+7,f'{a:g} / {b:g} s',18,INK,True,w=133)
            for x,field in ((300,'from_node'),(435,'to_node')):
                val=max(q[field] for q in vals) if complete else None
                txt(x,y+7,_show(val,self.digits),19,INK,False,'end',112)
            yes=sum(bool(q and q.get('passed')) for q in vals)
            txt(566,y+7,f'{yes} / {self.m}',18,GREEN if yes==self.m else WARM,True,'end',101)
        s.line([(L,self.sep-184),(568,self.sep-184)],GRID,1.4,2)
        msg=t('仅完整组显示最大值，前后最高值未必来自同一场。','Maxima require all storms and may occur in different events.')
        txt(L,self.sep-151,self.unit+'    /    '+msg,15,MUTED,w=518)
        for i,(method,title) in enumerate((('deseal',t('去硬化','Depaving')),('rg',t('雨水花园','Rain gardens')))):
            y=self.sep-93+i*48
            s.r(L,y-14,16,16,PLOT[method][0])
            txt(L+28,y,title,16,INK,True,w=123)
            names=[str(r['id']) for r in self.option.get('rows',[]) if (r.get('method') or self.option['kind'])==method]
            txt(219,y,', '.join(names) or '—',17,MUTED,w=344)

    def storm(self):
        s,t,txt=self.sheet,self.t,self.txt
        a,b=self.steps[-1]
        txt(X,205,t('02    逐场对照溢流峰值','02    Flooding peaks by storm'),23,INK,True,w=438)
        txt(R,205,t(f'水力上限 {a:g} s     保存间隔 {b:g} s',f'Routing limit {a:g} s    Save every {b:g} s')+
                   '     /     RPT    '+self.unit,16,MUTED,True,'end',533)
        grid=any(e.get('grid') for e in self.events)
        rain=[_bins(e['values']) for e in self.events]
        top=max((max(v,default=0) for v in rain),default=0)
        legend=t('蓝柱为分箱最大雨强，统一上限','Rain bars show bin maxima. Common peak')+'  '+_trim(top)+' mm/h'
        if grid:
            legend=t('小时格点 UTC+8，小时内短峰未知。柱高上限 ','Hourly grid UTC+8. Subhourly peaks unknown. Scale ')+_trim(top)+' mm/h'
        txt(X,236,legend,15,MUTED,w=545)
        txt(R,236,t('峰值差 = 本场方案 − 本场现状','Difference = layout − base for each storm'),16,MUTED,False,'end',432)
        x0,x1=930,1280
        ymax=max((max(q['to_node'],q['from_node']) for q in self.selected if q),default=0)
        scale=_scale(ymax)
        chart_top=284;bottom=self.sep-96
        for pos,word in ((X,t('场次','Storm')),(808,t('雨型','Rain')),(1396,t('现状','Base')),
                        (1512,t('方案','Layout')),(R,t('峰值差','Change'))):
            txt(pos,270,word,15,MUTED,True,'start' if pos<1100 else 'end')
        def px(v):
            return x0+(x1-x0)*v/scale
        for j in range(5 if ymax else 1):
            val=scale*j/4
            x=px(val)
            txt(x,270,_trim(val,4),14,MUTED,False,'middle',78)
            s.line([(x,chart_top),(x,bottom)],GRID,1,3)
        if not ymax:
            no_data=t('无有效配对','No available pairs') if not any(self.selected) else t('报告峰值均为零','All reported peaks are zero')
            txt((x0+x1)/2,270,no_data,15,MUTED,False,'middle',255)
        pos={i:q['difference'] for i,q in enumerate(self.selected) if q and not _tiny(q) and q['difference']>0}
        neg={i:q['difference'] for i,q in enumerate(self.selected) if q and not _tiny(q) and q['difference']<0}
        up=max(pos,key=pos.get) if pos else None
        down=min(neg,key=neg.get) if neg else None
        for i,(e,d) in enumerate(zip(self.events,self.selected)):
            h=(bottom-chart_top)/self.m
            y=chart_top+(i+.5)*h
            if i in (down,up):
                s.r(X-10,y-h/2+1.7,R-X+20,h-3.4,'#e1f0e8' if i==down else '#fae7dc',g=2)
            elif h>58:
                s.line([(X,y+h/2),(R,y+h/2)],SLATE,1,2)
            txt(X,y+5,f'{i+1:02}',15,MUTED,True)
            name=e.get('name') or RAIN.get(e['code'],(e['code'],)*2)[int(self.en)]
            if e.get('grid'):
                name=e['grid']['label'].replace('T',' ')
            txt(X+32,y+6,name,17,INK,i in (down,up),w=132)
            vals=rain[i]
            height=min(44,h*.66)
            x=809
            s.line([(x,y+height*.5),(x+92,y+height*.5)],'#aabfcb',.7,3)
            for k,v in enumerate(vals):
                if v<=0 or top<=0:
                    continue
                jh=height*v/top
                width=92/len(vals)
                z=min(12,width*.78)
                s.r(x+(k+.5)*width-z*.5,y+height*.5-jh,z,jh,BLUE,g=6)
            if not d:
                err=(self.id,a,b,i) in self.errors
                s.line([(x0,y),(x1,y)],GRID,1.1,4)
                txt(R,y+6,t('试算异常','Run error') if err else t('无配对记录','Pair unavailable'),
                    16,WARM if err else MUTED,True,'end',280)
                continue
            delta=d['difference']
            col=HATCH if _tiny(d) else WARM if delta>0 else GREEN if delta<0 else MUTED
            x,z=px(d['from_node']),px(d['to_node'])
            s.line([(x0,y),(x1,y)],GRID,1,3)
            s.line([(x,y),(z,y)],col,3,6)
            s.circle(x,y,6.9,PAPER,INK,2.1,6)
            s.circle(z,y,4.9,col,PAPER,.9,6)
            for x,v in ((1396,d['from_node']),(1512,d['to_node']),(R,delta)):
                txt(x,y+6,_show(v,self.digits,x==R),18,col if x==R else INK,x==R,'end',108)
        y=self.sep-62
        for x,title,c in ((X+6,t('现状','Base'),None),(742,t('降低','Lower'),GREEN),(848,t('升高','Higher'),WARM),
                          (963,t('不变','Equal'),MUTED),(1063,t('末位差','Last digit'),HATCH)):
            s.circle(x,y-5,5.5,c or PAPER,c or INK,2,6)
            txt(x+15,y,title,15,MUTED,False,w=92)
        txt(R,y,t('同场比较，各自取峰','Peaks may occur at different times.'),15,MUTED,False,'end',399)
        parts=[]
        for i in (down,up):
            if i is not None:
                val=self.selected[i]['difference']
                parts.append(t(f'第 {i+1:02} 场',f'Storm {i+1:02}')+'   '+_show(val,self.digits,True)+' '+self.unit)
        if parts:
            phrase=t('本组最大升降幅','Largest changes')+'     ·     '+'     /     '.join(parts)
            if len(parts)==2:
                phrase+=t('      不同场次的变化方向相反。','     Direction varies by storm.')
            elif not all(self.selected):
                phrase+=t('      仅限已核配对。','     Checked pairs only.')
            else:
                phrase+=t('      ·      报告未列节点溢流时按零计。','     ·     A missing flood entry counts as zero.')
        elif not all(self.selected):
            phrase=t('该设置存在缺项，仅列可核配对，缺项不计零。','Unavailable pairs are left blank and never counted as zero.')
        else:
            phrase=t(f'本组差值均在 {self.tick} 以内，无法据此判定改善。',f'All changes are within {self.tick}. An improvement cannot be established.')
        txt(X,self.sep-23,phrase,17,INK,True,w=991)

    def matrix(self):
        s,t,txt=self.sheet,self.t,self.txt
        sep=self.sep
        s.line([(L,sep),(R,sep)],INK,1.7,2)
        txt(L,sep+39,t('03    哪些场次未通过筛查？','03    Which storms failed the screen?'),23,INK,True,w=548)
        txt(R,sep+39,t('各组依次标注水力上限 / 保存间隔。格内数字对应上图场次，右侧为通过数 / 总场数。',
                      'Routing limit / save interval. Cell numbers refer to storms above. Totals show passed / scheduled.'),16,
            MUTED,False,'end',1002)
        y0=sep+80
        heads=((L,t('方案','Layout'),118,'start'),(243,t('去硬化 m²','Depave m²'),89,'end'),
               (340,t('花园 m²','Garden m²'),89,'end'),(368,t('复核状态','Review'),98,'start'))
        for x,v,w,align in heads:
            txt(x,y0,v,15,MUTED,True,align,w)
        mx=488
        dx=(R+8-mx)/self.k
        # On a short schedule the spare columns carry a second comparison:
        # max RPT peak over a complete group. Never infer it from partial data.
        spare=dx-68-36*self.m
        extra=[('to_node',t('方案最大','Max layout'))] if spare>=125 else []
        if spare>=260:
            extra=[('from_node',t('现状最大','Max base'))]+extra
        if spare>=395:
            extra.append(('missing',t('缺项数','Missing')))
        if spare>=495:
            extra.append(('errors',t('异常数','Errors')))
        while extra and dx-202<125*len(extra):
            extra.pop()
        pitch=min(165,spare/len(extra),(dx-202)/len(extra)) if extra else 0
        width=min(55,(dx-68-len(extra)*pitch)/self.m)
        row_h=min(51,(996-y0-12)/self.n)
        box=min(width-3.2,row_h-6.8,35)
        start=y0+12+(996-y0-12-self.n*row_h)/2
        for i,(a,b) in enumerate(self.steps):
            ox=mx+i*dx
            hi=t('原设置','Original') if i==0 else (t('仅改保存','Save only') if a==self.steps[i-1][0] else t('水力','Routing'))
            txt(ox,y0,hi+f'     {a:g} s / {b:g} s',16,INK,True,w=dx-len(extra)*pitch-20)
            s.line([(ox-13,y0-15),(ox-13,996)],GRID,1.1,3)
            for f,(field,label) in enumerate(extra):
                x=ox+dx-25-(len(extra)-1-f)*pitch
                txt(x,y0,label+(' '+self.unit if field.endswith('_node') else ''),15,MUTED,True,'end',pitch-9)
        colors={'rpt':RUST,'out':GOLD,'pass':MINT,'other':VIOLET,'missing':SLATE,'error':SAND}
        for i,option in enumerate(self.options):
            code=option['id'];mid=start+(i+.5)*row_h
            active=i==self.index
            if active:
                s.r(L-10,mid-row_h*.5+1,R-L+20,row_h-2,'#eaf2ef',g=2)
                s.r(L-10,mid-row_h*.5+1,4,row_h-2,GREEN,g=3)
            txt(L,mid+5,f'{i+1:02}',14,GREEN if active else MUTED,True)
            txt(L+28,mid+5,code[:8],15,INK,active,w=79)
            areas=_measures(option)
            for method,x in [('deseal',243),('rg',340)]:
                txt(x,mid+5,_area(areas.get(method)),16,PLOT[method][1],active,'end',81)
            status=self.summary[code]['status']
            label=STATUS.get(status,(status,status))[int(self.en)]
            txt(368,mid+5,label,15,INK,active,w=99)
            for j,(a,b) in enumerate(self.steps):
                passes=0
                ox=mx+j*dx
                # Two storms and a single setting still share a readable group width.
                span=min(dx-68,self.m*width)
                series=[]
                errors=0
                for q in range(self.m):
                    key=code,a,b,q
                    v=self.data.get(key)
                    kind=_status(v,key in self.errors)
                    passes+=kind=='pass'
                    if v:series.append(v)
                    errors+=kind=='error'
                    x=ox+(q+.5)*span/self.m
                    fg=PAPER if kind=='rpt' else WARM if kind=='error' else MUTED if kind=='pass' else INK
                    text='—' if kind=='missing' else '×' if kind=='error' else str(q+1)
                    s.r(x-box/2,mid-box/2,box,box,colors[kind],g=6)
                    txt(x,mid+4.7,text,15,fg,True,'middle')
                    if v and v.get('exceeds'):
                        s.line([(x-box*.32,mid+box/2-2.3),(x+box*.32,mid+box/2-2.3)],fg,2,6)
                checked=any(self.data.get((code,a,b,q)) for q in range(self.m))
                txt(ox+span+8,mid+5,(str(passes) if checked else '—')+f' / {self.m}',15,INK if checked else MUTED,True,w=51)
                for f,(field,label) in enumerate(extra):
                    x=ox+dx-25-(len(extra)-1-f)*pitch
                    if field=='missing':
                        value=self.m-len(series)-errors
                    elif field=='errors':
                        value=errors
                    else:
                        value=_show(max(z[field] for z in series),self.digits) if len(series)==self.m else '—'
                    txt(x,mid+5,value,16,INK,active,'end',pitch-9)
        for x,key,label,w in [(L,'pass',t('通过','Pass'),85),(169,'rpt',t('报告触发，含同时触发','RPT, incl. RPT + OUT'),201),
                 (429,'out',t('仅采样触发','OUT only'),115),(606,'other',t('径流或上限','Runoff or cap'),152),
                 (819,'missing',t('缺项','No pair'),95),(956,'error',t('试算异常','Run error'),117)]:
            s.r(x,1018,19,19,colors[key],g=6)
            if key in ('missing','error'):
                txt(x+9.5,1033,'—' if key=='missing' else '×',14,INK,True,'middle')
            txt(x+28,1034,label,15,INK,False,w=w)
        txt(R,1034,t('下划线表示节点上限触发，红色优先于黄色。','Underline = node limit triggered. RPT takes priority.'),15,MUTED,False,'end',477)

    def notes(self):
        t,txt,s=self.t,self.txt,self.sheet
        s.line([(L,1056),(R,1056)],GRID,1.35,2)
        goal=self.r['goal'];limit=self.r.get('ceiling')
        peak=_trim(goal.get('peak_pct'),6)+'%'
        vol=_trim(goal.get('volume_pct'),6)+'%'
        cap=(t('未设上限','No node cap') if limit is None else
             t('节点不得有溢流记录','No node flood entry allowed') if not limit else
             t('节点峰值上限 ','Node cap ')+_trim(limit,6)+' '+self.unit)
        first=t(f'各场地表径流削峰 ≥ {peak}，',f'Runoff peak cut ≥ {peak}, ')
        first+=t(f'减量下限 ≥ {vol}。',f'volume cut lower bound ≥ {vol} per storm. ') if goal.get('volume_pct') else t('报告总量不得增加，减量下限仅供参考。','no reported volume increase. Lower bound for reference only. ')
        first+=cap+t('。全网报告与采样均须核查，单点峰值降低不等于全场通过。',
                     '. Network RPT and OUT checks also apply. A local drop alone cannot qualify a layout.')
        conv=[v for d in self.cases for v in d.get('convergence',[])]
        warning=self.check_conv
        nmax=max((v for v in conv if _num(v)),default=None)
        if nmax:
            v=_trim(nmax,5)+'%'
            nc=t('未收敛步比例最高 '+v+'。','Nonconverging steps reach '+v+'. ')
        elif not conv or None in conv or warning:
            nc=t('收敛信息不全。','Convergence data incomplete. ')
        else:
            nc=t('报告未显示未收敛步。','No nonconverging steps reported. ')
        second=nc+t('差值只有 '+self.tick+' '+self.unit+' 时仅为报告末位差，仍会触发筛查。细化步长不能代替实测校准。',
                    'A '+self.tick+' '+self.unit+' change is one report digit and can still trigger a screen. Finer steps cannot replace field calibration.')
        flips=any(q.get('sign_changes') or q.get('report_changes') for q in self.summary.values())
        if self.r.get('reversals'):
            pair=self.r['reversals'][0]
            a,b=(self.codes.index(pair[k])+1 for k in ('a','b'))
            def point(q):
                return f"{q['route']:g}/{q['step']:g} s    "+_show(q['delta'],self.digits,True)+' '+self.unit
            x=pair['reversals'][0]
            tag=f'{a:02} − {b:02}'
            third=t(f'排序反转示例。跨场最高峰之差（方案 {tag}）随设置改变，',
                    f'Ranking reversal. Difference in maximum peaks across storms (layouts {tag})   ·    ')
            third+=point(x['left'])+'    →    '+point(x['right'])
        elif flips:
            third=t('同场差值出现变号或仅改保存间隔后报告峰值变化，需复核设置敏感性。',
                    'A storm changed sign or its RPT peak changed with sampling alone. Review sensitivity.')
        else:
            third=t('节点未列溢流记录时峰值按零计。零值不证明无积水，所列雨型不推定重现期。',
                    'An absent flooding entry counts as zero peak. Zero does not rule out ponding. No return period is inferred.')
        for j,(name,message) in enumerate(((t('筛查条件','Criteria'),first),(t('数值精度','Precision'),second),
                                           (t('判读边界','Scope'),third))):
            y=1086+34*j
            txt(L,y,name,16,INK,True,w=93)
            txt(163,y,message,16,WARM if j==1 and (warning or nmax) else MUTED,j==1,w=1458)

    def draw(self):
        self.intro()
        self.location()
        self.storm()
        self.matrix()
        self.notes()
        return self.sheet


def overview(text, report, lang='zh'):
    return _Board(text, report, lang).draw()


def write(folder, text, report, lang='zh'):
    folder=Path(folder)
    files=['Focus.'+ext for ext in ('svg','pdf','png','psd')]
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    if any((folder/name).exists() or (folder/name).is_symlink() for name in files):
        raise FileExistsError('复核图已存在 / Review sheet already exists')
    sheet=overview(text,report,lang)
    (folder/files[0]).write_text(sheet.svg(),'utf8')
    pdf_book(folder/files[1],[sheet])
    with sheet.pixels(150) as image:
        image.save(folder/files[2],dpi=(150,150))
    save_editable_psd(folder/files[3],sheet,150)
    return files
