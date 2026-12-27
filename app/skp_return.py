"""Write an independent, tagged analysis overlay into a new copy of an SKP.
Use in the same isolated worker as skp.API. No changes to the source file, its
groups, materials, component definitions, tags, or scenes are requested.
"""
import ctypes as ct
from ctypes import c_int64, c_int, c_ubyte
from pathlib import Path
from collections import defaultdict
import hashlib
import json
import math
import os
import re
from tempfile import TemporaryDirectory
from skp import Ref, Size, P, T, ptr, Bool, D, identity, world, multiply
import terrain

DICT = "Flowline_SWMM"
ROLE = "analysis_overlay"
TAG = "Flowline | SWMM"
METRIC = "peak_runoff"
UNITS = ("LPS","CMS","MLD","CFS","GPM","MGD")
MAX_TRIS = 500_000
SU3 = re.compile(r' ~SU3\.([0-9a-f]{20})\.([0-9a-f]{16})\.([0-9a-f]{24})\.([0-9a-f]{24})$')
Color = c_ubyte*4


def _sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _digest(text, n=64):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:n]


def _entities(api, owner, kind, family="Entities"):
    n=Size()
    args=(owner,Bool(False)) if kind=="Edges" else (owner,)
    api.call(family+"GetNum"+kind,*args,ptr(n))
    if n.value>1_500_000:
        raise ValueError("SKP element limit exceeded")
    if not n.value:
        return []
    buf=(Ref*n.value)()
    api.call(family+"Get"+kind,*args,n,buf,ptr(n))
    return [Ref(buf[i]) for i in range(n.value)]


def _cast(api, operation, obj):
    fn=getattr(api.lib,"SU"+operation)
    fn.restype=Ref
    ref=Ref(fn(obj))
    if not ref:
        raise ValueError("SketchUp "+operation+" failed")
    return ref


def _pid(api, kind, item):
    value=c_int64()
    api.call("EntityGetPersistentID",_cast(api,kind+"ToEntity",item),ptr(value))
    return str(value.value)


def _dict(api, group):
    # SUEntityGetAttributeDictionary creates a dictionary when absent.
    # Enumerate existing dictionaries during readback instead.
    entity=_cast(api,"GroupToEntity",group)
    for ref in _entities(api,entity,"AttributeDictionaries","Entity"):
        if api.string("AttributeDictionaryGetName",ref)==DICT:
            return ref
    return None


def _put(api,group,values):
    entity=_cast(api,"GroupToEntity",group)
    ref=api.ref("EntityGetAttributeDictionary",entity,DICT.encode())
    value=api.ref("TypedValueCreate")
    try:
        for key,item in values.items():
            if isinstance(item,str):
                api.call("TypedValueSetString",value,item.encode("utf8"))
            else:
                api.call("TypedValueSetDouble",value,D(item))
            api.call("AttributeDictionarySetValue",ref,key.encode("utf8"),value)
    finally:
        api.call("TypedValueRelease",ptr(value))


def _get(api,ref,key,number=False):
    if not ref:
        return None
    value=api.ref("TypedValueCreate")
    try:
        if api.lib.SUAttributeDictionaryGetValue(ref,key.encode("utf8"),ptr(value))!=0:
            return None
        if number:
            num=D()
            api.call("TypedValueGetDouble",value,ptr(num))
            return num.value
        return api.string("TypedValueGetString",value)
    finally:
        api.call("TypedValueRelease",ptr(value))


def is_overlay(api,group):
    """Marker predicate for skp.API.traverse before descending into a group."""
    return _get(api,_dict(api,group),"role")==ROLE


