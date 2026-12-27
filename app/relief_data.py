"""Original ground only. Colours and the garden rim are not hydrologic boundaries."""
import math
from bisect import bisect_right
import intake_line as sec,relief_tin
from choice_detail import threshold,edges

def color(value):
    stops=[(100,153,157),(151,187,174),(185,205,172),(222,222,176),(245,224,171),(233,181,127)]
    a=value*(len(stops)-1)
    k=min(len(stops)-2,max(0,int(a)))
    return '#'+''.join('%02x'%round(i+(j-i)*(a-k))for i,j in zip(stops[k],stops[k+1]))

def shading(triangles,span):
    """For large meshes preserve contours alone. Avoid exporting partial band data."""
    if len(triangles)>2200:return [],[]
    levels=span['levels']
    palette=[color(i/len(levels)) for i in range(len(levels)+1)]if levels else ['#d7e2ca']
    patches=[]
    for face in triangles:
        z=[p[2]for p in face]
        for k in range(bisect_right(levels,min(z)),bisect_right(levels,max(z))+1):
            p=threshold(face,levels[k-1],True) if k else face
            if k<len(levels):p=threshold(p,levels[k],False)
            if len(p)<3:continue
            pts=[]
            for x,y,_ in p:
                if not pts or [x,y]!=pts[-1]:pts.append([x,y])
            if pts[0]==pts[-1]:pts.pop()
            if len(pts)>2:
                ox,oy=pts[0]
                area2=abs(math.fsum((a[0]-ox)*(b[1]-oy)-(a[1]-oy)*(b[0]-ox) for a,b in edges(pts)))
                if area2>1e-13:patches.append([k,pts])
            if len(patches)>5000:return [],[]
    return palette,patches

def ground(triangles,ring):
    data=relief_tin.build(triangles,ring)
    palette,patches=shading(triangles,data)
    return dict(data,colors=palette,patches=patches)

def cw(ring):
    points=[list(p) for p in ring]
    origin=points[0]
    area2=math.fsum((a[0]-origin[0])*(b[1]-origin[1])-(a[1]-origin[1])*(b[0]-origin[0])for a,b in edges(points))
    return points if area2<0 else points[::-1]

def edge(triangles,garden):
    """All changes of gradient on the clockwise rim, in plan metres."""
    ring=cw(garden)
    if not 3<=len(ring)<=128 or len(ring)*len(triangles)>1800000:
        raise ValueError('边缘数据量超过上限 / Too many triangles to trace the rim')
    pts=[];length=0.
    for a,b in edges(ring):
        d=math.dist(a,b)
        if d<1e-6:raise ValueError('花园边过短 / Short garden edge')
        u=[(x-y)/d for x,y in zip(b,a)]
        result=sec._profile(triangles,a,b,d,u,min(1e-7,d*1.e-8))
        if pts and abs(pts[-1][1]-result[0][1])>sec.Z_EPS:raise ValueError('花园边高程不连续 / Broken rim')
        if pts:pts.pop()
        pts.extend([[s+length,z,x,y]for s,z,x,y in result])
        length+=d
        if len(pts)>3500:raise ValueError('花园边折点过多 / Too many rim vertices')
    if abs(pts[0][1]-pts[-1][1])>sec.Z_EPS:raise ValueError('花园边高程不闭合 / Unclosed rim')
    return pts

