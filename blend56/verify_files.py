"""Independent movement, TIN interpolation, drawing and native readback checks.

No use of the production spatial projection, perimeter or slope helpers. The
SKP cross-read alone uses the shipped C-API bridge. Blender geometry snapshots
are captured by native_probe.py during the UI exercise and pinned by SHA-256.
"""
from pathlib import Path
from collections import Counter
from xml.etree import ElementTree as ET
import sys,os,tempfile,math,csv,struct,json

from verify_ui import HERE,WORK,APP,SKP,BLENDER,load,save,inventory,sha,validate_switch
sys.path[:0]=[str(WORK/'testdeps'),str(APP)]
sys.dont_write_bytecode=True
from pypdf import PdfReader
from PIL import Image,ImageChops
from psd_tools import PSDImage
import choice_skp

DX,DY=31.25,-18.5


def close(x,y,tol=1.e-7):
    assert math.isfinite(x) and math.isfinite(y) and abs(x-y)<=tol,(x,y,abs(x-y),tol)


def pairs(p):
    return zip(p,p[1:]+p[:1])


def turn(a,b,p):
    return (b[0]-a[0])*(p[1]-a[1])-(p[0]-a[0])*(b[1]-a[1])


def signed(poly):
    return math.fsum(x[0]*y[1]-y[0]*x[1] for x,y in pairs(poly))/2.


def ring_error(a,b):
    assert len(a)==len(b)>0
    return min(max(math.dist(p,ring[(idx+i)%len(b)]) for i,p in enumerate(a))
               for ring in (b,list(reversed(b))) for idx in range(len(b)))


def clip(ring,tri):
    """Clip the footprint to each terrain triangle, opposite to production's clip direction."""
    tri=tri if signed(tri)>0 else tri[::-1]
    out=ring[:]
    for a,b in pairs(tri):
        result=[]
        for x,y in pairs(out):
            u,v=turn(a,b,x),turn(a,b,y)
            if u>=0:result.append(x)
            if u*v<0:
                t=u/(u-v)
                result.append([(1-t)*p+t*q for p,q in zip(x,y)])
        out=result
    return out


def fit(triangle):
    """Return exact z = z0+ax*(x-x0)+ay*(y-y0) coefficients."""
    (x,y,z),(x1,y1,z1),(x2,y2,z2)=triangle
    det=(x1-x)*(y2-y)-(x2-x)*(y1-y)
    assert det!=0
    ax=((z1-z)*(y2-y)-(z2-z)*(y1-y))/det
    ay=((x1-x)*(z2-z)-(x2-x)*(z1-z))/det
    return lambda p:z+(p[0]-x)*ax+(p[1]-y)*ay,math.hypot(ax,ay)


def segment(p,a,b):
    vx,vy=b[0]-a[0],b[1]-a[1]
    wx,wy=p[0]-a[0],p[1]-a[1]
    t=max(0.,min(1.,(vx*wx+vy*wy)/(vx*vx+vy*vy)))
    return math.hypot(wx-t*vx,wy-t*vy)


def distance(ring,bounds):
    def one(p,q):
        return min(segment(v,a,b) for v in p for a,b in pairs(q))
    return min(min(one(ring,r),one(r,ring)) for r in bounds)


def contains(triangle,p):
    ori=1 if signed(triangle)>0 else -1
    return all(ori*turn(u,v,p)>=-2.e-6 for u,v in pairs(triangle))


def measurement(part,zone,barriers):
    ring=part['xy']
    all_tri=[[zone['vertices'][i] for i in face] for face in zone['faces']]
    clips=[]
    heights=[]
    for t in all_tri:
        poly=clip(ring,t)
        if len(poly)<3:continue
        footprint=abs(signed(poly))
        if footprint<=1.e-10:continue
        height,gradient=fit(t)
        heights.extend(height(q) for q in poly)
        clips.append((footprint,gradient,t,height))
    total=math.fsum(q[0] for q in clips)
    close(total,abs(signed(ring)))
    close(total,part['area_m2'])
    result=dict(area_m2=total,min_z=min(heights),max_z=max(heights),
                max_slope_pct=100*max(q[1] for q in clips),
                slope_pct=100*math.fsum(q[0]*q[1] for q in clips)/total,
                surface_m2=math.fsum(q[0]*math.hypot(1.,q[1]) for q in clips),
                clearance_m=distance(ring,barriers))
    for key in result:close(result[key],part[key])
    covered=surface=0.
    for fragment in part['pieces']:
        xyz=fragment['xyz']
        assert len(xyz)==3 and fragment['alpha']==255
        assert all(any(contains(t,p) and abs(z(p)-p[2])<1.e-7 for _,_,t,z in clips) for p in xyz)
        assert any(all(contains(t,p) for p in xyz) for _,_,t,z in clips)
        assert all(all(turn(a,b,p)>-1.e-6 for a,b in pairs(ring)) for p in xyz)
        a,b,c=xyz
        # Use the 3D cross product for a second surface-area check.
        ux,uy,uz=[u-v for u,v in zip(b,a)]
        vx,vy,vz=[u-v for u,v in zip(c,a)]
        covered+=abs(signed(xyz))
        surface+=math.hypot(uy*vz-uz*vy,uz*vx-ux*vz,ux*vy-uy*vx)/2.
    close(covered,total);close(surface,result['surface_m2'])
    result.update(source_triangles=len(clips),projected_triangles=len(part['pieces']))
    return result