def _layer_state(api,element):
    tag=api.ref("DrawingElementGetLayer",element)
    visible=Bool()
    api.call("LayerGetVisibility",tag,ptr(visible))
    shown=visible.value
    folder=Ref()
    if hasattr(api.lib,"SULayerGetParentLayerFolder"):
        if api.lib.SULayerGetParentLayerFolder(tag,ptr(folder))==0:
            for _ in range(64):
                if not folder:
                    break
                api.call("LayerFolderGetVisibility",folder,ptr(visible))
                shown=shown and visible.value
                parent=Ref()
                if api.lib.SULayerFolderGetParentLayerFolder(folder,ptr(parent))!=0:
                    break
                folder=parent
            else:
                raise ValueError("Too many tag folders")
    hidden=Bool()
    api.call("DrawingElementGetHidden",element,ptr(hidden))
    return tag,shown and not hidden.value,hidden.value


def _layer(api,element):
    tag,shown,hidden=_layer_state(api,element)
    return api.string("LayerGetName",tag),shown,hidden


def _material(api,operation,element):
    ref=Ref()
    if getattr(api.lib,"SU"+operation)(element,ptr(ref))!=0 or not ref:
        return None
    return api.string("MaterialGetName",ref)


def _triangles(api,face,matrix):
    mesh=Ref()
    api.call("MeshHelperCreate",ptr(mesh),face)
    try:
        nv,nt,n=Size(),Size(),Size()
        api.call("MeshHelperGetNumVertices",mesh,ptr(nv))
        api.call("MeshHelperGetNumTriangles",mesh,ptr(nt))
        if not nt.value:
            return []
        if nt.value>MAX_TRIS or nv.value>3*MAX_TRIS:
            raise ValueError("SKP surface too large")
        points=(P*nv.value)()
        indices=(Size*(nt.value*3))()
        api.call("MeshHelperGetVertices",mesh,nv,points,ptr(n))
        if n.value!=nv.value:
            raise ValueError("Incomplete vertex array")
        api.call("MeshHelperGetVertexIndices",mesh,Size(len(indices)),indices,ptr(n))
        if n.value!=len(indices):
            raise ValueError("Incomplete triangle array")
        xyz=[tuple(world(p,matrix)) for p in points]
        return [(xyz[indices[i]],xyz[indices[i+1]],xyz[indices[i+2]]) for i in range(0,n.value,3)]
    finally:
        api.call("MeshHelperRelease",ptr(mesh))


def _fingerprint(triangles):
    # Compare world coordinates at 1 micrometre precision. Winding and index
    # order may differ between Ruby Face#mesh and the C SDK MeshHelper.
    def key(tri):
        return tuple(sorted(tuple(round(v*1e6) for v in pt) for pt in tri))
    return _digest(repr(sorted(map(key,triangles))))


def _mirrored(t):
    # SketchUp matrices are column-major, with homogeneous scale t[15].
    det=(t[0]*(t[5]*t[10]-t[9]*t[6])
         -t[4]*(t[1]*t[10]-t[9]*t[2])
         +t[8]*(t[1]*t[6]-t[5]*t[2]))
    return det*t[15]<0


def _model_inventory(api):
    materials={}
    for item in _entities(api,api.model,"Materials","Model"):
        name=api.string("MaterialGetName",item)
        color=Color()
        code=api.lib.SUMaterialGetColor(item,ptr(color))
        materials[name]=tuple(color) if code==0 else None
    tags={}
    for item in _entities(api,api.model,"Layers","Model"):
        shown=Bool()
        api.call("LayerGetVisibility",item,ptr(shown))
        tags[api.string("LayerGetName",item)]=shown.value
    scenes=[api.string("SceneGetName",o) for o in _entities(api,api.model,"Scenes","Model")]
    definitions=[api.string("ComponentDefinitionGetName",o) for o in _entities(
        api,api.model,"ComponentDefinitions","Model")]
    return dict(tags=tags,materials=materials,scenes=scenes,definitions=sorted(definitions))


