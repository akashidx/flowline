"""Vector terrain study, in the project's original horizontal metres.
The layout is painted on the existing surface. Skirts are a graphic cut,
not a model of geology. Nothing here changes terrain or hydraulic inputs.
"""
from collections import Counter,defaultdict
import math
from math import cos,sin,radians,hypot
from change_plate import _width
from choice_detail_geo import _isoline,_paths
from opt_spatial import _edges,_cross,_area,_project,_clearance

INK='#12383a'
PAPER='#faf9f3'
FADE='#506b65'
IVORY='#fffef7'
LO='#eee3c6'
HI='#82aca1'

def _mix(c,d,a):
    a=max(0,min(1,a))
    return '#'+''.join('%02x'%round((1-a)*int(c[i:i+2],16)+a*int(d[i:i+2],16))for i in (1,3,5))

def _at(a,b,t):
    return tuple(x+(y-x)*t for x,y in zip(a,b))

def _bounds(pts):
    xx,yy=zip(*pts)
    return min(xx),min(yy),max(xx),max(yy)

def _num(x,n=2):
    return f'{x:.{n}f}'.rstrip('0').rstrip('.') if abs(x)>=.5*10**-n else '0'

def _area_label(value):
    return _num(value) if value>=.005 else '<0.01'

def _ramp(t):
    return _mix(LO,HI,t)

def _key(a,b):
    return (a,b) if a<b else (b,a)

def _slope(t):
    (x,y,z),(u,v,w),(l,m,n)=t
    d=_cross(*t)
    return (((w-z)*(m-y)-(n-z)*(v-y))/d,((u-x)*(n-z)-(l-x)*(w-z))/d)

def _step(span,detailed):
    if span<1e-6:return None
    target=span/(24 if detailed else 12)
    unit=10.**math.floor(math.log10(target))
    return min((a*unit for a in (1,2,2.5,5,10)),key=lambda k:abs(math.log(k/target)))

class _Plan(Exception):pass

def _mesh(tin,rings,data):
    if not tin:raise _Plan('no_tin')
    if any(k not in tin or not tin[k] for k in rings):raise _Plan('missing_faces')
    if sum(len(tin[k]) for k in rings)>10000:raise _Plan('dense_tin')
    heights={};ground={};shore=Counter();edges=set()
    for key,ring in rings.items():
        faces=ground[key]=[];border=Counter()
        for raw in tin[key]:
            if len(raw)!=3:raise _Plan('invalid_surface')
            pts=tuple(tuple(v) for v in raw)
            for v in pts:
                if len(v)!=3 or not all(math.isfinite(x)for x in v):raise _Plan('missing_z')
                if abs(heights.setdefault(v[:2],v[2])-v[2])>1e-6:raise _Plan('seam')
            a=_area(pts)
            if abs(a)<1e-12:raise _Plan('zero_face')
            if a<0:pts=pts[::-1]
            faces.append(pts)
            border.update(_key(a,b)for a,b in _edges(pts))
        if not math.isclose(abs(_area(ring)),math.fsum(_area(t)for t in faces),rel_tol=2e-6,abs_tol=.001):
            raise _Plan('footprint')
        if any(n>2 for n in border.values()):raise _Plan('nonmanifold')
        own={e for e,k in border.items()if k==1}
        edges.update(own);shore.update(own)
    count=sum(len(ground[k])*len(frags)for k,_,frags in data)
    if count>175000:raise _Plan('dense_projection')
    solids=[]
    for key,area,parts in data:
        fragments=[]
        for part in parts:
            try:
                xyz=[tuple(tuple(v)for v in pc['xyz']) for pc in _project(part,ground[key])]
            except ValueError as err:
                raise _Plan('footprint') from err
            fragments.append(xyz)
        solids.append((key,area,fragments))
    return ground,sorted(edges),sorted(e for e,n in shore.items()if n==1),solids