def parts(packet):
    return {(o['index'],r['id'],p['index']):(o,r,p) for o in packet['options'] for r in o['rows'] for p in r['parts']}


def checks_terrain(doc,site,folder,packet):
    terrain={s['name']:s for s in site['zones']}
    footprints=parts(packet)
    rows=list(csv.DictReader((folder/'Terrain.csv').open(encoding='utf-8-sig')))
    assert len(footprints)==len(rows)
    table={(int(row['option']),row['id'],int(row['part'])):row for row in rows}
    values={}
    for key,(o,r,p) in footprints.items():
        obstacles=[*doc['map']['rings'].values(),*doc['map']['exclusions']]
        obstacles.extend(v[2]['xy'] for k,v in footprints.items() if k!=key and k[0]==key[0])
        val=measurement(p,terrain[r['model']],obstacles)
        assert val['clearance_m']>=packet['setback_m']
        data=table[key]
        assert data['purpose']==o['role'] and data['method']==o['kind']
        assert data['model']==r['model'] and int(data['units'])==p['units']
        for name,col in [('area_m2','area_plan_m2'),('min_z','min_z_m'),('max_z','max_z_m'),
                         ('slope_pct','mean_slope_pct'),('max_slope_pct','max_slope_pct'),
                         ('surface_m2','surface_m2'),('clearance_m','clearance_m')]:
            close(val[name],float(data[col]))
        values['/'.join(map(str,key))]=val
    return values


def check_blender(native,site,packet,folder,selected):
    assert native['digest']==sha(folder/'Choices.blend') and not native['online']
    assert len(native['terrain'])==len(site['zones'])
    error=0.
    for zone in site['zones']:
        terrain=native['terrain'][zone['name']]
        assert terrain['model']==zone['name']
        close(terrain['imperv'],zone['imperv'])
        assert len(terrain['vertices'])==len(zone['vertices']) and terrain['faces']==zone['faces']
        for a,b in zip(terrain['vertices'],zone['vertices']):
            error=max(error,math.dist(a,b))
    assert error<.0001
    high=max(v[2] for g in native['terrain'].values() for v in g['vertices'])
    overlays=native['overlays']
    keys={(o['id'],o['zone'],o['part'],o['role']):o for o in overlays}
    assert len(keys)==len(overlays)==2*len(parts(packet))
    xy_error=mesh_error=0.
    for o,r,p in parts(packet).values():
        base=(o['id'],r['id'],p['index'])
        poly=keys[(*base,'XY')]
        mesh=keys[(*base,'TIN')]
        assert poly['visible']==mesh['visible']==(o['id']==selected)
        ring=[poly['vertices'][i][:2] for i in poly['faces'][0]]
        xy_error=max(xy_error,ring_error(ring,p['xy']))
        for v in poly['vertices']:close(v[2],high+.12,.00001)
        assert len(mesh['faces'])==len(p['pieces'])
        for triangle,piece in zip(mesh['faces'],p['pieces']):
            pts=[mesh['vertices'][i] for i in triangle]
            true=[[x,y,z-.03] for x,y,z in pts]
            mesh_error=max(mesh_error,ring_error(true,piece['xyz']))
    assert max(xy_error,mesh_error)<.00001
    return dict(blender=native['blender'],terrain_max_error_m=error,
                xy_max_error_m=xy_error,display_max_error_without_lift_m=mesh_error)


def check_skp(design,folder,packet):
    worst=0.
    for o in packet['options']:
        read=choice_skp.extract(str(SKP),design/'Analysis.skp',folder/'ChoiceSite.json',folder/'Choices.skp',o['id'])
        assert read['id']==o['id'] and read['units']=='m'
        assert read['source_sha256']==packet['source_sha256']
        assert len(read['rows'])==len(o['rows'])
        for row,answer in zip(o['rows'],read['rows']):
            assert row['id']==answer['id'] and len(row['parts'])==len(answer['parts'])
            for p,q in zip(row['parts'],answer['parts']):
                assert p['index']==q['index']
                worst=max(worst,ring_error(p['xy'],q['xy']))
    assert worst<.00001,worst
    return dict(options=len(packet['options']),max_skp_xy_error_m=worst)


