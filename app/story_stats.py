"""Hydrograph evidence for a single spatial section. All reported samples remain intact."""
from datetime import datetime,timedelta
import math
from paint_mesh import check
UNITS={'LPS':('L/s',.001),'CMS':('m³/s',1.),'MLD':('ML/d',1000/86400),'CFS':('ft³/s',.3048**3),
       'GPM':('US gal/min',.003785411784/60),'MGD':('M US gal/d',3785.411784/86400)}

def keytime(s,i):
    return (datetime.fromisoformat(s['start'])+timedelta(seconds=s['step']*i)).isoformat(timespec='seconds')

def pointset(values,slots,focus):
    n=len(values[0])
    if n<=slots*2:return list(range(n))
    keep={0,n-1,focus}
    for i in range(slots):
        l=i*n//slots;r=(i+1)*n//slots
        for row in values:
            keep.add(max(range(l,r),key=row.__getitem__))
            keep.add(min(range(l,r),key=row.__getitem__))
    return sorted(keep)

def _stats(s,pair,focus,unit):
    step=s['step']
    def calc(row):
        check(len(row)==s['n'] and all(math.isfinite(q) for q in row))
        high=max(row)
        maximum=row.index(high)
        return dict(value=row[focus],peak=high,peak_report=maximum+1,peak_time=keytime(s,maximum),
                    volume_m3=math.fsum(a+b for a,b in zip(row,row[1:]))*.5*step*unit if len(row)>1 else None)
    a,b=map(calc,pair)
    return dict(a=a,b=b,difference=b['value']-a['value'],peak_change=b['peak']-a['peak'],
                peak_delta_percent=100*(b['peak']-a['peak'])/a['peak'] if a['peak']>0 else None,
                volume_difference_m3=b['volume_m3']-a['volume_m3'] if s['n']>1 else None)

def describe(meta,proof,zid,index):
    s=meta['series']
    check(zid in proof['zones'] and zid in s['zones'],'请选择改造的汇水区','Select a painted zone')
    check(type(index)is int and 0<=index<s['n'],'报告时刻超出范围','Invalid report index')
    label,unit=UNITS[meta['flow']]
    info=dict(zone=zid,index=index,report=index+1,samples=s['n'],step_s=s['step'],time=keytime(s,index),unit=label,
              flow=meta['flow'],start=keytime(s,0),last=keytime(s,s['n']-1),
              zone_values=_stats(s,s['zones'][zid],index,unit),system=_stats(s,s['system'],index,unit),
              volume_method='trapezoids between saved samples only',subtotal=next(z for z in proof['rows'] if z['id']==zid),
              removed_m2=proof['totals']['removed_m2'])
    return info

def peak_index(meta,zid=None,side=0):
    s=meta['series']
    values=(s['zones'][zid] if zid else s['system'])[side]
    return values.index(max(values))

def window(pair,row,aspect):
    # Use a *common* crop for A and B. Anchor offsets may differ by a subpixel only.
    w,h=pair
    x,y=row['x']*w,row['y']*h
    width=min(.54*w,.84*h*aspect)
    height=width/aspect
    l=max(0,min(w-width,x-width/2));t=max(0,min(h-height,y-height/2))
    box=tuple(round(z) for z in (l,t,l+width,t+height))
    return box,((x-box[0])/(box[2]-box[0]),(y-box[1])/(box[3]-box[1]))
