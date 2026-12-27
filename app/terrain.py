"""Convert metre, Z-up surface meshes into an editable SWMM 5.1 runoff model."""
from collections import defaultdict, deque
from heapq import heappush, heappop, heapify
from math import hypot, isfinite, fsum
from pathlib import Path
from urllib.parse import quote
import json
import os
import shutil
import subprocess
import tempfile


def find_blender():
    """Locate Blender without probing user scenes or starting any programs."""
    options = [os.getenv('BLENDER_PATH')]
    if os.name!='nt':options.append(shutil.which('blender'))
    for root in ('ProgramFiles', 'ProgramW6432'):
        if os.getenv(root):
            folder = Path(os.environ[root]) / 'Blender Foundation'
            options.extend(sorted(folder.glob('Blender */blender.exe'), reverse=True))
    if os.name=='nt':
        from cadfinder7 import registered
        options.extend(registered()['blender'])
    if os.name != 'nt':
        options.append('/Applications/Blender.app/Contents/MacOS/Blender')
    return next((str(Path(p).resolve()) for p in options if p and Path(p).is_absolute()
                 and Path(p).name.lower() in ('blender','blender.exe') and Path(p).is_file()), None)


def _read_blend(path, exe):
    exe = exe or find_blender()
    if not exe or not Path(exe).is_file():
        raise ValueError('请选择 Blender 程序或先导出场地 JSON。 • Choose Blender or export site JSON first.')
    script = Path(__file__).resolve().with_name('blender') / 'swmm_bridge.py'
    if not script.is_file():
        raise FileNotFoundError(str(script))
    with tempfile.TemporaryDirectory(prefix='swmm-blender-') as folder:
        target = Path(folder) / 'site.json'
        command = [str(Path(exe).resolve()), '--background', '--offline-mode', '--factory-startup',
                   '--disable-autoexec', str(path.resolve()), '--python-exit-code', '3',
                   '--python', str(script), '--', 'SWMM_EXPORT', str(target)]
        try:
            p = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=240, cwd=folder, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired:
            raise ValueError("Blender 导出超时，请简化网格。 • Blender timed out. Simplify your mesh.") from None
        if p.returncode or not target.exists():
            raise ValueError('Blender 读取失败。 • Blender failed. ' + p.stdout.decode('utf8', 'replace')[-650:])
        return json.loads(target.read_text(encoding='utf8'))


def _num(value, label, lower=None, upper=None):
    try:
        v = float(value)
        if isfinite(v) and (lower is None or v >= lower) and (upper is None or v <= upper):
            return v
    except (TypeError, ValueError, OverflowError):
        pass
    raise ValueError(f'{label} • 数值超出范围 / Invalid number')


def _cross(a, b, c):
    return (b[0]-a[0]) * (c[1]-a[1]) - (b[1]-a[1]) * (c[0]-a[0])


def _split(points):
    """Ear clipping on the XY footprint, including concave OBJ ground faces."""
    if len(points) == 3:
        yield tuple(points)
        return
    poly = []
    for point in points:
        if not poly or point[:2] != poly[-1][:2]:
            poly.append(point)
    if len(poly) > 1 and poly[-1][:2] == poly[0][:2]:
        poly.pop()
    if len(poly) < 3:
        # Retain vertical sides for the closed-shell test. Their projected
        # area is zero and _geometry omits them from the runoff surface.
        for i in range(2, len(points)):
            yield points[0], points[i-1], points[i]
        return
    total = fsum(_cross(poly[0], poly[i-1], poly[i]) for i in range(2, len(poly)))
    if abs(total) < 1e-12:
        if all(abs(_cross(points[0], points[i-1], points[i])) < 1e-12 for i in range(2,len(points))):
            for i in range(2, len(points)):
                yield points[0], points[i-1], points[i]
        return
    sign = 1 if total > 0 else -1
    while len(poly) > 3:
        for i in range(len(poly)):
            a, b, c = poly[i-2], poly[i-1], poly[i]
            if _cross(a, b, c) * sign <= 0:
                continue
            if any(q not in (a, b, c) and min(sign*_cross(a,b,q), sign*_cross(b,c,q),
                                              sign*_cross(c,a,q)) >= 0 for q in poly):
                continue
            yield a, b, c
            del poly[i-1]
            break
        else:
            raise ValueError('请先将复杂面三角化。 • Triangulate complex or self-crossing faces before import.')
    yield tuple(poly)