def check_cad(folder,ring):
    rows=list(csv.DictReader((folder/'Footprints.csv').open(encoding='utf-8-sig')))
    exported=[[float(r['x_m']),float(r['y_m'])] for r in rows if r['option']=='2' and r['catchment']=='S6']
    close(ring_error(ring,exported),0.)
    text=(folder/'Footprints.dxf').read_text('utf-8-sig').splitlines()
    kv=[(int(a),b) for a,b in zip(text[0::2],text[1::2])]
    assert (9,'$INSUNITS') in kv and kv[kv.index((9,'$INSUNITS'))+1]==(70,'6')
    entities=[]
    for k,v in kv:
        if k==0:entities.append([])
        if entities:entities[-1].append((k,v))
    entity,=[g for g in entities if (0,'LWPOLYLINE') in g and (8,'FL_02_RG') in g]
    assert (70,'1') in entity and (90,str(len(ring))) in entity
    shape=[[x,y] for x,y in zip([float(v) for k,v in entity if k==10],[float(v) for k,v in entity if k==20])]
    close(ring_error(ring,shape),0.)
    return len(shape)


def graphic(folder,stem):
    prefix=folder/stem
    psd=PSDImage.open(prefix.with_suffix('.psd'))
    image=Image.open(prefix.with_suffix('.png'))
    assert psd.size==image.size
    svg=ET.parse(prefix.with_suffix('.svg'))
    a=Counter(t.text for t in psd.descendants() if t.kind=='type')
    b=Counter(' '.join(''.join(t.itertext()).split()) for t in svg.iter() if t.tag.endswith('text'))
    assert a==b and a,dict(missing=list((b-a).elements())[:4],extra=list((a-b).elements())[:4])
    diff=ImageChops.difference(image.convert('RGB'),psd.topil().convert('RGB'))
    error=max(hi for lo,hi in diff.getextrema())
    assert error<=4,error
    page,=PdfReader(prefix.with_suffix('.pdf')).pages
    dims=[float(d)*25.4/72 for d in (page.mediabox.width,page.mediabox.height)]
    close(dims[0],420,.2);close(dims[1],297,.2)
    assert image.size==(2480,1754)
    if stem=='Revised':
        assert any('改绘' in k for k in a)
    return dict(type_layers=sum(a.values()),pixels=image.size,physical_mm=dims,
                max_psd_png_channel_delta=error,sha256=sha(prefix.with_suffix('.psd')))


def svg_move(issued,revised):
    old,new=ET.parse(issued/'Plans/Choices.svg'),ET.parse(revised/'Revised.svg')
    def changes(name):
        before,after=[[t.attrib for t in tree.iter() if t.tag.endswith('}'+name)] for tree in [old,new]]
        assert len(before)==len(after), (name,len(before),len(after))
        return [(t,u) for t,u in zip(before,after) if t!=u]
    (a,b),=changes('polygon')
    (c,d),=changes('circle')
    assert not changes('polyline')
    x,y=float(d['cx'])-float(c['cx']),float(d['cy'])-float(c['cy'])
    assert x>0 and y>0
    close(x/DX,y/-DY,.00015)
    def vertices(o):return [tuple(map(float,p.split(','))) for p in o['points'].split()]
    assert len(vertices(a))==len(vertices(b))==8
    for (u,v),(r,s) in zip(vertices(a),vertices(b)):
        close(r-u,x,.0021)
        close(s-v,y,.0021)
    return dict(translation_svg=[x,y],moved_polygons=1,moved_circles=1,changed_hydrographs=0)


def files(folder):
    record=load(folder/'Placement.json')
    for rel,digest in record['files'].items():
        p=(folder/rel).resolve()
        assert p.is_relative_to(folder) and sha(p)==digest
    return record


