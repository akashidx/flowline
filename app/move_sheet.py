"""A same-area transfer plate. All measurements and graphic scales are planar metres."""
import math
from sheet import Sheet,pdf_book,fit
from choice_detail import zone_clip,arrow,dash,edges
from opt_spatial import _area,_cross
from native_psd import save_editable_psd
from collections import OrderedDict
INK='#123f40';GREEN='#007865';WARM='#ba5429';TEAL='#88caa6';GOLD='#f6cda2';OLD='#e99c68'
MUTED='#456665';GRID='#d9dfd6';GROUND='#e4ece2';PAPER='#faf9f3';COOL='#254e74';PALE='#eff4e9'
def clipped(poly,mask):
    """Clip a ring to a CCW convex mask. Never stroke the artificial closing edges."""
    q=poly
    for a,b in edges(mask):
        if not q:break
        out=[]
        for u,v in edges(q):
            l=_cross(a,b,u);r=_cross(a,b,v)
            if l>=0:out.append(u)
            if (l<0)!=(r<0):
                t=l/(l-r)
                out.append([u[0]+(v[0]-u[0])*t,u[1]+(v[1]-u[1])*t])
        q=out
    return q
def midpoint(q):
    u=q[0];sx=[];sy=[];areas=[]
    for j in range(2,len(q)):
        a,b=q[j-1:j+1]
        w=_cross(u,a,b)
        sx.append(((a[0]-u[0])+(b[0]-u[0]))*w)
        sy.append(((a[1]-u[1])+(b[1]-u[1]))*w)
        areas.append(w)
    d=math.fsum(areas)*3
    return [u[0]+math.fsum(sx)/d,u[1]+math.fsum(sy)/d]
def inside(a,b):
    c=clipped(a,b)
    return c,min(abs(_area(a)),max(0,abs(_area(c)))) if len(c)>=3 else 0
def frame(pts,rect,padding):
    x,y,w,h=rect
    lo,rt=min(p[0]for p in pts),max(p[0]for p in pts)
    bot,top=min(p[1]for p in pts),max(p[1]for p in pts)
    span=max(rt-lo,top-bot,1.e-6)
    cx,cy=(lo+rt)/2,(bot+top)/2
    r=min(w/(rt-lo+span*padding),h/(top-bot+span*padding))
    def xy(p):return x+w/2+(p[0]-cx)*r,y+h/2-(p[1]-cy)*r
    bounds=(cx-w/r/2,cy-h/r/2,cx+w/r/2,cy+h/r/2)
    return xy,r,bounds
def scale(v):
    step=10**math.floor(math.log10(v))
    return max(x*step for x in (1,2,5)if x*step<=v+1e-14)
def dec(v,d=2):
    return ('%.*f'%(d,v)) if abs(v)<1e6 else ('%.2g'%v)