def _xyz(values, scale):
    x, y, z = values
    return tuple(_num(float(q)*scale, "XYZ", -1e12, 1e12) for q in (x,y,z))


def _read_obj(path, scale):
    vertices = []
    groups = defaultdict(list)
    name = path.stem
    has_object = False
    with path.open('r', encoding='utf-8-sig', errors='replace') as file:
        for line_no, line in enumerate(file, 1):
            row = line.partition('#')[0].split()
            if len(row) < 2:
                continue
            if row[0] == 'o' or (row[0] == 'g' and not has_object):
                has_object |= row[0] == 'o'
                name = ' '.join(row[1:])
            elif row[0] == 'v':
                vertices.append(_xyz(row[1:4], scale))
            elif row[0] == 'f':
                try:
                    face = [int(p.split('/')[0]) for p in row[1:]]
                    if len(face) < 3 or any(not i or abs(i) > len(vertices) for i in face):
                        raise ValueError
                    groups[name].extend(_split([vertices[i-1 if i>0 else i] for i in face]))
                except (IndexError, ValueError) as err:
                    raise ValueError(f"OBJ • {line_no} • 无效面，请三角化 / Invalid face. Triangulate first.") from err
    return [(name, groups[name], None) for name in sorted(groups)]


def _read_json(data, scale):
    if not isinstance(data, dict) or data.get('format') != 'SWMM-Site/1' or data.get('units') != 'm':
        raise ValueError("请选择插件导出的 JSON。 • Choose a SWMM-Site/1 JSON exported by the add-on.")
    result = []
    try:
        for zone in data['zones']:
            name = str(zone['name'])
            v = [_xyz(point, scale) for point in zone['vertices']]
            faces = []
            for face in zone['faces']:
                if len(face) != 3 or min(face) < 0:
                    raise IndexError
                faces.append(tuple(v[i] for i in face))
            imperv = zone.get('imperv')
            if imperv is not None:
                imperv = _num(imperv, f'{name} • swmm_imperv (%)', 0, 100)
            result.append((name, faces, imperv))
    except (KeyError, TypeError, IndexError) as err:
        raise ValueError('网格数据无效。 • Invalid site mesh.') from err
    return result


def _hull(points):
    def half(items):
        result = []
        for q in items:
            while len(result) > 1 and _cross(result[-2], result[-1], q) <= 0:
                result.pop()
            result.append(q)
        return result[:-1]
    return half(points) + half(reversed(points))


def _outline(tris, points):
    """Trace one simple exterior. SWMM only accepts a single polygon per zone."""
    boundary = set()
    for a, b, c in tris:
        for i, j in ((a,b), (b,c), (c,a)):
            edge = (i[:2], j[:2]) if i[:2] < j[:2] else (j[:2], i[:2])
            if edge in boundary:
                boundary.remove(edge)
            else:
                boundary.add(edge)
    nbr = defaultdict(list)
    for a,b in boundary:
        nbr[a].append(b)
        nbr[b].append(a)
    if nbr and all(len(n) == 2 for n in nbr.values()):
        p = min(nbr)
        ring = [p]
        nxt = min(nbr[p])
        while nxt != ring[0] and len(ring) <= len(nbr):
            previous, p = p, nxt
            ring.append(p)
            x, y = nbr[p]
            nxt = y if x == previous else x
        if len(ring) == len(nbr):
            return ring, False
    return _hull(sorted({p[:2] for p in points})), True