def rim(samples,line):
    """Rotate the loop to B and split at the A elevation. No inferred water surface."""
    if not samples or not line:return
    end=line['end'];z=line['points'][0][1]
    length=samples[-1][0]
    def where(k):
        a,b=samples[k:k+2]
        p=sec._foot(end,a[2:],b[2:])
        return math.dist(end,p),k,a[0]+math.dist(a[2:],p)
    err,k,s=min(where(i)for i in range(len(samples)-1))
    if err>1e-6:raise ValueError('B 点不在花园边缘 / B is off the garden rim')
    a,b=samples[k:k+2];u=(s-a[0])/(b[0]-a[0])
    height=a[1]+u*(b[1]-a[1])
    if abs(height-line['points'][-1][1])>max(sec.Z_EPS,1e-6):raise ValueError('B 点标高不匹配 / B elevation mismatch')
    loop=[[0.,height,*end]]+[[t,h,x,y]for l,h,x,y in samples[:-1] if 1e-7<(t:=(l-s)%length)<length-1e-7]
    loop.sort()
    loop.append([length,height,*end])
    points=[loop[0]]
    for a,b in zip(loop,loop[1:]):
        if (a[1]-z)*(b[1]-z)<0:
            f=(z-a[1])/(b[1]-a[1])
            p=[i+f*(j-i) for i,j in zip(a,b)];p[1]=z
            if a[0]+1.e-8<p[0]<b[0]-1.e-8:points.append(p)
        points.append(b)
    spans=[];lengths=[0.,0.,0.]
    for a,b in zip(points,points[1:]):
        signed=(a[1]+b[1])*.5-z
        code=0 if max(abs(a[1]-z),abs(b[1]-z))<=sec.Z_EPS else 1 if signed>0 else -1
        lengths[code]+=b[0]-a[0];spans.append(code)
    return dict(points=points,signs=spans,lower_m=lengths[-1],higher_m=lengths[1],equal_m=lengths[0],
                length_m=length,min_z=min(v[1]for v in points),max_z=max(v[1]for v in points),direction='CW from B')

def write(root,doc,en=False):
    import csv,relief_sheet,relief_exchange,choice_models
    relief_sheet.write(root,doc,en)
    relief_exchange.write(root,doc,en)
    if doc['rim']:
        with (root/'GardenEdge.csv').open('x',encoding='utf-8-sig',newline='')as f:
            c=csv.writer(f)
            c.writerow(['from_B_CW_m','ground_z_m','x_m','y_m','z_minus_A_m','next_segment_m','next_vs_A'])
            a=doc['line']['points'][0][1]
            e=doc['rim'];pts=e['points']
            for i,(s,z,x,y)in enumerate(pts):
                length=pts[i+1][0]-s if i+1<len(pts) else ''
                kind={-1:'LOWER',0:'LEVEL',1:'HIGHER'}[e['signs'][i]]if i+1<len(pts)else ''
                c.writerow([s,z,x,y,z-a,length,kind])
    fields=('zone','part','origin','input_sha256','selected','garden_m2','piece_m2','dx','dy','ring','garden','others','exclusions','line','rim','relief','step_s','runs','triangles')
    packet={k:doc[k]for k in fields}
    packet.update(schema='Flowline.ground/1',units='m',coordinate_system='Site XYZ',scope='Original terrain. Ground elevations alone do not imply connections or surface flow.')
    choice_models.dump(root/'Relief.json',packet)

def native(root,doc,models,en):
    """Optional native copies. All artefacts share one fresh staging directory."""
    import os
    from pathlib import Path
    import yard_models
    from plan_session import guard
    if 'skp' in models:
        import relief_skp
        tool=yard_models._tool(models['skp'],'.skp')
        relief_skp.write(root,doc,doc['triangles'],tool,en)
    if 'blend' in models:
        tool=yard_models._tool(models['blend'],'.blend')
        script=Path(__file__).resolve().with_name('relief_blend.py')
        guard(script.is_file(),'缺少地形建模组件','Missing terrain worker')
        file=root/'Relief.blend'
        guard(not os.path.lexists(file),'目标已存在','Output already exists')
        cmd=[str(tool),'--background','--factory-startup','--disable-autoexec','--offline-mode','--python-exit-code','3',
            '--python',str(script),'--',str(root/'Relief.json'),str(file),'en' if en else 'zh']
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
        try:yard_models._subprocess(cmd,tool.parent,env)
        except Exception as exc:
            raise ValueError('无法创建地形模型，请检查 Blender 或取消勾选后重试 / Check Blender or retry without BLEND')from exc
    for ext in models:
        f=root/('Relief.'+ext)
        guard(f.is_file() and not f.is_symlink()and f.stat().st_size>500,'三维副本未生成','Missing terrain file')
