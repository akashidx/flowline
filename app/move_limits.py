"""Read-only XY clearance preview for an already verified, original shortlist.

Use prepare once per (original document, packet, option, zone, part). The returned
function owns its geometry and performs no I/O. Discard it when the binding changes.
The final edit must still pass choice_site.review and its terrain projection.
"""
import math

import choice_site as site
import opt_spatial as geo


def _require(ok, code):
    if not ok:
        raise ValueError(code)


def _number(v):
    _require(site._real(v), 'number')
    return float(v)


def _positive(v):
    v=_number(v)
    _require(v>0, 'area')
    return v


def _amount(a,b):
    return math.isclose(_number(a),_number(b),abs_tol=1.e-6,rel_tol=1.e-8)


def _index(rows,field):
    _require(isinstance(rows,list) and len(rows)<=1000, 'rows')
    r=site._index(rows,field)
    _require(r,'rows')
    return r


def _shape(raw):
    pts=site._edit_shape(raw)
    _require(pts==raw,'original')
    return pts


def _clip_point(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1]
    t=((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)
    if t<=0:return list(a)
    if t>=1:return list(b)
    return [a[0]+t*dx,a[1]+t*dy]


def _contact(a,b,c,d):
    # Called only after the engine's segment test. Collinear contact has an
    # endpoint in both closed intervals, including an exact corner-to-corner hit.
    for p,u,v in ((a,c,d),(b,c,d),(c,a,b),(d,a,b)):
        if (geo._cross(u,v,p)==0 and min(u[0],v[0])<=p[0]<=max(u[0],v[0]) and
                min(u[1],v[1])<=p[1]<=max(u[1],v[1])):
            return list(p)
    first=geo._cross(c,d,a)
    last=geo._cross(c,d,b)
    if first==last:return None
    t=max(0.,min(1.,first/(first-last)))
    return [a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]


def _item(kind,key,ring):
    return kind,key,geo._bounds(ring),ring


def _witness(p):
    return [] if p is None else [list(p),list(p)]


def _measure(poly,objects):
    """Mirror opt_spatial._clearance, with witnesses even for violated constraints."""
    bb=geo._bounds(poly)
    edges=list(geo._edges(poly))
    nearest=math.inf
    result=None
    collision=None
    # A real overlapping footprint is more informative than just "outside".
    rank={'zone':0, 'other_zone':1, 'exclusion':2, 'part':3}
    for kind,key,bounds,ring in objects:
        if not geo._near(bb,bounds,nearest):
            continue
        outer=kind=='zone'
        inside=geo._inside(poly[0],ring)
        blocked=None
        if not outer and (inside or geo._inside(ring[0],poly)):
            blocked=('overlap',_witness(poly[0] if inside else ring[0]))
        else:
            for c,d in geo._edges(ring):
                # If this edge is outside the best gap it cannot beat the
                # incumbent or intersect us. Project both ways for concave rings.
                if (min(c[0],d[0])>bb[2]+nearest or min(c[1],d[1])>bb[3]+nearest
                        or max(c[0],d[0])+nearest<bb[0] or max(c[1],d[1])+nearest<bb[1]):
                    continue
                for a,b in edges:
                    if geo._intersects(a,b,c,d):
                        blocked=('contact',_witness(_contact(a,b,c,d)))
                        break
                    # Use the production distance, not the rounded world-coordinate
                    # connector length, even when deciding exact setback equality.
                    dist=geo._distance(a,c,d)
                    if dist<nearest:
                        nearest=dist
                        result=(dist,kind,key,'gap',[list(a),_clip_point(a,c,d)])
                    dist=geo._distance(c,a,b)
                    if dist<nearest:
                        nearest=dist
                        result=(dist,kind,key,'gap',[_clip_point(c,a,b),list(c)])
                if blocked:break
            if outer and not inside and not blocked:
                blocked=('outside',[])
        if blocked:
            if collision is None or rank[kind]>rank[collision[1]]:
                relation,pts=blocked
                collision=(0.,kind,key,relation,pts)
            nearest=0.
    _require(collision is not None or result is not None,'boundary')
    return collision or result


def _snapshot(doc,packet,selected,zone,index):
    _require(type(index) is int and index>0 and isinstance(zone,str) and isinstance(selected,str),'selection')
    _require(doc['schema']=='Flowline.search/1' and doc['map']['units']=='m' and
             packet.get('units','m')=='m' and packet.get('review') is None,'source')
    source=doc['source_sha256']
    # packet.source is the short Design key after CRLF normalization. The
    # source_sha256 values are full digests of the unmodified SWMM text.
    _require(doc['capacity']['source_sha256']==source and
             packet.get('source_sha256',source)==source,'source')
    setback=_number(doc['setback_m'])
    _require(setback>=0 and _number(packet.get('setback_m',setback))==setback,'setback')
    minimum=_number(doc.get('min_piece_m2',0))
    _require(minimum>=0 and 1<=len(doc['options'])<=3,'options')
    entries={o['score']['id']:o for o in doc['options']}
    options=_index(packet['options'],'id')
    _require(len(entries)==len(doc['options']) and selected in entries and selected in options
             and options.keys()<=entries.keys(),'selection')
    entry=entries[selected]
    option=options[selected]
    layout=entry['layout']
    score=entry['score']
    plan=score['plan']
    _require(layout['complete'] is True and layout['units']=='m' and
             _number(layout['setback_m'])==setback and plan['id']==selected and
             score['source_sha256']==plan['source_sha256']==source and
             score['eligible'] is True and score['kind']==plan['kind']==option.get('kind',plan['kind']),'layout')
    rows=_index(option['rows'],'id')
    planned=_index(plan['rows'],'id')
    records=_index(layout['rows'],'id')
    _require(zone in rows and planned.keys()==records.keys()==rows.keys(),'selection')
    caps=doc['capacity']
    base=_index(caps['zones'],'id')
    protected={x.casefold() for x in (*plan['protected'], *caps['protected'])}
    raw=doc['map']['rings']
    exclusions=doc['map']['exclusions']
    _require(1<=len(raw)<=1000 and set(raw)==base.keys() and
             sum(map(len,raw.values()))<=100000 and len(exclusions)<=256 and
             sum(map(len,exclusions))<=10000,'map')
    # The map and exclusions are already metric, even for a FEET source.
    rings={k:geo._ring(ring) for k,ring in raw.items()}
    objects=[_item('zone',zone,rings[zone])]
    objects.extend(_item('exclusion',str(n),geo._ring(r)) for n,r in enumerate(exclusions,1))
    objects.extend(_item('other_zone',k,r) for k,r in rings.items() if k!=zone)
    active=None
    for key,rec in records.items():
        row=rows[key]
        spec=planned[key]
        _require(key.casefold() not in protected and spec.get('protected') is False
                 and base[key].get('protected') is False,'protected')
        typ=site._method(plan,spec)
        _require(rec['status']=='placed' and rec['kind']==row.get('method',typ)==typ and
                 _amount(rec['area_m2'],spec['area_m2']) and
                 _amount(row.get('area_m2',spec['area_m2']),spec['area_m2']),'method')
        _require(spec['area_m2']<=_number(caps['caps_m2'].get(key,base[key]['model_m2']))+1.e-6,
                 'cap')
        original=rec['parts']
        proposed=row['parts']
        _require(0<len(original)==len(proposed)<=16 and
                 all(type(p['index']) is int for p in proposed) and
                 sorted(p['index'] for p in proposed)==list(range(1,len(original)+1)),'index')
        _require(_amount(math.fsum(_positive(q['area_m2']) for q in original),spec['area_m2']),'area')
        for part in proposed:
            j=part['index']
            source_part=original[j-1]
            pts=_shape(part['xy'])
            area=_positive(source_part['area_m2'])
            _require(pts==source_part['xy'] and _amount(part['area_m2'],area)
                     and _amount(geo._area(pts),area) and area+1.e-6>=minimum,'original')
            units=source_part.get('units',0)
            _require(units==part.get('units',units) and ((units>0)==(typ=='rg')),'method')
            if (key,j)==(zone,index):
                active=(pts,area,_positive(part['clearance_m']),_positive(source_part['clearance_m']))
            else:
                objects.append(_item('part',f'{key}:{j}',pts))
    _require(active is not None,'selection')
    original,area,recorded,earlier=active
    before=_measure(original,objects)
    # Planar packets can carry the incremental placement gap. The actual
    # before-distance always includes parts placed later in the same option.
    _require(before[0]>0 and before[0]>=setback and
             (_amount(recorded,before[0]) or _amount(recorded,earlier)),'original')
    return (zone,original,area,objects,before,setback)


def _invalid(reason='invalid'):
    return dict(allowed=False,cause='invalid',distance=0.,required=0.,limit='',kind='zone',
                before=0.,points=[],before_points=[],after_xy=[],reason=reason)


def _preview(state,dx,dy):
    zone,original,area,objects,before,required=state
    dx,dy=_number(dx),_number(dy)
    poly=site._edit_shape([[p[0]+dx,p[1]+dy] for p in original])
    _require(abs(geo._area(poly)-area)<=max(1.e-4,area*1.e-6),'area')
    shift=site._shift(original,poly)
    distance,kind,key,relation,pts=_measure(poly,objects)
    if shift<=1.e-7:
        cause='unchanged'
    elif distance<=0:
        cause='outside' if relation=='outside' else kind
    elif distance<required:
        cause='setback'
    else:
        cause='ok'
    return dict(allowed=cause=='ok',cause=cause,distance=distance,required=required,limit=key,
                kind=kind,before=before[0],points=pts,before_points=[p[:] for p in before[4]],
                before_limit=before[2],before_kind=before[1],after_xy=poly,relation=relation,
                max_vertex_shift_m=shift,shortfall_m=max(0.,required-distance))


_ERRORS=(ValueError,TypeError,KeyError,IndexError,AttributeError,ArithmeticError)


def prepare(doc:dict,packet:dict,selected:str,zone:str,index:int):
    """Capture one unedited, already-bound part. Returns f(dx,dy) in metres."""
    try:
        state=_snapshot(doc,packet,selected,zone,index)
    except _ERRORS as exc:
        reason=str(exc) if isinstance(exc,ValueError) and str(exc).isascii() and str(exc).isalpha() else 'invalid'
        return lambda dx,dy:_invalid(reason)

    def evaluate(dx,dy):
        try:
            return _preview(state,dx,dy)
        except _ERRORS:
            return _invalid('translation')
    return evaluate


def check(doc:dict,packet:dict,selected:str,zone:str,index:int,dx:float,dy:float)->dict:
    """Return exact horizontal clearance and limiting geometry for one translation."""
    return prepare(doc,packet,selected,zone,index)(dx,dy)