def _geometry(name, triangles, warn):
    up, down = [], []
    for t in triangles:
        double = _cross(*t)
        if double > 1e-12:
            up.append(t)
        elif double < -1e-12:
            down.append(t)
    if not up and not down:
        warn(f'{name} 无有效水平投影，已跳过。', f'{name} skipped. No horizontal footprint.')
        return None
    if up and down:
        # Closed meshes with consistent normals have balanced up/down projections.
        # Check topological closure too so flipped open surfaces do not disappear.
        edges = set()
        for a,b,c in triangles:
            for i,j in ((a,b),(b,c),(c,a)):
                edge = (i,j) if i<j else (j,i)
                edges.symmetric_difference_update((edge,))
        if not edges:
            warn(f'{name} 为封闭体，仅使用法线向上的面，请核对屋顶。', f'{name} is closed. Only upward faces were used. Check the roof.')
        else:
            up.extend(down)
            warn(f'{name} 法线方向混杂，请检查重叠面。', f'{name} has mixed normals. Check overlapping faces.')
    tris = up or down
    points = set(v for t in tris for v in t)
    poly, simplified = _outline(tris, points)
    if simplified:
        warn(f'{name} 边界含多个环或不连续，地图显示凸包，计算仍用三角面。', f'{name} has a complex boundary. Its map uses a convex hull; calculations use the triangles.')
    double_area = fsum(abs(_cross(*t)) for t in tris)
    area = double_area / 2
    if simplified:
        hull_area = abs(fsum(_cross(poly[0], poly[i-1], poly[i]) for i in range(2, len(poly)))) / 2
        if area > hull_area * 1.000001:
            warn(f'{name} 检出重叠投影，建议仅保留地表。', f'{name} has overlapping projections. Keep the exposed surface only.')
    # |horizontal component of the normal| / |vertical component| = rise/run.
    def gradient_numerator(a,b,c):
        x, y, z = (b[i] - a[i] for i in range(3))
        u, v, w = (c[i] - a[i] for i in range(3))
        return hypot(y*w - z*v, z*u - x*w)
    slope = 100 * fsum(gradient_numerator(*t) for t in tris) / double_area
    if slope < .01:
        warn(f'{name} 近乎水平，建模坡度取 0.01%。', f'{name} is nearly flat. Model slope set to 0.01%.')
    if slope > 100:
        warn(f'{name} 坡度超过 100%，请检查坐标轴与单位。', f'{name} slope exceeds 100%. Check axes and units.')
    outlet = min(points, key=lambda p: (p[2], p[0], p[1]))
    dist = max(hypot(x-outlet[0], y-outlet[1]) for x, y, _ in points)
    lo = [min(p[i] for p in points) for i in range(3)]
    hi = [max(p[i] for p in points) for i in range(3)]
    return dict(name=name, area=area, slope=slope, width=area/dist, outlet=list(outlet),
                polygon=[list(p) for p in poly], triangles=tris, bounds=[lo,hi], count=len(tris),
                boundary_approx=bool(simplified))


def _mesh_graph(triangles, name):
    """Build a TIN vertex graph and face adjacency. Only unambiguous 2.5D surfaces."""
    points = sorted({p for tri in triangles for p in tri})
    if any(a[:2] == b[:2] for a,b in zip(points, points[1:])):
        raise ValueError(f'{name} • 同一平面坐标存在多个高程，请先提取单层地表。 / Multiple elevations at one XY. Use a single exposed surface.')
    index = {p:i for i,p in enumerate(points)}
    faces = [tuple(index[p] for p in tri) for tri in triangles]
    adj = [[] for _ in points]
    face_adj = [[] for _ in faces]
    boundary = set()
    edges = {}
    for i, (a,b,c) in enumerate(faces):
        if _cross(points[a],points[b],points[c]) < 0:
            b,c = c,b
        for u,v in ((a,b),(b,c),(c,a)):
            key = (min(u,v),max(u,v))
            if key in edges:
                previous = edges[key]
                if previous is None or previous[0] == u:
                    raise ValueError(f'{name} • 发现重叠或非流形边，请修复地表。 / Overlapping faces or non-manifold edge. Repair the terrain.')
                j = previous[1]
                face_adj[i].append((j,u,v))
                face_adj[j].append((i,u,v))
                edges[key]=None
            else:
                edges[key]=(u,i)
                length = hypot(points[u][0]-points[v][0],points[u][1]-points[v][1])
                adj[u].append((v,length))
                adj[v].append((u,length))
    for (u,v),side in edges.items():
        if side is not None:
            boundary.update((u,v))
    if not boundary:
        raise ValueError(f'{name} • 未找到可排水的外边界。 / No open terrain boundary.')
    return points,faces,adj,face_adj,boundary