def _scan(api):
    zones=[]
    overlay=[]
    audit=[]
    count=0
    def visit(entities,matrix,names,path,visible=True):
        nonlocal count
        if len(path)>48 or len(audit)>100_000:
            raise ValueError("SKP hierarchy too large")
        triangles=[]
        faces=[]
        for face in _entities(api,entities,"Faces"):
            elem=_cast(api,"FaceToDrawingElement",face)
            tag,show,hidden=_layer(api,elem)
            tris=_triangles(api,face,matrix)
            count+=len(tris)
            if count>MAX_TRIS:
                raise ValueError("SKP source exceeds 500,000 triangles")
            faces.append((_pid(api,"Face",face),tag,hidden,_material(api,"FaceGetFrontMaterial",face),
                          _material(api,"FaceGetBackMaterial",face),_fingerprint(tris)))
            if show and visible:
                triangles.extend(tris)
        totals=[]
        for kind in ("Edges","Images","Texts","Dimensions","GuideLines","GuidePoints","SectionPlanes"):
            size=Size()
            args=(entities,Bool(False)) if kind=="Edges" else (entities,)
            api.call("EntitiesGetNum"+kind,*args,ptr(size))
            totals.append(size.value)
        audit.append((path,"direct",totals,sorted(faces)))
        if triangles:
            label=" / ".join(names) or "Surface"
            zones.append(dict(label=label,path=list(path),tris=triangles,signature=_fingerprint(triangles),
                              mirrored=_mirrored(matrix)))
        for kind,plural in (("Group","Groups"),("ComponentInstance","Instances")):
            for obj in _entities(api,entities,plural):
                if kind=="Group" and is_overlay(api,obj):
                    if path:
                        raise ValueError("Nested prior analysis layer")
                    overlay.append(obj)
                    continue
                item=_cast(api,kind+"ToDrawingElement",obj)
                tag,show,hidden=_layer(api,item)
                definition=api.ref(kind+"GetDefinition",obj)
                definition_name=api.string("ComponentDefinitionGetName",definition)
                nested=api.ref("ComponentDefinitionGetEntities",definition)
                label=api.string(kind+"GetName",obj) or (definition_name if kind=="ComponentInstance" else "") or kind
                child=path+(_pid(api,kind,obj),)
                t=T()
                api.call(kind+"GetTransform",obj,ptr(t))
                audit.append((child,kind,label,definition_name,tag,hidden,
                              _material(api,"DrawingElementGetMaterial",item),list(t)))
                visit(nested,multiply(matrix,t),names+[label],child,visible and show)
    visit(api.ref("ModelGetEntities",api.model),identity,[],())
    inventory=_model_inventory(api)
    summary=dict(objects=len(zones),triangles=count,signature=_digest(repr(sorted(audit))),
                 guid=api.string("ModelGetGuid",api.model),**inventory)
    return zones,overlay,summary


def _open(api,path):
    if api.model:
        raise ValueError("Use a fresh SketchUp API worker")
    if not hasattr(api.lib,"SUModelCreateFromFileWithStatus"):
        raise ValueError("SketchUp 2021 or later required")
    status=c_int()
    api.call("ModelCreateFromFileWithStatus",ptr(api.model),str(path).encode("utf8"),ptr(status))
    if status.value!=0:
        raise ValueError("Model newer than the local SDK. Conversion refused.")
    return _scan(api)


def _release(api):
    if api.model:
        api.call("ModelRelease",ptr(api.model))
        api.model=Ref()



def _checked_text(value,label):
    if not isinstance(value,str) or not value.strip() or len(value)>4096 or re.search(r"[\x00-\x1f]",value):
        raise ValueError("Invalid "+label)
    return value.strip()


def _zone_geometry(zone):
    vertices=zone.get("vertices")
    faces=zone.get("faces")
    if not isinstance(vertices,list) or not isinstance(faces,list) or not faces or len(faces)>MAX_TRIS:
        raise ValueError("Invalid site geometry")
    if len(vertices)>3*MAX_TRIS:
        raise ValueError("Too many vertices")
    for v in vertices:
        if not isinstance(v,(list,tuple)) or len(v)!=3 or any(type(x) not in (float,int) or not math.isfinite(x) for x in v):
            raise ValueError("Invalid 3D point")
    tris=[]
    for face in faces:
        if not isinstance(face,list) or len(face)!=3 or any(type(i) is not int or not 0<=i<len(vertices) for i in face):
            raise ValueError("Invalid triangle")
        tris.append(tuple(tuple(vertices[i]) for i in face))
    return _fingerprint(tris),tris