def _setup(box,rings,ground,compact):
    x,y,w,h=box
    small=compact
    gap=4 if small else 9
    left,top=x+gap,y+gap
    w-=2*gap; h-=2*gap
    if ground:
        faces=[t for fs in ground.values()for t in fs]
        pts=sorted(set(v for t in faces for v in t))
        z0=min(v[2]for v in pts);z1=max(v[2]for v in pts)
        slopes=[_slope(t) for t in faces]
    else:
        pts=[(a,b,0)for shape in rings.values()for a,b in shape]
        z0=z1=0;slopes=[]
    a,b,c,d=_bounds(q[:2]for q in pts)
    cx,cy=(a+c)*.5,(b+d)*.5
    extent=max(c-a,d-b,1e-8)
    # A narrow strip has no legible oblique top; a thick artificial cut
    # would dominate it. Use the true rotated plan for such footprints.
    if ground and min(c-a,d-b)<extent/22:raise _Plan('narrow_site')
    if not ground:
        if d-b>1.55*(c-a):
            k=min(w/max(d-b,1e-8),h/max(c-a,1e-8))
            return lambda p,base=False:(left+w/2+(p[1]-cy)*k,top+h/2+(p[0]-cx)*k),dict(
                points_per_m=k,min_z=None,max_z=None,exaggeration=None,angle=-90,tilt=90,compact=small)
        k=min(w/max(c-a,1e-8),h/max(d-b,1e-8))
        return lambda p,base=False:(left+w/2+(p[0]-cx)*k,top+h/2-(p[1]-cy)*k),dict(
            points_per_m=k,min_z=None,max_z=None,exaggeration=None,angle=0,tilt=90,compact=small)
    span=z1-z0
    ideal=max(1,min(40,.12*extent/span)) if span>1e-6 else 1
    max_span=max(1e-9,extent)
    angles=(-18,-12,-26,-8,12,18,25,-38,42,-58,60,-74,77,90,0)
    # Long, thin sites need their own bearing instead of the nearest preset.
    xx=sum((u-cx)**2 for u,v,_ in pts);yy=sum((v-cy)**2 for u,v,_ in pts)
    xy=sum((u-cx)*(v-cy) for u,v,_ in pts)
    if math.hypot(xx-yy,2*xy)>.55*(xx+yy):
        angles=angles+(-math.degrees(math.atan2(2*xy,xx-yy))*.5,)
    best=None
    base=.038*extent
    for degree in angles:
        co,si=cos(radians(degree)),sin(radians(degree))
        screen=[(co*(u-cx)-si*(v-cy),si*(u-cx)+co*(v-cy),z-z0) for u,v,z in pts]
        l=min(a for a,_,_ in screen);r=max(a for a,_,_ in screen)
        worst=min(dx*si+dy*co for dx,dy in slopes)
        levels=(29,34,39,44,52,66,80) if len(pts)<2400 else (33,42,61,80)
        for tilt in levels:
            st,ct=sin(radians(tilt)),cos(radians(tilt))
            cap=.66*st/(-ct*worst) if worst<0 else 60
            if cap<1:continue
            ex=min((n for n in (1,1.5,2,2.5,3,4,5,6,8,10,12,16,20,25,32,40)if n<=cap),
                   key=lambda k:abs(math.log(k/ideal)))
            t=min(-v*st-dz*ct*ex for u,v,dz in screen)
            bot=max(-v*st+base*ct for u,v,dz in screen)
            # Pick the view on one canonical frame. Resizing or changing the
            # selected scheme rescales this view but cannot change its bearing.
            scale=min(802/max(1e-10,r-l),412/max(bot-t,1e-10))
            hfill=(bot-t)*scale/412;wfill=(r-l)*scale/802
            score=2.5*wfill+1.3*hfill+1.2*scale*max_span/802
            score-=.011*abs(tilt-35)+.0026*abs(degree+18)+.21*abs(math.log(ex/ideal))
            if best is None or score>best[0]:
                k=min(w/max(1e-10,r-l),h/max(bot-t,1e-10))
                best=score,co,si,ct,st,ex,k,degree,tilt,(l+r)/2,(t+bot)/2
    if best is None:raise _Plan('steep')
    _,co,si,ct,st,ex,k,degree,tilt,mid,v0=best
    def project(p,base_level=False):
        u,v,dz=p[0]-cx,p[1]-cy,-base if base_level else (p[2]-z0)*ex
        return (left+w/2+k*(co*u-si*v-mid),top+h/2+k*(-st*(si*u+co*v)-ct*dz-v0))
    return project,dict(min_z=z0,max_z=z1,angle=degree,tilt=tilt,exaggeration=ex,compact=small)