def _terrain_flow(points, adj, boundary, fill):
    """Route along steepest graph edges. Fill only the routing surface, never the mesh."""
    z = [round(p[2],6) for p in points]
    raw = z[:]
    if fill:
        # Minimax path to any boundary vertex, via a priority flood.
        visited = set(boundary)
        q = [(z[i],i) for i in boundary]
        heapify(q)
        while q:
            level,u=heappop(q)
            for v,_ in adj[u]:
                if v in visited:
                    continue
                visited.add(v)
                z[v]=max(z[v],level)
                heappush(q,(z[v],v))
    # Traverse a flat to its nearest downslope exit along equal-height edges.
    # An isolated flat with no downhill edge terminates at one representative
    # boundary vertex if possible, otherwise at a local depression.
    dest=[-1]*len(points)
    dist=[float('inf')]*len(points)
    q=[]
    for u,linked in enumerate(adj):
        drops=[((z[v]-z[u])/d, v) for v,d in linked if z[v]<z[u]]
        if drops:
            dest[u]=min(drops)[1]
            dist[u]=0.
            if any(z[v]==z[u] for v,_ in linked):
                q.append((0.,u))
    heapify(q)
    while q:
        du,u=heappop(q)
        if du>dist[u]:
            continue
        for v,d in adj[u]:
            if z[v]!=z[u] or du+d>=dist[v]:
                continue
            dist[v]=du+d
            dest[v]=u
            heappush(q,(dist[v],v))
    for start in range(len(points)):
        if dest[start]!=-1:
            continue
        flat={start}
        todo=[start]
        while todo:
            u=todo.pop()
            for v,_ in adj[u]:
                if dest[v]==-1 and v not in flat and z[v]==z[u]:
                    flat.add(v)
                    todo.append(v)
        root=min(flat, key=lambda i:(i not in boundary,raw[i],i))
        dest[root]=root
        todo=deque([root])
        while todo:
            u=todo.popleft()
            for v,_ in sorted(adj[u]):
                if v in flat and dest[v]==-1:
                    dest[v]=u
                    todo.append(v)
    # Accumulate horizontal route lengths. Paths are acyclic because every
    # edge either goes strictly downhill or approaches a terminal flat exit.
    roots=[-1]*len(points)
    lengths=[0.]*len(points)
    for start in range(len(points)):
        trail=[]
        u=start
        while roots[u]<0 and dest[u]!=u:
            trail.append(u)
            u=dest[u]
        if roots[u]<0:
            roots[u]=u
        for v in reversed(trail):
            nxt=dest[v]
            roots[v]=roots[nxt]
            lengths[v]=lengths[nxt]+hypot(points[v][0]-points[nxt][0],points[v][1]-points[nxt][1])
    return z,dest,roots,lengths,sum(a>b for a,b in zip(z,raw)),max(a-b for a,b in zip(z,raw))