def _check_ruby(site,zone,name,path,model,by_path):
    token=SU3.search(name)
    info=zone.get("sketchup") or {}
    project=site.get("project") or {}
    if not token or not info or not project.get("saved"):
        raise ValueError("Export a saved SketchUp model with complete SU3 metadata")
    project_id,revision,source,geo=token.groups()
    ids=tuple(info.get("pidPath",[]))
    obj=by_path.get(ids)
    normalized=str(path).replace("\\","/").lower()
    guid=model["guid"]
    digest=_digest("SU3:"+("/".join(ids) or "root"),24)
    if not (guid and project_id==project.get("id")==_digest("file:"+normalized,20)
            and revision==project.get("revision") and revision in {_digest(guid,16),_digest(guid.upper(),16)}
            and source==info.get("sourceId")==digest and geo==info.get("geometry")
            and obj and info.get("label")==obj["label"]):
        raise ValueError("SKP project, saved version or instance path changed. Re-export the site.")
    return obj


def _palette(value,lo,hi):
    stops=((25,71,127),(11,170,157),(244,142,48))
    p=round((value-lo)/(hi-lo)*12)/6 if hi>lo else 1.0
    index=0 if p<1 else 1
    return [round(x+(y-x)*(p-index)) for x,y in zip(stops[index],stops[index+1])]


def _match(path,zones,model,rows,site,lift):
    if not isinstance(rows,list) or not rows or len(rows)>10_000:
        raise ValueError("Provide one peak per source object (1–10,000 rows)")
    by_name=defaultdict(list)
    by_path={}
    by_geo=defaultdict(list)
    for z in zones:
        by_name[z["label"]].append(z)
        by_path[tuple(z["path"])]=z
        by_geo[z["signature"]].append(z)
    lookup={}
    if site is not None:
        if not isinstance(site,dict) or site.get("format")!="SWMM-Site/1" or site.get("units")!="m":
            raise ValueError("Expected a SWMM-Site/1 JSON in metres")
        for zone in site["zones"]:
            name=_checked_text(zone.get("name"),"site source")
            if name in lookup:
                raise ValueError("Duplicate source in site JSON")
            lookup[name]=zone
    used_ids=set()
    used_paths=set()
    items=[]
    for row in rows:
        name=_checked_text(row.get("name"),"source name")
        rid=_checked_text(row.get("id"),"ID")
        raw=row.get("value")
        if isinstance(raw,bool):
            raise ValueError("Invalid peak")
        value=float(raw)
        if not math.isfinite(value) or value<0:
            raise ValueError("Invalid peak")
        if rid.casefold() in used_ids:
            raise ValueError("Duplicate ID: "+rid)
        used_ids.add(rid.casefold())
        zone=lookup.get(name)
        if site is not None and not zone:
            raise ValueError("Result missing from site JSON: "+name)
        signature,source_tris=_zone_geometry(zone) if zone else (None,None)
        candidates=by_name.get(name,[])
        if SU3.search(name) or " ~SU3." in name or (site and site.get("source")=="sketchup-ruby"):
            if not zone:
                raise ValueError("SU3 return requires its original SWMM-Site/1 JSON")
            target=_check_ruby(site,zone,name,path,model,by_path)
            method="project-pid-mesh"
        elif len(candidates)==1:
            target=candidates[0]
            method="name-mesh" if zone else "name"
        elif zone:
            # A Blender alias or a duplicate label needs exactly one matching
            # world mesh. No matching by row order, substring or nearest centre.
            choices=[z for z in (candidates or by_geo.get(signature,[])) if z["signature"]==signature]
            if len(choices)!=1:
                raise ValueError("No unique geometry match: "+name)
            target=choices[0]
            method="unique-mesh"
        else:
            raise ValueError("Unknown or ambiguous SKP source: "+name)
        if zone and target["signature"]!=signature:
            raise ValueError("Source geometry changed: "+name)
        key=tuple(target["path"])
        if key in used_paths:
            raise ValueError("Multiple results address the same SKP object")
        used_paths.add(key)
        warnings=[]
        # Use the checked site's winding when available. Ruby corrects mirrored
        # transforms while older C API imports can have the opposite winding.
        # For a name-only return correct mirrored winding in world space here.
        if source_tris is None:
            source_tris=target["tris"]
            if target["mirrored"]:
                source_tris=[tri[::-1] for tri in source_tris]
        surface=terrain._geometry(name,source_tris,lambda _zh,en:warnings.append(en))
        if not surface:
            raise ValueError("No projected area: "+name)
        triangles=[]
        for tri in surface["triangles"]:
            lifted=tuple((x,y,z+lift) for x,y,z in tri)
            triangles.append(lifted)
        items.append(dict(id=rid,name=name,value=value,target=target,match=method,
                          triangles=triangles,area=surface["area"],warnings=warnings))
    lo=min(i["value"] for i in items)
    hi=max(i["value"] for i in items)
    for i in items:
        i["rgb"]=_palette(i["value"],lo,hi)
    return items