def _land(p,at,info,ground,edges,border):
    small=info['compact'];lo=info['min_z'];hi=info['max_z']
    step=_step(hi-lo,True)
    az=radians(info['angle']);ar=cos(az);sn=sin(az)
    outside=set(border)
    # The pale basal stripe and fine vertical strokes identify the diagram cut.
    # Only faces turned toward the viewer have exposed edges.
    walls=[]
    for triangles in ground.values():
        for t in triangles:
            for a,b in _edges(t):
                if _key(a,b) in outside and at(b)[0]-at(a)[0]>.04:
                    walls.append((a,b))
    for a,b in sorted(walls,key=lambda pair:sum(at(v,True)[1]for v in pair)):
        aa,bb,cc,dd=at(a),at(b),at(b,True),at(a,True)
        dx=bb[0]-aa[0]
        ratio=(cc[1]-dd[1])/dx
        shade=.41-.32*max(-1,min(1,ratio))
        ink=_mix('#829282','#c8c1a3',shade)
        p.poly([aa,bb,cc,dd],ink,ink,.45,g=2)
        if dx>6:
            c1,d1=_at(cc,bb,.12),_at(dd,aa,.12)
            p.poly([d1,c1,cc,dd],_mix(ink,INK,.19),g=2)
            if not small:
                for j in range(int(dx/5)):
                    f=(j+.5)*5/dx
                    u,v=_at(aa,bb,f),_at(dd,cc,f)
                    p.line([_at(u,v,.10),_at(u,v,.83)],_mix(ink,PAPER,.28),.52,g=2)
                p.line([d1,c1],_mix(PAPER,ink,.4),.5,g=2)
    segments=defaultdict(set);count=0
    for key,faces in ground.items():
        for t in faces:
            poly=[at(v)for v in t]
            z=sum(v[2] for v in t)/3
            dx,dy=_slope(t)
            exposure=((ar+sn)*dx+(ar-sn)*dy)*info['exaggeration']
            shade=max(-.16,min(.17,exposure*.37))
            base=_ramp((z-lo)/(hi-lo) if hi-lo>1.e-6 else .56)
            tint=_mix(base,IVORY if shade>=0 else INK,abs(shade))
            p.poly(poly,tint,tint,.52,g=2)
            if step:
                low=min(v[2] for v in t);high=max(v[2] for v in t)
                for j in range(math.ceil(low/step),math.floor(high/step)+1):
                    z=j*step
                    if lo+1e-9<z<hi-1e-9:
                        pair=_isoline(t,z)
                        if pair:
                            a,b=(tuple(round(v,8)for v in end)for end in pair)
                            if a!=b:segments[j].add((a,b));count+=1
                            if count>35000:raise _Plan('dense_contours')
    for j,parts in sorted(segments.items()):
        main=j%4==0
        c=('#729487' if main else '#fbf9eb')
        weight=(.61 if main else .42) if small else (1.02 if main else .77)
        for chain in _paths(parts):
            p.line([at((u,v,j*step))for u,v in chain],c,weight,g=3)
    for a,b in edges:
        p.line([at(a),at(b)],'#fffef7',.84 if small else 1.45,g=3)
    return step if segments else None,len(segments)

def _plane(p,at,rings,small):
    for shape in rings.values():
        poly=[at(q) for q in shape]
        p.poly(poly,'#dce7df',g=2)
    for shape in rings.values():
        poly=[at(q) for q in shape]
        p.line(poly+poly[:1],'#829e90',.82 if small else 1.1,g=3)

