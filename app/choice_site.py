"""Bind verified shortlisted concept footprints to delivered, unaltered TINs."""
from pathlib import Path
import csv
import hashlib
import io
import json
import math
import re
import opt_spatial as spatial
import handoff
import plan_session
import storm_design
import lid_variant
import exchange
import choice_plan
import link_audit

__version__='5.7.0'
_AREA=spatial._area
_RING=spatial._ring
_CROSS=spatial._cross
_MODELS=('Analysis.skp','Landscape.blend')


def _need(ok,why):
    if not ok:
        raise ValueError(why)


_SAME='候选、工程与场地并非同一基准 / Shortlist, input and terrain must share the same reference'
_MESH='地形有孔、重叠或边界与原工程不一致 / Incomplete or overlapping TIN, or boundary mismatch'
_LAYOUT='落位范围与可复算方案不一致 / Footprints do not match the reproducible design'
_OWNER='对象、分区或分块不符 / Object, catchment or part mismatch'
_AREA_ERR='改绘保留每块原面积与单元数 / Preserve each footprint area and unit count'
_LIMIT='输入规模过大 / Input size limit exceeded'
_METHOD='各区的措施、面积或单元数与原选案不符 / Zone method, footprint or unit count changed'
_MIX='组合方案与原工程、两阶段输入或用地约束不符 / Mixed plan, stage inputs or land constraints do not match'
_SINGLE=('deseal','rg')


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _real(x):
    return type(x) in (int,float) and abs(x)<1.e12 and math.isfinite(x)


def _decode(data):
    def finite(x):
        v=float(x)
        _need(math.isfinite(v),'无效数值 / Non-finite number')
        return v
    return json.loads(data.decode('utf-8-sig'),object_pairs_hook=handoff._unique,
                      parse_constant=finite,parse_float=finite)


def _equal(x,y):
    def encode(z):
        return json.dumps(z,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))
    return encode(x)==encode(y)


def _read(root,name,mb,digest=None):
    file=handoff._file(root,name)
    _need(file.stat().st_size<=mb*1024**2,_LIMIT)
    data=file.read_bytes()
    _need(not digest or _sha(data)==digest,'文件已改变 / File contents changed')
    return data


class _Bundle:
    """Use only explicitly selected local package folders and manifest-relative paths."""
    def __init__(self,folder,name):
        self.path=Path(folder).absolute()
        _need(self.path.is_dir() and not handoff._linked(self.path.lstat()),'请选择常规目录 / Choose a local folder')
        self.name=name
        data=_read(self.path,name,64)
        self.digest=_sha(data)
        self.doc=_decode(data)
        files=self.doc['files']
        _need(isinstance(files,dict) and 1<=len(files)<=128 and
              len(set(k.casefold() for k in files))==len(files),_LIMIT)
        self.files=files
        self.stamps={}
        total=0
        for rel,digest in files.items():
            p=handoff._file(self.path,rel)
            stat=p.lstat()
            total+=stat.st_size
            _need(total<=2*1024**3 and stat.st_size<=1024**3,_LIMIT)
            _need(re.fullmatch('[0-9a-f]{64}',digest) and handoff._hash(p)==digest,
                  '清单与文件不符 / Manifest digest mismatch')
            self.stamps[rel]=handoff._stamp(stat)

    def read(self,rel,mb=64):
        _need(rel in self.files,'缺少清单项 / Missing manifest entry')
        return _read(self.path,rel,mb,self.files[rel])

    def confirm(self):
        _need(handoff._hash(handoff._file(self.path,self.name))==self.digest and
              all(handoff._stamp(handoff._file(self.path,r).lstat())==st for r,st in self.stamps.items()),
              '校验时文件已改变 / Package changed while reading')


class _FootprintCheck:
    """Replay the official CSV/DXF writer into memory without creating temporary files."""
    def __init__(self):
        self.result={}

    def __truediv__(self,key):
        _need(key in ('Footprints.csv','Footprints.dxf'),_LAYOUT)
        return self

    def open(self,mode,encoding,newline):
        result=self.result
        class Sink(io.StringIO):
            def close(self):
                if not self.closed:
                    result['Footprints.csv']=_sha(self.getvalue().encode(encoding))
                super().close()
        return Sink(newline=newline)

    def write_bytes(self,data):
        self.result['Footprints.dxf']=_sha(data)


