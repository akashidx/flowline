"""Resolve an explicitly selected SWMM longitudinal profile. No hydraulic inference."""
import heapq,math

def resolve(a):
    opt=a.opt.get('profile')
    if not opt:return None
    start=opt.get('start','').strip()
    end=opt.get('end','').strip()
    byname={}
    for k in a.nodes:
        lower=k.casefold()
        byname[lower]=None if lower in byname else k
    def get(name):
        node=byname.get(name.casefold())
        if not node:
            raise ValueError(a.t('找不到唯一的节点 ','No unique node named ')+name)
        return node
    if not start:raise ValueError(a.t('请先输入起点。','Choose a starting node first.'))
    start=get(start)
    end=get(end) if end else None
    if start==end:raise ValueError(a.t('起点和终点不能相同。','Choose two distinct nodes.'))
    if a.nodes[start]=='OUTFALLS':raise ValueError(a.t('起点不能为排口。','The starting node cannot be an outfall.'))
    graph={}
    for code,(kind,row) in sorted(a.links.items()):
        if kind!='CONDUITS' or len(row)<4:continue
        u=byname.get(row[1].casefold());v=byname.get(row[2].casefold())
        try:length=float(row[3])
        except (ValueError,TypeError):continue
        if u and v and length>0 and math.isfinite(length) and a.nodes[u]!='OUTFALLS':
            graph.setdefault(u,[]).append((v,length,code))
    dist={start:0.0};prev={};queue=[(0.,start)]
    while queue:
        total,u=heapq.heappop(queue)
        if total!=dist[u]:continue
        if (u==end if end else a.nodes[u]=='OUTFALLS'):
            result=[]
            while u!=start:
                before,code=prev[u]
                result.append((before,u,code,dist[before],dist[u]))
                u=before
            result.reverse()
            return result
        for v,length,code in graph.get(u,()):
            if total+length<dist.get(v,math.inf):
                dist[v]=total+length
                prev[v]=(u,code)
                heapq.heappush(queue,(total+length,v))
    raise ValueError(a.t('沿管道定义方向无法到达终点，请检查管段连接、长度及方向。','No directed conduit route. Check connections, lengths and direction.'))


def info(a):
    from boards import _section
    try:
        route,_,mapped=_section(a)
        if not route:
            if a.opt.get('profile'):
                raise ValueError(a.t('所选路径缺少有效节点高程。','Missing node levels along this route.'))
            return None
        return dict(start=route[0][0],end=route[-1][1],n=len(route),length=route[-1][4],unit='m' if a.si else 'ft',
                    mapped=mapped,method='directed_shortest' if a.opt.get('profile') else 'auto')
    except ValueError as ex:return dict(error=str(ex))
