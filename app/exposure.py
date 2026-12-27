"""Projected exposure of a site. Test source faces, not preview or simplified outlines."""
from math import sqrt
from dxf_import import _cross,_overlap

def verify(zones,bounds,count):
    partial=dict(reason='limit',
                 zh='完整地表重叠检查超出处理上限。请拆分后重试，或在三维软件中人工核对全部受雨面。',
                 en='Full overlap check too large. Split the model or manually check every exposed surface in 3D.')
    if count>320000:return partial
    (x0,y0,_),(x1,y1,_)=bounds
    if not (x1>x0 and y1>y0):return partial
    grid=max(1,int(sqrt(count/5)))
    scale_x,scale_y=grid/(x1-x0),grid/(y1-y0)
    tiles={};visits=0;entries=0
    for zone in zones:
        for t in zone['triangles']:
            if _cross(*t)<0:t=(t[0],t[2],t[1])
            (x,y,_),(u,v,_),(m,n,_)=t
            a,b,c,d=min(x,u,m),min(y,v,n),max(x,u,m),max(y,v,n)
            i,j=max(0,int((a-x0)*scale_x)),max(0,int((b-y0)*scale_y))
            k,l=min(grid,int((c-x0)*scale_x)),min(grid,int((d-y0)*scale_y))
            entries+=(k-i+1)*(l-j+1)
            if entries>2200000:return partial
            # Tolerance is an area (twice the projected triangle area). Never compare heights here.
            tol=max(1e-12, max(c-a,d-b)**2*1.e-14)
            rec=(a,b,c,d,i,j,t,tol,zone['id'])
            for ix in range(i,k+1):
                for iy in range(j,l+1):
                    tile=tiles.setdefault((ix,iy),[])
                    visits+=len(tile)
                    if visits>11000000:return partial
                    for e,f,g,h,r,s,w,eps,key in tile:
                        if a>=g or b>=h or c<=e or d<=f:continue
                        if ix!=max(i,r) or iy!=max(j,s):continue
                        if not _overlap(t,w,min(tol,eps)):continue
                        z=zone['id']
                        label=(key+' + '+z) if z!=key else z
                        return dict(reason='overlap',ids=sorted({key,z}),
                             zh=label+' 的地表在平面上重叠，会重复接收降雨。请裁去屋盖或其他覆盖物下方的地面再导入。',
                             en=label+' has overlapping surfaces in plan. To avoid double counting rain, trim underlying faces and import again.')
                    tile.append(rec)
    return None

def require(site,manual=False):
    risk=site.get('exposure')
    if risk and not (manual is True and risk['reason']=='limit'):
        raise ValueError(risk['zh']+' / '+risk['en'])