def _method(option,row):
    """Only a mixed option carries row-level method tags."""
    if option['kind']=='mixed':
        _need(row.get('method') in _SINGLE,_METHOD)
        return row['method']
    _need(option['kind'] in _SINGLE and 'method' not in row,_METHOD)
    return option['kind']


def _amount(a,b):
    return _real(a) and _real(b) and math.isclose(a,b,abs_tol=1.e-8,rel_tol=1.e-12)


def _mixed_proof(doc,entry):
    """Check the method-to-zone join and all aggregate constraints independently
    from the plan replayer. Source and intermediate digests must form one chain.
    """
    score=entry['score']
    plan=score['plan']
    capacity=doc['capacity']
    stages=plan['stages']
    _need(plan['schema']=='Flowline.storm-plan/1' and plan['kind']=='mixed'
          and plan['source']==capacity['source'] and plan['flow']==capacity['flow']
          and re.fullmatch('[0-9a-f]{64}',plan['plan_sha256'])
          and isinstance(stages,list) and len(stages)==2
          and [s['kind'] for s in stages]==list(_SINGLE)
          and stages[0]['source_sha256']==plan['source_sha256']
          and stages[0]['input_sha256']==stages[1]['source_sha256']
          and stages[1]['input_sha256']==plan['input_sha256'],_MIX)
    joined=[]
    for stage in stages:
        _need(stage['rows'] and stage['flow']==plan['flow'] and
              stage['source']==stage['source_sha256'][:10] and
              stage['id']==stage['input_sha256'][:16] and
              all('method' not in r for r in stage['rows']),_MIX)
        joined.extend(dict(r,method=stage['kind']) for r in stage['rows'])
    rows=_index(plan['rows'],'id')
    _need(_equal(rows,_index(joined,'id')) and
          _amount(math.fsum(r['area_m2'] for r in rows.values()),plan['area_m2']) and
          _amount(math.fsum(r['removed_m2'] for r in rows.values()),plan['removed_m2']) and
          type(plan['units']) is int and plan['units']==sum(r.get('units',0) for r in rows.values()) and
          0<plan['area_m2']<=doc['budget_m2'],_MIX)
    zones=_index(capacity['zones'],'id')
    _need(rows.keys()<=zones.keys(),_MIX)
    for key,row in rows.items():
        base=zones[key]
        area=row['area_m2']
        _need(row['protected'] is False and base['protected'] is False and
              key not in capacity['protected'] and _real(area) and
              0<area<=capacity['caps_m2'].get(key,base['model_m2']) and
              _amount(row['model_m2'],base['model_m2']) and row['before']==base['before'],_MIX)
        if _method(plan,row)=='rg':
            _need(row['after']==row['before'] and type(row['units']) is int and row['units']>0
                  and _amount(row['units']*row['unit_area_m2'],area)
                  and _amount(area*row['before']/100,row['removed_m2']),_METHOD)
        else:
            _need(0<=row['after']<row['before']<=100 and 'units' not in row
                  and 'unit_area_m2' not in row and _amount(area,row['removed_m2']),_METHOD)
    # Binding does not simulate runoff. It checks that the exported assessment
    # and its selected trial consistently describe the same reconstructed INP.
    _need(type(doc['volume_only']) is bool and score['id'] in doc['selection']['pareto'] and
          _equal(score,storm_design._score(plan,doc['selection']['baseline'],
                                           score['design'],doc['volume_only'])),_MIX)
    trials=[t for t in doc['trials'] if t['id']==score['id']]
    _need(len(trials)==1 and trials[0]['kind']=='mixed' and trials[0]['eligible'] is True and
          trials[0]['area_m2']==score['area_m2'] and trials[0]['peak']==score['design']['peak'] and
          trials[0]['volume_m3']==score['design']['volume_m3'],_MIX)
    if entry['role']=='balanced':
        _need(not doc['volume_only'] and score['volume_resolved'] and
              score['peak_drop']>max(1.e-12,score['baseline']['peak']*1.e-6),_MIX)
    goal=doc['goal']
    _need(isinstance(goal,dict) and all(k in ('peak_pct','volume_pct') and _real(v) and
          0<=v<=100 for k,v in goal.items()),_MIX)
    _need((not goal.get('peak_pct') or goal['peak_pct']<=(score['peak_reduction_pct'] or 0)) and
          (not goal.get('volume_pct') or (score['volume_resolved'] and
          goal['volume_pct']<=(plan_session.hydraulic_qa.minimum_reduction_pct(score) or 0))),_MIX)
    h0,h=doc['hydraulic'],entry['hydraulic']
    _need(plan_session.flood_ok(h0,h) and plan_session.hydraulic_qa.compare(h0['audit'],h['audit'])['ok'],_MIX)