def _group(api,entities,name):
    obj=api.ref("GroupCreate")
    api.call("EntitiesAddGroup",entities,obj)
    api.call("GroupSetName",obj,name.encode("utf-8"))
    el=_cast(api,"GroupToDrawingElement",obj)
    api.call("DrawingElementSetCastsShadows",el,Bool(False))
    api.call("DrawingElementSetReceivesShadows",el,Bool(False))
    return obj


def _new_material(api,name,rgb):
    mat=api.ref("MaterialCreate")
    api.call("MaterialSetName",mat,name.encode("utf-8"))
    api.call("MaterialSetColor",mat,ptr(Color(*rgb,255)))
    api.call("ModelAddMaterials",api.model,Size(1),ptr(mat))
    return mat


def _mesh(api,entities,triangles,mat):
    lookup={}
    faces=[]
    used=set()
    for tri in triangles:
        indices=tuple(lookup.setdefault(p,len(lookup)) for p in tri)
        key=tuple(sorted(indices))
        if len(set(key))!=3 or key in used:
            raise ValueError("Degenerate or duplicate triangle in analysis surface")
        used.add(key)
        faces.append(indices)
    pts=(P*len(lookup))(*(P(*(v/.0254 for v in p)) for p in lookup))
    geom=api.ref("GeometryInputCreate")
    try:
        api.call("GeometryInputSetVertices",geom,Size(len(pts)),pts)
        for face in faces:
            loop=api.ref("LoopInputCreate")
            try:
                for i in face:
                    api.call("LoopInputAddVertexIndex",loop,Size(i))
                face_index=Size()
                api.call("GeometryInputAddFace",geom,ptr(loop),ptr(face_index))
            except Exception:
                if loop:
                    api.call("LoopInputRelease",ptr(loop))
                raise
        api.call("EntitiesFill",entities,geom,Bool(True))
    finally:
        api.call("GeometryInputRelease",ptr(geom))
    refs=_entities(api,entities,"Faces")
    if len(refs)!=len(faces):
        raise ValueError("SketchUp omitted a triangle. Check minimum dimensions or overlapping faces.")
    for ref in refs:
        api.call("FaceSetFrontMaterial",ref,mat)
        api.call("FaceSetBackMaterial",ref,mat)
    for edge in _entities(api,entities,"Edges"):
        count=Size()
        api.call("EdgeGetNumFaces",edge,ptr(count))
        if count.value==2:
            api.call("EdgeSetSoft",edge,Bool(True))