def run(job,expect_detail=False):
    assert job.parent==HERE and job.name.startswith('loop-')
    os.chdir(job)
    local=Path(tempfile.mkdtemp(prefix='checks-',dir=job))
    tempfile.tempdir=str(local)
    os.environ.update(TMP=str(local),TEMP=str(local),TMPDIR=str(local),PYTHONDONTWRITEBYTECODE='1')
    ui=load(job/'ui.json')
    design=(WORK/ui['design']).resolve()
    assert design.is_relative_to(WORK) and inventory(design)==load(job/'source-inventory.json')
    assert '超出分区' in ui['outside_message'] and not ui['page_errors']
    issued,revised=job/ui['issued'],job/ui['revised']
    assert issued.parent==revised.parent==job
    plan=load(issued/'Plans'/'Choices.json')
    site=load(design/'ModelSite.json')
    a,b=load(issued/'ChoiceSite.json'),load(revised/'ChoiceSite.json')
    current=ui['selected']
    ui_before=load(job/'issue-native.json')
    ui_after=load(job/'review-native.json')
    assert ui_before['terrain']==ui_after['terrain']
    assert files(issued)['id']==files(revised)['id']==current
    assert plan['options'][1]['score']['id']==current
    for folder,doc in [(issued,a),(revised,b)]:
        assert doc['source_sha256']==ui['original']==plan['source_sha256']
        assert doc['link_sha256']==sha(design/'Link.json')
        assert doc['choices_sha256']==sha(issued/'Plans'/'Choices.json')
        for name,digest in doc['files'].items():assert sha(design/name)==digest
    original,shifted=parts(a),parts(b)
    key=(2,'S6',1)
    assert original.keys()==shifted.keys() and len(original)==4
    for k in original:
        if k!=key:assert original[k][2]==shifted[k][2]
    old=original[key][2];new=shifted[key][2]
    assert old['units']==new['units']==6
    assert original[key][0]['kind']==shifted[key][0]['kind']=='rg'
    expected=[[x+DX,y+DY] for x,y in old['xy']]
    close(ring_error(expected,new['xy']),0.,1.e-9)
    for tag in ['Moved','Outside']:
        probe=load(job/(tag+'.json'))
        assert sha(job/(tag+'.blend'))==probe['sha256']
        if tag=='Moved':
            close(probe['dx'],DX)
            close(probe['dy'],DY)
            close(ring_error([q[:2] for q in probe['after']],new['xy']),0.,1.e-5)
        else:
            assert all(q[0]>max(x for x,y in plan['map']['rings']['S6']) for q in probe['after'])
    edit=load(revised/'Edit.json')
    assert edit['id']==current and edit['rows'][0]['id']=='S6'
    close(ring_error(edit['rows'][0]['parts'][0]['xy'],new['xy']),0.)
    assert b['review']['id']==current and b['review']['changed']==1
    close(b['review']['max_vertex_shift_m'],math.hypot(DX,DY))
    close(b['review']['area_delta_m2'],0.)
    result=dict(selected=current,shift_xy_m=[DX,DY],distance_m=math.hypot(DX,DY),rejected_outside=ui['outside_message'],
                terrain_unchanged=True,original_project_unchanged=True)
    for label,native,folder,doc in [('issued',ui_before,issued,a),('revised',ui_after,revised,b)]:
        measured=checks_terrain(plan,site,folder,doc)
        values=measured['2/S6/1']
        close(values['area_m2'],800.)
        close(values['surface_m2'],800.0624975588,.000001)
        info=ui['issued_message' if label=='issued' else 'revision_message']
        for name in ['min_z','max_z','clearance_m','max_slope_pct']:
            assert format(values[name],'.2f') in info
        count=check_cad(folder/'Plans' if label=='issued' else folder,parts(doc)[key][2]['xy'])
        detail=dict(name=folder.name,native=check_blender(native,site,doc,folder,current),terrain=measured,
                    dxf_csv_vertices=count)
        result[label]=detail
        print(label,'S6',values,flush=True)
        detail['skp']=check_skp(design,folder,doc)
    assert result['issued']['terrain']['2/S6/1']['source_triangles']==1
    assert result['revised']['terrain']['2/S6/1']['source_triangles']==2
    if 'switch' in ui:
        assert load(job/'switch.json')==ui['switch']
        result['switch_checked']=validate_switch(ui['switch'],result['issued']['terrain']['2/S6/1'],
                                                 result['revised']['terrain']['2/S6/1'])
    else:
        result['switch_checked']=False
        print('Legacy evidence only. No synchronized values captured.')
    result['art']={p.relative_to(revised).with_suffix('').as_posix():graphic(p.parent,p.stem)
                   for p in revised.rglob('*.psd') if not p.is_relative_to(revised/'Plans')}
    assert 'Revised' in result['art']
    if expect_detail:
        assert result['switch_checked'],'Run verify_ui.py again after integrating the switch fix.'
        assert len(result['art'])>=2,'A second editable A3 plate was expected'
    result['svg']=svg_move(issued,revised)
    for target in (issued,revised):files(target)
    assert inventory(design)==load(job/'source-inventory.json')
    save(local/'checks.json',result)
    print('PASS',job.name,local.name,result['art'],result['svg'])
    return result


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('job',type=Path)
    cli.add_argument('--expect-detail',action='store_true')
    args=cli.parse_args()
    run(args.job.resolve(strict=True),args.expect_detail)