def _verify_choices(pack):
    doc=pack.doc
    _need(doc['schema']=='Flowline.search/1' and 1<=len(doc['options'])<=3,
          '需要有入选项的落位方案包 / Choose a nonempty shortlist')
    text=pack.read('00-Reference.inp',12).decode('utf8')
    plan_session.portable(text)
    cap=doc['capacity']
    source=plan_session.digest(text)
    _need(source==doc['source_sha256']==cap['source_sha256'] and
          _equal(cap,storm_design.inspect(text,cap['protected'],caps_m2=cap['caps_m2'])),_SAME)
    rings,areas,scale=spatial._inp(text)
    m=doc['map']
    _need(rings and set(rings)==set(areas) and m['units']=='m' and _real(m['scale']) and
          m['scale']==scale and _equal(m['rings'],rings),_SAME)
    _need(len(rings)<=1000 and sum(map(len,rings.values()))<=100000,_LIMIT)
    _need(_real(doc['setback_m']) and doc['setback_m']>=0 and _real(doc['budget_m2']) and
          isinstance(m['exclusions'],list) and len(m['exclusions'])<=256 and
          sum(map(len,m['exclusions']))<=10000,_LAYOUT)
    for raw in m['exclusions']:
        _need(all(_real(q) for p in raw for q in p),_LAYOUT)
        _RING(raw)
    exchange._boundaries(list(rings.values()))
    roles=[]
    proposals={}
    methods=doc['methods']
    _need(isinstance(methods,list) and 1<=len(methods)<=3 and
          all(k in (*_SINGLE,'mixed') for k in methods) and len(set(methods))==len(methods)
          and ('mixed' not in methods or len(methods)==3),_METHOD)
    for i,entry in enumerate(doc['options'],1):
        s=entry['score']
        plan=s['plan']
        kind=s['kind']
        role=entry['role']
        _need(kind in methods and role in ('peak','volume','least_area','alternative','balanced') and
              (role!='balanced' or kind=='mixed') and s['eligible'] is True and
              plan['kind']==kind and plan['area_m2']==s['area_m2'] and
              plan['source_sha256']==s['source_sha256']==source and
              plan['protected']==cap['protected'] and plan['caps_m2']==cap['caps_m2'] and
              plan['budget_m2']==doc['budget_m2'],_SAME)
        filename=f'{i:02d}-{role}.inp'
        if kind=='mixed':
            import mixed_plan
            _mixed_proof(doc,entry)
            reconstructed=mixed_plan.apply(text,plan)
        else:
            reconstructed=(storm_design if kind=='deseal' else lid_variant).apply(text,plan)
        digest=plan_session.digest(reconstructed)
        _need(plan['input_sha256']==s['input_sha256']==pack.files[filename]==digest and
              plan['id']==s['id']==digest[:16] and s['id'] not in proposals.values(),_SAME)
        proposals[filename]=s['id']
        roles.append(dict(id=s['id'],role=role))
        layout=spatial.place(text,plan,setback_m=doc['setback_m'],avoid=m['exclusions'])
        _need(layout['complete'] and _equal(layout,entry['layout']),_LAYOUT)
        minimum=doc.get('min_piece_m2',0)
        _need(_real(minimum) and minimum>=0 and all(p['area_m2']+1.e-6>=minimum for r in layout['rows'] for p in r['parts']),_LAYOUT)
    _need(sum(r['role']=='balanced' for r in roles)<=1 and
          proposals==doc['proposals'] and roles==doc['selection']['roles'] and
          list(proposals.values())==doc['selection']['recommended'],_SAME)
    check=_FootprintCheck()
    choice_plan.write(check,doc)
    _need(len(check.result)==2 and all(pack.files[k]==v for k,v in check.result.items()),_LAYOUT)
    if any(entry['score']['kind']=='mixed' for entry in doc['options']):
        from choice_reopen import _measures
        _need(pack.files['Measures.csv']==_measures(doc),_METHOD)
    return text,rings,areas