def _append(api,model,items,units,src_hash,lift,visible):
    tag_name=f"{TAG} | {units}"
    root_name=f"Flowline · Peak runoff ({units})"
    if tag_name.casefold() in {name.casefold() for name in model["tags"]}:
        raise ValueError("A Flowline tag already exists. Use the original model.")
    layer=api.ref("LayerCreate")
    api.call("LayerSetName",layer,tag_name.encode("utf8"))
    api.call("ModelAddLayers",api.model,Size(1),ptr(layer))
    api.call("LayerSetVisibility",layer,Bool(visible))
    main=_group(api,api.ref("ModelGetEntities",api.model),root_name)
    api.call("DrawingElementSetLayer",_cast(api,"GroupToDrawingElement",main),layer)
    group_info=dict(role=ROLE,schema="Flowline-SKP/1",units=units,metric=METRIC,
                    source_sha256=src_hash,source_guid=model["guid"],lift_m=lift,
                    min_peak=min(i["value"] for i in items),max_peak=max(i["value"] for i in items),
                    count=len(items))
    _put(api,main,group_info)
    parent=api.ref("GroupGetEntities",main)
    palette={}
    for item in items:
        rgb=item["rgb"]
        hex_code="".join("%02X"%v for v in rgb)
        if hex_code not in palette:
            name="Flowline_SWMM_"+hex_code
            if name.casefold() in {key.casefold() for key in model["materials"]}:
                raise ValueError("Analysis material name already exists: "+name)
            palette[hex_code]=(_new_material(api,name,rgb),name)
        material,item["materialName"]=palette[hex_code]
        target=item["target"]
        item["groupName"]=f"{item['id'][:60]} · {target['label'][:95]} · {item['value']:.6g} {units}"
        obj=_group(api,parent,item["groupName"])
        child=api.ref("GroupGetEntities",obj)
        _mesh(api,child,item["triangles"],material)
        item["attrs"]=dict(role="peak_surface",metric=METRIC,id=item["id"],
                           name=item["name"],value=item["value"],units=units,
                           rgb="#"+hex_code,original_path=target["label"],
                           pid_path="/".join(target["path"]) or "root",match=item["match"],
                           source_mesh=target["signature"],projected_m2=item["area"])
        _put(api,obj,item["attrs"])
    return tag_name,group_info



def _verify_dict(api,group,expected):
    ref=_dict(api,group)
    for key,value in expected.items():
        seen=_get(api,ref,key,not isinstance(value,str))
        if seen!=value:
            raise ValueError("SKP attribute verification failed: "+key)


def _verify(api,stage,before,items,tag,group_info,visible):
    _,overlays,after=_open(api,stage)
    for key in ("signature","objects","triangles","scenes","definitions"):
        if before[key]!=after[key]:
            raise ValueError("Source hierarchy changed on save: "+key)
    for key in ("materials","tags"):
        if any(after[key].get(k)!=v for k,v in before[key].items()):
            raise ValueError("Original "+key+" changed")
    if len(overlays)!=1 or after["tags"].get(tag)!=visible:
        raise ValueError("Analysis tag not preserved")
    root=overlays[0]
    label,_,hidden=_layer(api,_cast(api,"GroupToDrawingElement",root))
    if label!=tag or hidden:
        raise ValueError("Incorrect analysis group visibility")
    _verify_dict(api,root,group_info)
    children=_entities(api,api.ref("GroupGetEntities",root),"Groups")
    remaining={i["id"]:i for i in items}
    for obj in children:
        rid=_get(api,_dict(api,obj),"id")
        item=remaining.pop(rid,None)
        if not item or api.string("GroupGetName",obj)!=item["groupName"]:
            raise ValueError("SKP result ID or name mismatch")
        _verify_dict(api,obj,item["attrs"])
        material=item["materialName"]
        if (after["materials"].get(material) or ())[:3]!=tuple(item["rgb"]):
            raise ValueError("Colour not saved")
        tris=[]
        for face in _entities(api,api.ref("GroupGetEntities",obj),"Faces"):
            for op in ("FaceGetFrontMaterial","FaceGetBackMaterial"):
                if _material(api,op,face)!=material:
                    raise ValueError("Incorrect analysis material")
            tris.extend(_triangles(api,face,identity))
        if _fingerprint(tris)!=_fingerprint(item["triangles"]):
            raise ValueError("Saved analysis triangles changed")
    if remaining:
        raise ValueError("Missing analysis groups")
    return after