def _basin_regions(points,faces,face_adj,z,roots,lengths,min_area,max_zones):
    """Label whole faces, then agglomerate touching regions only. Every face survives."""
    labels=[roots[min(face,key=lambda u:(z[u],lengths[u],u))] for face in faces]
    region=[-1]*len(faces)
    outlets=[]
    areas=[]
    for seed in range(len(faces)):
        if region[seed]!=-1:
            continue
        rid=len(areas)
        region[seed]=rid
        todo=[seed]
        outlet=labels[seed]
        anchored=False
        area=0.
        while todo:
            i=todo.pop()
            a,b,c=faces[i]
            area+=abs(_cross(points[a],points[b],points[c]))/2
            anchored|=outlet in faces[i]
            for other,_,_ in face_adj[i]:
                if region[other]<0 and labels[other]==outlet:
                    region[other]=rid
                    todo.append(other)
        outlets.append(outlet if anchored else None)
        areas.append(area)

    # Shared-boundary spill levels and lengths determine merge order.
    adj=[{} for _ in areas]
    def link(a,b,level,length):
        old=adj[a].get(b)
        if old:
            level,length=min(level,old[0]),length+old[1]
        adj[a][b]=adj[b][a]=(level,length)
    for i,near in enumerate(face_adj):
        for other,u,v in near:
            a,b=region[i],region[other]
            if i<other and a!=b:
                link(a,b,min(z[u],z[v]),hypot(points[u][0]-points[v][0],points[u][1]-points[v][1]))
    parent=list(range(len(areas)))
    heap=[(outlets[i] is not None,a,i) for i,a in enumerate(areas) if adj[i]]
    heapify(heap)
    remaining=len(areas)
    while heap:
        anchored,area,a=heappop(heap)
        if parent[a]!=a or areas[a]!=area or not adj[a]:
            continue
        if anchored and area>=min_area and remaining<=max_zones:
            break
        # Detached pieces without their own sink join a real receiving zone
        # first. Subsequent merges prefer the lowest saddle, then shared edge.
        b=min(adj[a],key=lambda k:(outlets[k] is None,adj[a][k][0],-adj[a][k][1],-areas[k],k))
        parent[a]=b
        remaining-=1
        areas[b]+=area
        for nb,(level,length) in adj[a].items():
            del adj[nb][a]
            if nb!=b:
                link(b,nb,level,length)
        adj[a].clear()
        if adj[b]:
            heappush(heap,(outlets[b] is not None,areas[b],b))
    parts=defaultdict(list)
    for i,r in enumerate(region):
        while r!=parent[r]:
            parent[r]=parent[parent[r]]
            r=parent[r]
        parts[r].append(i)
    return [(outlets[r],indices) for r,indices in parts.items()],len(set(labels))