def _same_boundary(a,b):
    # Both rings are already counterclockwise. Do not translate, rotate or scale.
    if len(a)!=len(b):return False
    at=min(range(len(b)),key=lambda i:math.dist(a[0],b[i]))
    return all(math.dist(p,b[(at+i)%len(b)])<=1.e-6 for i,p in enumerate(a))


def _index(rows,field):
    out={}
    for r in rows:
        key=r[field]
        _need(isinstance(key,str) and key.strip() and key not in out,_OWNER)
        out[key]=r
    _need(len({k.casefold() for k in out})==len(out),_OWNER)
    return out


def _verify_site(bundle,text,cap,rings,areas):
    link=bundle.doc
    key=handoff.project_key(text,full=True)
    _need(link['input_sha256']==key and link['inp']==key[:10] and link['flow']==cap['flow'] and
          re.fullmatch('[0-9a-f]{64}',link['sha256']) and any(x in bundle.files for x in _MODELS),_SAME)
    _need(link['units']=='m' and _real(link['scale']) and link['scale']>0 and
          link['count']==link['catchments']==len(rings) and sorted(link['ids'])==sorted(rings) and
          link['parameters']['groups']==0 and link['parameters']['total']==len(rings),_OWNER)
    site=bundle.read('ModelSite.json')
    raw=bundle.read('Surfaces.json')
    records=bundle.read('Parameters.csv',8)
    report=link_audit.audit(text,link,records,site,source=raw)
    _need(report['relation']=='exact' and not report['issues'] and not report['outside'] and
          report['matched']==len(rings) and report['map_unit'] in ('METERS','FEET'),_SAME)
    # The same parser as Design's audit preserves escaped CSV names and rejects
    # case collisions, grouped catchments and parameter-table inconsistencies.
    surface=link_audit._zones(raw)
    zones=link_audit._zones(site,link['inp'])
    table,_=link_audit._table(records,link['inp'],link['ids'])
    params=_index(cap['zones'],'id')
    _need(set(zones)==set(rings)==set(params) and len(surface)==len(zones),_OWNER)
    names={row['id']:surface[row['name']]['name'] for row in table}
    _need(set(names)==set(zones) and len({x.casefold() for x in names.values()})==len(names),_OWNER)
    models={}
    triangles=0
    for k,z in zones.items():
        _need(z['imperv']==params[k]['before'],_OWNER)
        boundary,area,model=spatial._surface(z)
        triangles+=len(model['triangles'])
        _need(triangles<=100000,_LIMIT)
        _need(not model['holes'] and len({i for f in z['faces'] for i in f})==len(z['vertices'])
              and _same_boundary(rings[k],boundary) and
              math.isclose(area,_AREA(rings[k]),rel_tol=1.e-8,abs_tol=1.e-6) and
              math.isclose(area,areas[k],rel_tol=1.e-8,abs_tol=1.e-6),_MESH)
        models[k]=model
    _need(math.isclose(link['area_m2'],math.fsum(areas.values()),rel_tol=1.e-8,abs_tol=1.e-6),_MESH)
    return names,models


def _edit_shape(raw):
    issue='仅可编辑简单凸多边形，3–256 个不同顶点 / Use a simple convex polygon with 3–256 distinct vertices'
    _need(isinstance(raw,list) and 3<=len(raw)<=256 and
          all(isinstance(v,(list,tuple)) and len(v)==2 and all(map(_real,v)) for v in raw),issue)
    pts=_RING(raw)
    _need(len(pts)==len(raw) and all(_CROSS(pts[i-1],p,q)>=0 for i,(p,q) in enumerate(spatial._edges(pts))),issue)
    return [list(p) for p in pts]