def write_copy(api, src, dst, rows, units, site=None, *, lift=0.025, visible=True, source_sha256=None):
    """Write, reopen and verify a new copy. api must be a fresh skp.API instance.

    rows: one {id,name,value} per source (sum simultaneous flows before taking maxima).
    site: optional full SWMM-Site/1 JSON dict, required for SU3 return keys.
    lift: upward analysis offset in metres, default 25 mm. Original coordinates stay untouched.
    """
    src=Path(src).resolve(strict=True)
    dst=Path(dst).absolute()
    if src.suffix.lower()!=".skp" or dst.suffix.lower()!=".skp":
        raise ValueError("Both paths must be .skp")
    if os.path.lexists(dst) or src==dst.resolve():
        raise FileExistsError("Choose a new SKP name")
    if not dst.parent.is_dir() or not src.is_file():
        raise ValueError("Missing source or destination directory")
    unit=_checked_text(units,"flow units").upper()
    if unit not in UNITS or type(visible) is not bool:
        raise ValueError("Unknown flow units or invalid tag visibility")
    if type(lift) not in (int,float) or not 0.001<=lift<=1.0:
        raise ValueError("Analysis lift must be 1–1000 mm")
    if api.model:
        raise ValueError("A fresh SketchUp worker is required")
    # SketchUp persists the model's last opened path in newly saved SKP files.
    # Pass a neutral relative path inside the isolated worker, even for models
    # which already contain a previous path. Buffer loading keeps that path.
    # Keep the original for SU3 binding, final source hash and overwrite checks.
    from shutil import copyfileobj
    with (TemporaryDirectory(prefix="Model-",dir=Path.cwd()) as work,
          TemporaryDirectory(prefix="flowline-skp-",dir=dst.parent) as folder):
        snapshot=Path(work).relative_to(Path.cwd())/"Source.skp"
        with src.open("rb") as original,snapshot.open("xb") as target:
            copyfileobj(original,target,length=1024*1024)
        source_hash=_sha(snapshot)
        if source_sha256 and source_sha256.lower()!=source_hash:
            raise ValueError("The original SKP changed since import. Re-import it.")
        stage=Path(folder)/"checked.skp"
        try:
            zones,previous,before=_open(api,snapshot)
            if previous:
                raise ValueError("Already an analysis copy. Choose the original model.")
            items=_match(src,zones,before,rows,site,float(lift))
            tag,attrs=_append(api,before,items,unit,source_hash,float(lift),visible)
            api.call("ModelSaveToFile",api.model,str(stage).encode("utf8"))
            _release(api)
            after=_verify(api,stage,before,items,tag,attrs,visible)
        finally:
            _release(api)
        if _sha(src)!=source_hash:
            raise ValueError("Source changed while preparing the copy")
        report=dict(schema="Flowline-SKP/1",sourceHash=source_hash,copyHash=_sha(stage),
                    original=before,verified=after,layer=tag,visible=visible,
                    metadata=attrs,items=[dict(i["attrs"],triangles=len(i["triangles"]),
                                               warnings=i["warnings"]) for i in items])
        # Windows rename refuses an existing destination. POSIX link has the
        # same no-overwrite guarantee. Both operations stay on the same volume.
        if os.name=="nt":
            os.rename(stage,dst)
        else:
            os.link(stage,dst)
    return report


def worker(api,request,dst):
    """Hook for skp.worker. Only a local manifest is read, no network requests."""
    data=json.loads(Path(request).read_text(encoding="utf-8-sig"))
    return write_copy(api,data["model"],dst,data["rows"],data["units"],
                      data.get("site"),lift=data.get("lift",0.025),
                      visible=data.get("visible",True),source_sha256=data.get("sourceSha256"))