def draw(doc,opt,item,check,en=False):
    t=lambda a,b:b if en else a
    zone=item['zone'];idx=item['index'];original=item['xy'];revised=check['after_xy']
    both,held=inside(original,revised);amount=item['area'];delta=max(0,amount-held)
    rate=min(100,100*held/amount)
    center=midpoint(original);new=midpoint(revised)
    dirx,diry=check['dx'],check['dy']
    length=math.hypot(dirx,diry)
    rings=doc['map']['rings'];bans=doc['map']['exclusions']
    anchor=check['points']
    method=t('雨水花园','Rain garden') if item['method']=='rg' else t('铺装透水化','Paving conversion')
    s=Sheet(t('平面调位核对','Footprint review'))
    s.groups=OrderedDict((name,[]) for name in ('01 Paper','02 Context','03 Original','04 Proposed','05 Dimensions','06 Metrics','07 Type'))
    T=s.text
    s.r(0,0,1680,1188,PAPER,g=1)
    s.r(60,42,10,22,GREEN,g=5)
    T(83,60,'FLOWLINE   /   '+t('场地改图','PLAN REVISION'),18,GREEN,True)
    T(1620,60,'A3    /    '+opt['id'][:12].upper(),17,MUTED,True,'end')
    T(60,127,t('设施移位与净距核对','How the footprint shifts'),47,INK,True)
    T(1620,118,t('方案','Option')+' %02d  /  '%opt['index']+fit(zone,11)+'  /  '+method+'  ·  '+str(idx).zfill(2),24,INK,True,'end')
    s.line([(60,151),(1620,151)],INK,2)
    T(60,195,t('01   原位与提案','01   Original and revised'),23,INK,True)
    T(1086,194,t('局部平面    /    单位 m','LOCAL PLAN    /    m'),17,MUTED,True,'end')
    x,y,w,h=60,219,1026,688
    rect=(x,y,w,h)
    xy,r,box=frame(original+revised,rect,.55)
    l,b,rr,u=box
    mask=[[l,b],[rr,b],[rr,u],[l,u]]
    s.r(x,y,w,h,'#f2f1e9',g=1)
    def backdrop(q,fill,stroke,width=1.7,g=2):
        s.poly([xy(p) for p in clipped(q,mask)],fill,g=g)
        for a,c in edges(q):
            cut=zone_clip(a,c,box)
            if cut:s.line([xy(p) for p in cut],stroke,width,g=g)
    for name,q in rings.items():
        if name!=zone:backdrop(q,'#e5e3d9','#bbc5be')
    backdrop(rings[zone],GROUND,'#608579',2.9)
    spacing=scale(135/r)
    for i in range(math.ceil(l/spacing),math.floor(rr/spacing)+1):
        s.line([xy((i*spacing,b)),xy((i*spacing,u))],'#cfdacc',1,g=2)
    for j in range(math.ceil(b/spacing),math.floor(u/spacing)+1):
        s.line([xy((l,j*spacing)),xy((rr,j*spacing))],'#cfdacc',1,g=2)
    for q in bans:backdrop(q,'#f5daca','#b16a49',2.5)
    for row in opt['rows']:
        for p in row['parts']:
            if (row['id'],p['index'])!=(zone,idx):backdrop(p['xy'],'#aac3d1',COOL,2)
    s.poly([xy(p)for p in original],GOLD,g=3)
    s.poly([xy(p)for p in revised],TEAL,g=4)
    s.poly([xy(p)for p in both],'#337d70',g=4)
    for a,c in edges(original):dash(s,xy(a),xy(c),WARM,3,15,g=5)
    s.line([xy(p) for p in revised+[revised[0]]],INK,3.4,g=5)
    for p in revised:
        s.circle(*xy(p),3,'white',INK,1.3,g=5)
    a,c=xy(center),xy(new)
    arrow(s,a,c,'white',8,26)
    arrow(s,a,c,INK,3,18)
    s.circle(*a,6,WARM,'white',2,g=5);s.circle(*c,6,GREEN,'white',2,g=5)
    if anchor:
        cut=zone_clip(*anchor,box)
        if cut:
            va,vb=[xy(z)for z in cut]
            s.line([va,vb],PAPER,5,g=5)
            dash(s,va,vb,COOL,2.8,10,g=5)
            s.circle(*va,4,COOL,'white',2,g=5)
            if math.dist(vb,xy(anchor[1]))<.001:s.circle(*vb,4,COOL,'white',2,g=5)
            else:arrow(s,va,vb,COOL,2,14)
    s.r(x,y,w,h,None,'#bdcfc2',1.4,g=5)
    s.r(76,235,184,62,PAPER,g=5)
    s.r(91,271,spacing*r,5,INK,g=5)
    s.r(91+spacing*r/2,271,spacing*r/2,5,'#8aafa0',g=5)
    T(91,262,'%g m'%spacing,17,INK,True)
    s.r(1008,235,60,79,PAPER,g=5)
    arrow(s,(1038,300),(1038,263),INK,2.5,15)
    T(1038,258,'+Y',16,INK,True,'middle')
    T(60,949,t('移动后重叠区','Overlap after move'),18,MUTED,True)
    T(1086,949,t('原位保留 ','Retained ')+dec(rate,1)+'%    /    '+t('新占用 ','Newly occupied ')+dec(delta)+' m²',21,INK,True,'end')
    s.r(60,969,1026,12,TEAL,g=6)
    if rate:s.r(60,969,10.26*rate,12,'#337d70',g=6)
    for i,(col,zh,us) in enumerate([(GOLD,'移出','Released'),('#337d70','重叠','Retained'),(TEAL,'移入','Added'),('#aac3d1','同案其他设施','Other works'),('#f5daca','禁改区','Exclusion')]):
        X=60+207*i
        s.r(X,1007,22,17,col,g=6)
        T(X+32,1022,t(zh,us),17,INK)
    X=1135
    s.line([(1110,176),(1110,1030)],'#c4d1c9',1.3)
    T(X,195,t('02   全场定位','02   Site index'),23,INK,True)
    s.r(X,219,485,272,'#f0eee5',g=1)
    index,_,_=frame([q for ring in rings.values()for q in ring],(X,219,485,272),.12)
    for key,q in rings.items():
        s.poly([index(z)for z in q], '#a7c6b6' if key==zone else '#dde4db','#fdfbf3',2,2)
    for q in bans:s.poly([index(p)for p in q],'#f1b996',g=3)
    box=[index(p) for p in mask]
    corners=(X,219,1620,491)
    for a,c in edges(box):
        cut=zone_clip(a,c,corners)
        if cut:dash(s,*cut,COOL,1.5,8)
    p=index(new)
    s.circle(*p,10,None,WARM,1.6,5)
    s.circle(*p,5,WARM,'white',1.5,5)
    T(X,536,t('03   平面净距','03   Clearances'),23,INK,True)
    s.line([(X,557),(1620,557)],GRID,1.6)
    for i,(zh,us,val) in enumerate([('原位最小净距','Before',check['before']),('移位后最小净距','After',check['distance']),('要求退距','Required',check['required'])]):
        cy=598+46*i
        T(X,cy,t(zh,us),19,MUTED,False)
        T(1620,cy,dec(val,3)+' m',23,GREEN if i==1 else INK,True,'end')
    cause={'zone':t('本区边界','Parcel'),'other_zone':t('相邻分区','Catchment'),'exclusion':t('禁改区','Exclusion'),'part':t('其他分块','Footprint')}[check['kind']]
    s.r(X,712,485,51,'#dce9ec',g=6)
    T(X+15,745,t('最近','Closest')+'   /   '+cause+'   '+check['limit'],18,COOL,True,limit=438)
    T(X,818,t('04   质心位移','04   Centroid shift'),23,INK,True)
    s.line([(X,840),(1620,840)],GRID,1.6)
    for i,(zh,us,val) in enumerate([('沿 X 方向','Along X',dirx),('沿 Y 方向','Along Y',diry),('直线位移','Distance',length),('单块面积不变','Area unchanged',amount)]):
        cy=879+i*46
        T(X,cy,t(zh,us),18,MUTED)
        T(1620,cy,('+' if i<2 and val>0 else '')+dec(val,3)+(' m²' if i==3 else ' m'),21,INK,True,'end')
    s.line([(60,1059),(1620,1059)],INK,2)
    T(60,1098,t('图上读数','LEGEND'),17,GREEN,True)
    T(198,1098,t('橙虚线为原位，深色实线为移位后轮廓。蓝虚线指向最近限制，箭头延伸出图时请查右侧净距。','Orange dashes show the original outline. Blue dashes point toward the nearest constraint, which can lie outside the frame.'),17,INK)
    T(60,1135,t('适用范围','SCOPE'),17,GREEN,True)
    T(198,1135,t('沿用原 SWMM 输入和分区参数。移位只改变位置，接水路径、竖向、地下管线与施工条件仍需另核。','The SWMM input and catchment parameters stay fixed. Check drainage routes, grading, utilities and constructability separately.'),17,INK)
    T(1620,1135,'FL   /   '+doc['source_sha256'][:10],16,MUTED,True,'end')
    return s

def write(root,doc,opt,item,check,en=False):
    s=draw(doc,opt,item,check,en)
    p='Shift'
    with (root/(p+'.svg')).open('x',encoding='utf8')as f:
        f.write(s.svg().replace('width="1680" height="1188"','width="420mm" height="297mm"',1))
    pdf_book(root/(p+'.pdf'),[s])
    with s.pixels(150)as im:im.save(root/(p+'.png'),dpi=(150,150))
    save_editable_psd(root/(p+'.psd'),s,150)
    return [p+'.'+ext for ext in ('pdf','svg','png','psd')]