def _split_surface(base, options, warn):
    name=base['name']
    triangles=base['triangles']
    points,faces,adj,face_adj,boundary=_mesh_graph(triangles,name)
    z,dest,roots,lengths,filled,depth=_terrain_flow(points,adj,boundary,options['fill'])
    parts,raw=_basin_regions(points,faces,face_adj,z,roots,lengths,options['min_area'],options['max_zones'])
    if max(z)==min(z):
        warn(f'{name} 路由面近乎水平，出口为同高点中的代表点。',f'{name} has a flat routing surface. An equal-height outlet was chosen.')
    if filled:
        warn(f'{name} 仅在判定流向时填平 {filled} 个低洼顶点，最大填深 {depth:.3g} m。请核对实际排水口。',f'{name} routing filled {filled} vertices up to {depth:.3g} m. Verify drainage outlets.')
    if raw>len(parts):
        warn(f'{name} 从 {raw} 个初始出口合并为 {len(parts)} 区。请复核合并处的分水岭。',f'{name} merged {raw} outlet groups into {len(parts)} zones. Check merged divides.')
    if len(parts)>options['max_zones']:
        warn(f'{name} 存在断开的网格，分区数可能超过上限。',f'{name} has disconnected surfaces. The zone limit is a target.')
    if len(parts)>1 and any(sum(abs(_cross(*triangles[i])) for i in part)/2<options['min_area'] for _,part in parts):
        warn(f'{name} 中孤立区域无法合并到相邻面。',f'{name} has small isolated regions with no neighbour for merging.')
    def rank(item):
        outlet,indices=item
        return points[outlet] if outlet is not None else min(q for i in indices for q in triangles[i])
    zones=[]
    for number,(outlet,indices) in enumerate(sorted(parts,key=rank),1):
        zone_name=f'{name} · B{number:02}' if len(parts)>1 else name
        zone=_geometry(zone_name,[triangles[i] for i in indices],warn)
        verts={v for i in indices for v in faces[i]}
        if outlet is None:
            outlet=min(verts,key=lambda v:(z[v],v))
            warn(f'{zone_name} 与主出口不连通，采用区内低点。',f'{zone_name} is isolated. A local low point was selected.')
        location=points[outlet]
        length=max(hypot(points[u][0]-location[0],points[u][1]-location[1]) for u in verts)
        # Show a representative path from the longest upstream branch of the
        # retained sink. Do not invent an uphill path across a merged divide.
        starts=(u for u in verts if roots[u]==outlet)
        current=max(starts,key=lambda u:(lengths[u],-u),default=outlet)
        path=[current]
        while current!=outlet and dest[current]!=current:
            current=dest[current]
            path.append(current)
        last_outside=max((i for i,v in enumerate(path) if v not in verts),default=-1)
        path=path[last_outside+1:]
        route_length=lengths[path[0]] if path else 0.
        if len(path)>128:
            path=[path[i*(len(path)-1)//127] for i in range(128)]
        zone.update(sourceName=name,outlet=list(location),width=zone['area']/length,
                    outletType='boundary' if outlet in boundary else 'sink',
                    path=[list(points[u]) for u in path],routeLength=route_length)
        zones.append(zone)
    pits=sum(z['outletType']=='sink' for z in zones)
    if pits:
        warn(f'{name} 有 {pits} 个内洼出口，默认自由排水可能高估出流。请核对蓄水与排水条件。',f'{name} has {pits} interior sinks. Free outfalls can overstate discharge. Check storage and drainage.')
    if abs(fsum(z['area'] for z in zones)-base['area'])>max(1e-8,1e-10*base['area']):
        raise ValueError('分区面积校验失败。 / Area conservation failed during partitioning.')
    return zones,dict(initial=raw,filled=filled,maxDepth=depth,pits=pits)


def _preview_surface(zones, bounds, count):
    """Cluster vertices for large previews only. Preserve a full surface wherever possible."""
    low,high=bounds
    dx,dy=high[0]-low[0],high[1]-low[1]
    # A shared XY grid keeps adjoining zones aligned. Boundary clusters use
    # the original extreme X/Y coordinate to keep the outer extents intact.
    spacing=max((dx*dy/3000)**.5, max(dx,dy)/1200)
    cell={}
    centers={}
    for zone in zones:
        for tri in zone['triangles']:
            for p in tri:
                if p in cell:
                    continue
                key=round((p[0]-low[0])/spacing),round((p[1]-low[1])/spacing)
                cell[p]=key
                q=centers.setdefault(key,[0.,0.,0.,0,None,None])
                q[0]+=p[0];q[1]+=p[1];q[2]+=p[2];q[3]+=1
                for i in (0,1):
                    if p[i]==low[i] or p[i]==high[i]:
                        q[4+i]=p[i]
    for key,(x,y,z,n,bx,by) in centers.items():
        centers[key]=(x/n if bx is None else bx,y/n if by is None else by,z/n)
    for zone in zones:
        original=zone['triangles']
        limit=max(1,round(7000*len(original)/count))
        reduced=[]
        seen=set()
        for a,b,c in original:
            t=centers[cell[a]],centers[cell[b]],centers[cell[c]]
            if t[0]==t[1] or t[0]==t[2] or t[1]==t[2]:
                continue
            face=tuple(sorted(t))
            if face not in seen and abs(_cross(*t))>1e-12:
                seen.add(face)
                reduced.append(t)
        if not reduced or len(original)<=10:
            reduced=original
        # Bound frontend payloads for extremely fragmented or elongated meshes.
        if len(reduced)>max(1,limit*2):
            reduced=[reduced[i*len(reduced)//limit] for i in range(limit)]
        zone['triangles']=reduced


def read_site(path, blender_exe=None, scale=1.0, split=None, *, original_faces=None):
    """Import OBJ, Blender-exported JSON or a .blend via a separate background process."""
    scale = _num(scale, 'Scale', 1e-12, 1e12)
    path = Path(path)
    warnings = []
    def warn(zh, en):
        warnings.append(dict(zh=zh,en=en))
    suffix = path.suffix.lower()
    if suffix == '.obj':
        groups = _read_obj(path, scale)
        warn("OBJ 按 Z 轴向上读取，默认每单位 1 米，请核对尺度。", "OBJ is Z-up. Default scale is one metre per unit. Confirm dimensions.")
    elif suffix in ('.json', '.blend'):
        data = _read_blend(path, blender_exe) if suffix == '.blend' else json.loads(path.read_text(encoding='utf-8-sig'))
        groups = _read_json(data, scale)
        if data.get('source') == 'visible':
            warn("没有选中网格，导入了所有可见网格。", "No selected meshes. Imported all visible meshes.")
    else:
        raise ValueError('支持 .blend、.obj 和场地 JSON。 • Choose .blend, .obj or site JSON.')
    zones = []
    summary = None
    if split is not None:
        if not isinstance(split,dict):
            raise ValueError('分区参数无效。 / Invalid partition options.')
        max_count=_num(split.get('max_zones',12),'Max zones',1,500)
        if not max_count.is_integer() or not isinstance(split.get('fill',True),bool):
            raise ValueError('分区参数无效。 / Invalid partition options.')
        options=dict(min_area=_num(split.get('min_area',50),'Min area (m²)',0),
                     max_zones=int(max_count),fill=split.get('fill',True))
        summary=dict(options=options,objects=0,initial=0,filled=0,maxDepth=0,pits=0)
    for idx,(name, tris, imperv) in enumerate(groups):
        zone = _geometry(name, tris, warn)
        if not zone:
            continue
        if summary is None:
            partitions=[zone]
        else:
            partitions,stats=_split_surface(zone,options,warn)
            summary['objects']+=1
            for key in ('filled','initial','pits'):
                summary[key]+=stats[key]
            summary['maxDepth']=max(summary['maxDepth'],stats['maxDepth'])
        for part in partitions:
            part.update(id='S'+str(len(zones)+1),imperv=imperv)
            if summary is None and suffix in ('.json','.blend'):
                metadata=data['zones'][idx].get('blender')
                if isinstance(metadata,dict) and isinstance(metadata.get('sourceId'),str):
                    part['swmm_id']=metadata['sourceId']
            zones.append(part)
    if not zones:
        raise ValueError('无可用地表，请检查网格及 Z 轴方向。 • No usable surface. Check meshes and Z axis.')
    bounds = [[fn(z['bounds'][side][i] for z in zones) for i in range(3)] for side, fn in enumerate((min, max))]
    count = sum(z['count'] for z in zones)
    import exposure
    exposure_issue=exposure.verify(zones,bounds,count)
    if original_faces is not None and count<=100000:
        original_faces.update((z['id'],z['triangles']) for z in zones)
    if count > 7000:
        _preview_surface(zones,bounds,count)
        warn("预览网格已简化，窄小区域可能失真。计算使用全部有效面。", "Display mesh simplified. Narrow areas may appear distorted. Calculations use every valid face.")
    warn('每个分区独立排水，请核对重叠投影、低点、宽度和下渗参数。', 'Zones drain independently. Check overlaps, low points, widths and infiltration.')
    result=dict(zones=zones, area=fsum(z['area'] for z in zones), warnings=warnings, bounds=bounds, count=count)
    if exposure_issue:
        result['exposure']=exposure_issue
    if summary is not None:
        result['partition']=summary
        if len({z['name'] for z in zones})!=len(zones):
            raise ValueError('分区名称冲突，请重命名网格。 / Generated zone names collide. Rename the source meshes.')
    return result


def build_inp(site, rain=50, imperv=60):
    """One hour of uniform rain, followed by five hours without rain."""
    rain = _num(rain, 'Rain (mm/h)', 0)
    imperv = _num(imperv, 'Impervious (%)', 0, 100)
    groups = {s: [] for s in ['SUBCATCHMENTS','SUBAREAS','INFILTRATION','OUTFALLS','COORDINATES','POLYGONS']}
    for i, zone in enumerate(site['zones'], 1):
        sid, oid = f'S{i}', f'O{i}'
        area = _num(zone['area'], 'Area (m²)', 1e-8) / 10000
        width = _num(zone['width'], 'Width (m)', 1e-8)
        slope = max(.01, _num(zone['slope'], 'Slope (%)', 0))
        percent = imperv if zone.get('imperv') is None else _num(zone['imperv'], 'Impervious (%)', 0, 100)
        x,y,z = _xyz(zone['outlet'], 1.)
        # Round-trip source names without injecting INP delimiters or non-ASCII
        # text into legacy SWMM files. SWMM ignores everything after ';'.
        label = quote(str(zone.get("name",sid)), safe='')
        comment = f' ;SWMM_ZONE={label}' if len(label) < 800 else ''
        if zone.get('sourceName') and zone['sourceName']!=zone['name']:
            source=quote(zone['sourceName'],safe='')
            if len(source)+len(label)>830:
                raise ValueError('场地名称太长，请缩短以便结果回传。 / Shorten source names to preserve result mapping.')
            comment += f' SWMM_SOURCE={source}'
        groups['SUBCATCHMENTS'].append(f'{sid} RG1 {oid} {area:.12g} {percent:.10g} {width:.10g} {slope:.10g} 0{comment}')
        groups['SUBAREAS'].append(f'{sid} 0.013 0.15 1.5 4 25 OUTLET')
        groups['INFILTRATION'].append(f'{sid} 75 6 4 7 0')
        groups['OUTFALLS'].append(f'{oid} {z:.12g} FREE NO')
        groups['COORDINATES'].append(f'{oid} {x:.14g} {y:.14g}')
        for px,py in zone['polygon']:
            groups['POLYGONS'].append(f'{sid} {_num(px,"X"):.14g} {_num(py,"Y"):.14g}')
    (x0,y0,_), (x1,y1,_) = site['bounds']
    pad = max(x1-x0, y1-y0) * .1
    groups['MAP'] = [f'DIMENSIONS {x0-pad:.14g} {y0-pad:.14g} {x1+pad:.14g} {y1+pad:.14g}', 'UNITS METERS']
    groups['SYMBOLS'] = [f'RG1 {x0:.14g} {y1+pad*.6:.14g}']
    groups['TIMESERIES'] = [f'Storm 01/01/2025 00:{i:02d} {rain:.10g}' for i in range(0,60,5)] + ['Storm 01/01/2025 01:00 0']
    text = """[TITLE]
Surface runoff | Independent outlets
; Synthetic 1-hour storm. Verify terrain parameters, soils and routing before use.

[OPTIONS]
FLOW_UNITS LPS
INFILTRATION HORTON
FLOW_ROUTING KINWAVE
START_DATE 01/01/2025
START_TIME 00:00:00
REPORT_START_DATE 01/01/2025
REPORT_START_TIME 00:00:00
END_DATE 01/01/2025
END_TIME 06:00:00
REPORT_STEP 00:01:00
WET_STEP 00:00:30
DRY_STEP 00:05:00
ROUTING_STEP 00:00:15

[RAINGAGES]
RG1 INTENSITY 0:05 1.0 TIMESERIES Storm

[REPORT]
INPUT NO
CONTROLS NO
SUBCATCHMENTS ALL
NODES ALL
LINKS ALL
"""
    for section, rows in groups.items():
        text += f'\n[{section}]\n' + '\n'.join(rows) + '\n'
    return text