def _shift(p,q):
    """Largest vertex-to-opposite-outline distance, insensitive to a new starting corner."""
    def directed(a,b):
        return max(min(spatial._distance(t,u,v) for u,v in spatial._edges(b)) for t in a)
    return max(directed(p,q),directed(q,p))


def _edit(doc,names,edit,identity):
    problem='改绘来源与场地或选案不符 / Edit provenance mismatch'
    _need(edit['schema']=='Flowline.choice-edit/1' and edit['units']=='m' and
          all(edit[k]==v for k,v in identity.items()),problem)
    entry=next((q for q in doc['options'] if q['score']['id']==edit['id']),None)
    _need(entry is not None,problem)
    plan=entry['score']['plan']
    if plan['kind']=='mixed':
        _need(set(edit)=={'schema','units','id','rows',*identity} and isinstance(edit['rows'],list),_METHOD)
    scheduled=_index(plan['rows'],'id')
    inp=_index(edit['rows'],'id')
    out=_index(entry['layout']['rows'],'id')
    _need(set(inp)==set(out)==set(scheduled),_OWNER)
    total=changed=0
    shifts=[]
    deltas=[]
    for key,record in out.items():
        parts=record['parts']
        revised=inp[key]['parts']
        _need(_method(plan,scheduled[key])==record['kind']==_method(plan,inp[key]),_METHOD)
        if plan['kind']=='mixed':
            _need(set(inp[key])=={'id','model','method','parts'} and
                  all(set(q)=={'index','xy'} for q in revised),_METHOD)
        _need(inp[key]['model']==names[key] and len(parts)==len(revised) and
              all(type(q['index']) is int for q in revised) and
              sorted(q['index'] for q in revised)==list(range(1,len(parts)+1)),_OWNER)
        for sub in revised:
            part=parts[sub['index']-1]
            old=part['xy']
            new=_edit_shape(sub['xy'])
            a=_AREA(new)
            delta=a-part['area_m2']
            _need(abs(delta)<=max(1.e-4,part['area_m2']*1.e-6),_AREA_ERR)
            shift=_shift(old,new)
            shifts.append(shift)
            deltas.append(delta)
            total+=1
            changed+=int(shift>1.e-7)
            part.update(xy=new,area_m2=a)
    return dict(id=edit['id'],changed=changed,parts=total,area_delta_m2=math.fsum(deltas),
                max_vertex_shift_m=max(shifts))


def _clearances(doc,rings):
    """Full horizontal clearances, including later parts of the same option."""
    bans=[_RING(r) for r in doc['map']['exclusions']]
    margin=doc['setback_m']
    for entry in doc['options']:
        parts=[(row['id'],part) for row in entry['layout']['rows'] for part in row['parts']]
        blocked=[(None,None,spatial._bounds(p),p) for p in bans]
        blocked.extend((k,None,spatial._bounds(p),p) for k,p in rings.items())
        blocked.extend((None,part,spatial._bounds(part['xy']),part['xy']) for _,part in parts)
        for key,part in parts:
            p=part['xy']
            outer=rings[key]
            bb=spatial._bounds(p)
            bound=spatial._clearance(p,outer,[])
            tests=[q for k,obj,b,q in blocked if k!=key and obj is not part and spatial._near(b,bb,bound)]
            distance=spatial._clearance(p,outer,tests) if tests else bound
            _need(distance>0 and distance>=margin,
                  '超出分区、碰到禁区、与其他分块相交或净距不足 / Outside parcel, exclusion, overlap or insufficient setback')
            part['clearance_m']=distance


def _slope(tri):
    p,q,r=tri
    x,y,z=(v-u for u,v in zip(p,q))
    a,b,c=(v-u for u,v in zip(p,r))
    return 100*math.hypot(y*c-z*b,z*a-x*c)/abs(x*b-y*a)