def _plant(p,at,solids,colour,small):
    pins=[];shapes=[]
    for key,area,parts in solids:
        sites=[]
        for pieces in parts:
            # Opposite TIN edge directions can differ by a last bit after
            # clipping. Weld in *print coordinates* well below SVG precision;
            # do not introduce fine white seams inside a single footprint.
            pp=[[(round(u,6),round(v,6))for u,v in map(at,t)]for t in pieces]
            edges=Counter(_key(a,b)for t in pp for a,b in _edges(t))
            vertices=[v for pair,n in edges.items() if n==1 for v in pair]
            for poly in pp:p.poly(poly,colour,colour,.44,g=4)
            for (a,b),n in edges.items():
                if n==1:p.line([a,b],IVORY,.72 if small else 1.3,g=4)
            visible=[q for q in pp if abs(_area(q))>1e-10]
            if not visible:continue
            # Pick a guaranteed interior point in the visible projected fragment.
            tri=max(visible,key=lambda poly:abs(_area(poly)))
            point=tuple(sum(r)/len(r)for r in zip(*tri))
            weight=sum(abs(_area(q))for q in pp)
            if len(pp)>1:
                center=tuple(sum(sum(vals)/len(vals)*abs(_area(t)) for vals,t in
                   (([v[i]for v in poly],poly)for poly in pp))/weight for i in range(2))
                if any(all(_cross(a,b,center)<=0 for a,b in _edges(q))for q in pp):point=center
            sites.append((weight,point))
            shapes.append(_bounds(vertices or [v for t in pp for v in t]))
        if sites:pins.append((key,area,max(sites)[1],len(parts)))
    return pins,shapes

def _touch(a,b,gap=0):
    return a[0]<b[2]+gap and a[2]>b[0]-gap and a[1]<b[3]+gap and a[3]>b[1]-gap

def _segments(path):
    return [(min(a,c),min(b,d),max(a,c),max(b,d)) for (a,b),(c,d) in zip(path,path[1:])]

def _annotate(p,box,pins,shapes,colour,small,markers):
    x,y,w,h=box
    used=[];leaders=[];labels=[];records=[]
    marked=[]
    if not pins:return [],[],[]
    limit=1 if small else min(20,max(1,int(w*h/11500)))
    size=13 if small else 15.5
    sites=[(u-6,v-6,u+6,v+6) for key,area,(u,v),parts in pins]
    ordered=sorted(pins,key=lambda t:(-t[1],t[0]))
    for key,area,(u,v),parts in ordered[:limit]:
        near=abs(u-x-w/2)<w*.09
        sign=1 if u>x+w/2 else -1
        best=None
        # Keep the full identifier with its aggregate plan area whenever possible.
        variants=[str(key)+'  ·  '+_area_label(area)+' m²',str(key)] if not small else [str(key)]
        for text in variants:
            tw=_width(text,size,True)
            if tw>w*.45:continue
            ey=17 if small else 25
            for side in (sign,-sign):
                for dy in ((-29,27,-46,42,0) if small else (-54,54,-81,81,-34,34,0,-110,110,-142,142)):
                    for dx in ((15,29) if small else (36,61,24,95)):
                        a=u+side*dx;b=v+dy
                        start=a+6 if side==1 else a-6-tw
                        label=(start-5,b-ey/2,start+tw+5,b+ey/2)
                        if not (x+3<=label[0] and label[2]<=x+w-3 and y+3<=label[1] and label[3]<=y+h-3):continue
                        if any(_touch(label,o,4) for o in used+sites+shapes+leaders):continue
                        line=[(u,v),(u,b),(a,b)] if dy else [(u,v),(a,b)]
                        segs=_segments(line)
                        if any(_touch(s,r,3)for s in segs for r in used+leaders):continue
                        def hits(r):return not (r[0]<=u<=r[2]and r[1]<=v<=r[3])and any(_touch(s,r,2)for s in segs)
                        if any(hits(o)for o in sites+shapes):continue
                        # Prefer the short outboard elbow. A clear horizontal leader
                        # remains available where a folded or fragmented site needs it.
                        penalty=(0 if side==sign or near else 21)+(.75*abs(abs(dy)-54)+.62*abs(dx-45))
                        if dy==0:penalty+=18
                        if (v>y+h*.5)==(dy<0):penalty+=9
                        if best is None or penalty<best[0]:best=penalty,label,line,text,start,b
            if best is not None:break
        if best is None:continue
        _,label,line,text,start,b=best
        used.append(label);leaders.extend(_segments(line))
        records.append((u,v,label,line,text,start,b))
        labels.append(key)
        if text!=str(key):marked.append(key)
    for u,v,(l,t,r,b),line,text,start,cy in records:
        p.line(line,IVORY,3.4 if not small else 2.6,g=6)
        p.line(line,INK,1.12 if not small else .95,g=6)
        p.r(l,t,r-l,b-t,PAPER,g=6)
        p.words(start,cy+size*.355,text,size,INK,True)
    for key,area,(u,v),parts in pins:
        if key in markers:
            # The symbol identifies the measure. Its size does not encode area.
            r=3.3 if small else 5
            sw=1 if small else 1.35
            if markers[key]=='deseal':p.r(u-r,v-r,2*r,2*r,INK,IVORY,sw,g=6)
            else:p.circle(u,v,r+.4,INK,IVORY,sw,g=6)
        elif key in labels:
            p.circle(u,v,3 if small else 4.4,colour,IVORY,1.2 if small else 1.65,g=6)
    return labels,[list(rect)for rect in used],marked