def _piece(part,tris,number):
    pieces=spatial._project(part,tris)
    weighted=[]
    for fragment in pieces:
        tri=fragment['xyz']
        a=_AREA(tri)
        _need(a>0,'无效投影 / Invalid projected triangle')
        weighted.append((a,_slope(tri)))
    area=math.fsum(a for a,s in weighted)
    heights=[q[2] for pc in pieces for q in pc['xyz']]
    return dict(index=number,xy=[list(p) for p in part['xy']],pieces=pieces,
                area_m2=area,clearance_m=part['clearance_m'],units=part.get('units',0),
                min_z=min(heights),max_z=max(heights),
                slope_pct=math.fsum(a*s for a,s in weighted)/area,
                max_slope_pct=max(s for a,s in weighted),
                surface_m2=math.fsum(a*math.hypot(1,s/100) for a,s in weighted))


def _assemble(doc,link,names,models,choices_sha,link_sha):
    packet=dict(schema='Flowline.choice-site/1',units='m',
                source=link['input_sha256'][:10],source_sha256=doc['source_sha256'],
                choices_sha256=choices_sha,link_sha256=link_sha,
                files={k:link['files'][k] for k in _MODELS if k in link['files']},
                setback_m=doc['setback_m'],options=[])
    n=0
    for i,entry in enumerate(doc['options'],1):
        plan=entry['score']['plan']
        prior=_index(plan['rows'],'id')
        layout=_index(entry['layout']['rows'],'id')
        _need(prior.keys()==layout.keys(),_OWNER)
        option=dict(index=i,id=plan['id'],role=entry['role'],kind=plan['kind'],
                    area_m2=plan['area_m2'],rows=[])
        for key,rec in layout.items():
            params=prior[key]
            method=_method(plan,params)
            _need(rec['kind']==method and rec['status']=='placed' and
                  _amount(rec['area_m2'],params['area_m2']) and rec['parts'],_METHOD)
            if method=='rg':
                _need(type(params['units']) is int and params['units']>0 and
                      all(type(q['units']) is int and q['units']>0 for q in rec['parts']) and
                      sum(q['units'] for q in rec['parts'])==params['units'],_METHOD)
            else:
                _need('units' not in params and all('units' not in q for q in rec['parts']),_METHOD)
            pieces=[_piece(q,models[key]['triangles'],j) for j,q in enumerate(rec['parts'],1)]
            n+=sum(len(q['pieces']) for q in pieces)
            _need(n<=100000,_LIMIT)
            row=dict(id=key,model=names[key],before=params['before'],after=params['after'],
                    units=params.get('units',0),area_m2=params['area_m2'],parts=pieces)
            if plan['kind']=='mixed':row['method']=method
            option['rows'].append(row)
        packet['options'].append(option)
    return packet


def _run(choices,design,edit):
    try:
        a=_Bundle(choices,'Choices.json')
        b=_Bundle(design,'Link.json')
        doc=a.doc
        link=b.doc
        text,rings,areas=_verify_choices(a)
        names,models=_verify_site(b,text,doc['capacity'],rings,areas)
        if edit is not None:
            identity=dict(source=link['inp'],source_sha256=doc['source_sha256'],
                          choices_sha256=a.digest,link_sha256=b.digest)
            change=_edit(doc,names,edit,identity)
        _clearances(doc,rings)
        packet=_assemble(doc,link,names,models,a.digest,b.digest)
        if edit is not None:
            packet['review']=change
        json.dumps(packet,allow_nan=False)
        a.confirm()
        b.confirm()
        return packet
    except (KeyError,IndexError,TypeError,AttributeError,ArithmeticError,OSError,UnicodeError,
            RecursionError,AssertionError,csv.Error,json.JSONDecodeError):
        raise ValueError('文件缺失、格式不符或数据无效 / Missing, malformed or invalid package or edit') from None


def bind(choices,design):
    """Bind a Choices directory to its original Design directory, never a best-fit substitute."""
    return _run(choices,design,None)


def review(choices,design,edit):
    """Recheck the unmodified packages and project one same-parcel, same-area edit onto the original TIN."""
    _need(isinstance(edit,dict),'请选择有效改绘 / A valid edit is required')
    return _run(choices,design,edit)