def _context(p,rings,at,skip,labels,shapes):
    if len(rings)>70:return []
    used=list(labels)+shapes
    for kind,pts,*_ in list(p.groups.values())[5]:
        if kind=='polyline':used.extend(_segments(pts))
    done=[]
    for key,shape in rings.items():
        if key in skip:continue
        poly=[at(q)for q in shape]
        left,top,right,bottom=_bounds(poly)
        rad=7+_width(key,15,False)/2
        if min((right-left)/(2*rad),(bottom-top)/27)<1:continue
        for dx,dy in ((.5,.5),(.22,.5),(.78,.5),(.5,.24),(.5,.76),(.25,.25),(.75,.75)):
            x=left+dx*(right-left);y=top+dy*(bottom-top)
            b=x-rad,y-13,x+rad,y+13
            if any(_touch(b,r,4)for r in used):continue
            if _clearance([(x-rad,y-13),(x+rad,y-13),(x+rad,y+13),(x-rad,y+13)],poly,[])<1:continue
            p.words(x,y+5,key,15,FADE,False,'middle')
            used.append(b);done.append(key)
            break
    return done


def _legend(p,box,info,colour,en):
    x,y,w,h=box
    ax=x+8;by=y+h-9
    def tr(zh,eng):return eng if en else zh
    plan=info['mode']=='plan';small=info['compact']
    if small:
        if plan:p.words(x+w*.5,by+2,tr('平面示意 · 无高程','Plan · no relief'),13,FADE,False,'middle')
        return
    # Model +Y projected with no height change. Local coordinates are
    # not evidence of a survey bearing or a connection to true north.
    angle=radians(info['angle']);tilt=radians(info['tilt'])
    dx=-sin(angle);dy=-cos(angle)*sin(tilt)
    d=hypot(dx,dy);dx/=d;dy/=d
    mx,my=ax+11,by-5
    pt=lambda a,b:(mx+a*dx-b*dy,my+a*dy+b*dx)
    p.poly([pt(10,0),pt(-8,5),pt(-4,0),pt(-8,-5)],INK,g=6)
    p.words(ax+27,by,'+Y',13.5,INK,True)
    pos=ax+66
    n=len(info['area_labeled']);total=info['total']
    label=tr('各区落位面积','Zone footprint')+'  m²'
    if n<total:
        ratio=f'{n}/{total}'
        label=tr('已标面积 '+ratio+' 区','Area labels '+ratio)
    right=x+w-9-_width(label,13.5,False)
    if plan:
        desc=tr('平面示意  ·  未叠加高程','Plan view  ·  no elevation overlay')
        if w>675:
            scale=info['points_per_m']
            mag=10**math.floor(math.log10(140/scale))
            metres=max(t*mag for t in (1,2,2.5,5) if t*mag*scale<=140.0001)
            length=metres*scale
            for j in range(2):
                p.r(pos+j*length/2,by-10,length/2,7,INK if j==0 else PAPER,INK,.95,g=6)
            val=f'{metres:g} m'
            p.words(pos+length+9,by,val,14,INK)
            pos+=length+_width(val,14,False)+31
            info['bar_m']=metres
    else:
        lo=info['min_z'];hi=info['max_z']
        step=info['interval']
        digs=max(2,min(7,1-math.floor(math.log10(step)))) if step else 2
        if step and w>630:
            low=_num(lo,digs);high=_num(hi,digs)+' m'
            width=_width(low,14,False)+_width(high,14,False)+110
            if width<w*.36:
                p.words(pos,by,low,14,FADE)
                for j in range(12):
                    p.r(pos+_width(low,14,False)+9+j*6,by-10,6.15,9,_ramp(j/11),g=6)
                p.words(pos+_width(low,14,False)+89,by,high,14,FADE)
                pos+=width+10
        desc=(tr('等高距 ','Contours ')+_num(step,digs)+' m' if step else
              tr('平坦地形','Level terrain') if hi-lo<1e-6 else tr('无连续等高线','No continuous contour'))
        if step:desc+=tr('   ·   竖向 ','   ·   Vertical ')+_num(info['exaggeration'])+'×'
    if w<510 and _width(desc,14,False)>w-77:
        desc=tr('平面示意','Plan view') if plan else desc.split('   ·')[0]
    p.words(pos,by,desc,14,FADE,False,'start',x+w-pos-6)
    if info['total'] and pos+_width(desc,14,False)+42<right:
        p.r(right-21,by-10,12,10,colour,g=6)
        p.words(right,by,label,13.5,FADE)

def render(p,box,tin,rings,rows,colour,lang,*,detailed=True,mark_types=False):
    """Render already linked metre-coordinate layout rows, without mutating inputs.
    Returns a serializable drawing receipt. Areas sum parts per zone, in XY.
    The 3D projection never fills a missing elevation with an assumed height.
    """
    x,y,w,h=box;small=not detailed or w<420 or h<235
    if w<165 or h<96:raise ValueError('图框过小 / Frame too small')
    data=[];skipped=[]
    for row in rows:
        if row.get('status','placed')!='placed' or not row.get('parts'):
            skipped.append(row['id']);continue
        key=row['id'];parts=[]
        for raw in row['parts']:
            xy=[tuple(v[:2]) for v in raw['xy']]
            if len(xy)>2 and xy[0]==xy[-1]:xy.pop()
            area=_area(xy)
            if area<0:xy.reverse()
            if not math.isfinite(area) or area==0:raise ValueError('落位轮廓无效 / Invalid placement')
            parts.append(dict(xy=xy,area_m2=abs(area)))
        actual=math.fsum(t['area_m2']for t in parts)
        if not math.isclose(actual,row.get('area_m2',actual),rel_tol=1.e-7,abs_tol=1.e-5):
            raise ValueError('落位面积不符 / Placement area mismatch')
        data.append((key,actual,parts))
    if not rings:
        p.words(x+w/2,y+h/2,'No plan geometry' if lang=='en' else '缺少分区边界',14,FADE,False,'middle')
        return dict(mode='empty',interval=None,labeled=[],total=0,skipped=skipped,areas_m2={})
    if any(k not in rings for k,_,_ in data):raise ValueError('落位区缺少边界 / Missing zone outline')
    budget=dict(total=len(data),areas_m2={k:round(a,8) for k,a,_ in data},skipped=skipped)
    crop=(x,y,w,h-(0 if small else 34))
    groups=list(p.groups.values());ends=[len(r) for r in groups]
    try:
        ground,edges,shore,solids=_mesh(tin,rings,data)
        at,info=_setup(crop,rings,ground,small)
        step,levels=_land(p,at,info,ground,edges,shore)
        info.update(mode='terrain',interval=step,levels=levels)
    except _Plan as why:
        # Restore only the primitives appended during this render attempt.
        for group,n in zip(groups,ends):del group[n:]
        crop=(x,y,w,h-(24 if small else 34))
        at,info=_setup(crop,rings,None,small)
        _plane(p,at,rings,small)
        solids=[(k,a,[[part['xy']]for part in ps])for k,a,ps in data]
        info.update(mode='plan',interval=None,levels=0,fallback=str(why))
    pins,shapes=_plant(p,at,solids,colour,small)
    types={r['id']:r.get('kind') for r in rows}
    labels,rects,marked=_annotate(p,crop,pins,shapes,colour,small,types if mark_types else {})
    if info['mode']=='plan' and not small:
        info['context_labels']=_context(p,rings,at,types,rects,shapes)
    info['methods']=types
    info.update(budget,labeled=labels,label_boxes=rects,id_only=len(labels)-len(marked),area_labeled=marked)
    _legend(p,box,info,colour,lang=='en')
    return info
