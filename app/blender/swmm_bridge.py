"""Standalone Blender add-on and headless SWMM-Site/1 exporter."""
bl_info = {
    "name": "SWMM | 场地与径流",
    "author": "SWMM Studio",
    "version": (2, 2, 0),
    "blender": (3, 6, 0),
    "location": "3D View > Sidebar > SWMM",
    "category": "Import-Export",
    "description": "Export source surfaces in metres and inspect runoff by object or frame",
}

import csv
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

import bpy
from bpy.props import BoolProperty, FloatProperty, IntProperty, StringProperty
from bpy_extras.io_utils import ExportHelper, ImportHelper

UNITS = ("CFS", "GPM", "MGD", "CMS", "LPS", "MLD")
LIMIT = 750_000


def local(context, zh, en):
    return zh if context.preferences.view.language.lower().startswith("zh") else en


def _error(context, zh, en, name=""):
    raise ValueError(local(context, zh, en) + (" · " + name if name else ""))


def _design(context):
    scene = context.scene
    return "FLOWLINE_GUIDE" in scene or ("SWMM_TIME" in scene and "PRESENTATION" in scene)


def _auxiliary(obj, design):
    if ("DISPLAY_COPY_OF" in obj or obj.get("swmm_role") in ("analysis_overlay", "peak_surface")
            or obj.get("role") in ("analysis_overlay", "peak_surface")):
        return True
    if not design:
        return False
    # Source objects may have been renamed or moved after generation. Their
    # full key survives Blender's visible-name length limit. Generated symbols,
    # labels and linked display copies are never made eligible by selection.
    if any(re.match(r"^(?:0[2-9]|1[0-4])\s{2,}", c.name) for c in obj.users_collection):
        return True
    if obj.get("SOURCE_NAME") and ("SWMM_ID" in obj or "swmm_id" in obj):
        return False
    return not bool(obj.get("swmm_source_key"))


def _key(obj):
    return str(obj.get("swmm_source_key") or obj.get("SOURCE_NAME") or obj.name).strip()


def _id(obj):
    return str(obj.get("SWMM_ID") or obj.get("swmm_id") or "").strip()


def _tagged(context, obj):
    value = obj.get("swmm_zone")
    if value is None:
        return False
    if isinstance(value, (bool, int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("false", "0", "no", ""):
            return False
        if normalized in ("true", "1", "yes"):
            return True
    _error(context, "分区标记无效", "Invalid swmm_zone flag", obj.name)


def _imperv(context, obj):
    raw = obj.get("swmm_imperv")
    if raw is None:
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError, OverflowError):
        value = math.nan
    if isinstance(raw, bool) or not 0 <= value <= 100:
        _error(context, "不透水率应在 0–100% 之间", "Imperviousness must be 0–100%", obj.name)
    return value


def _editable(obj):
    return getattr(obj, "is_editable", obj.library is None)


def sources(context, background=False, selection_only=False, for_results=False):
    """One policy for foreground export, CLI reads and result lookup."""
    design = _design(context)
    # Include hidden and excluded objects in this decision. A scene with all
    # source zones hidden/disabled must never fall back to decorative meshes.
    managed = design or any(o.type == 'MESH' and "swmm_zone" in o for o in context.scene.objects)
    visible = [o for o in context.view_layer.objects if o.type == 'MESH' and o.visible_get()]
    pool = [o for o in visible if not _auxiliary(o, design)]
    if managed:
        pool = [o for o in pool if _tagged(context, o)]
        source = "tagged"
    elif for_results:
        source = "visible"
    else:
        chosen = [o for o in pool if o.select_get()]
        if not chosen and background and not selection_only:
            source = "visible"
        else:
            pool, source = chosen, "selected"
    keys, ids = {}, {}
    for obj in pool:
        name = _key(obj)
        if not name or any(ord(c) < 32 for c in name):
            _error(context, "分区名称无效", "Invalid source key", obj.name)
        if name in keys:
            _error(context, "存在重复来源，取消副本标记或隐藏副本",
                   "Duplicate source. Untag or hide the copy", keys[name] + " / " + obj.name)
        keys[name] = obj.name
        sid = str(obj.get("SWMM_ID") or "").strip().casefold()
        if design and sid:
            if sid in ids:
                _error(context, "设计对象编号重复", "Duplicate design ID", ids[sid] + " / " + obj.name)
            ids[sid] = obj.name
    if selection_only:
        pool = [o for o in pool if o.select_get()]
        source = "selected"
    if not pool:
        if managed:
            _error(context, "没有可用的可见标记面。请检查 01 集合、眼睛图标和分区标记",
                   "No visible tagged surfaces. Check collection 01, visibility and zone flags.")
        _error(context, "请先选中可见地表网格", "Select visible surface meshes first")
    return sorted(pool, key=_key), source, len(visible) - len(pool)


def _scale(context):
    settings = context.scene.unit_settings
    scale = float(settings.scale_length) if settings.system != 'NONE' else 1.0
    if not math.isfinite(scale) or scale <= 0:
        _error(context, "请检查场景比例", "Check scene scale")
    return scale


def _signature(vertices, faces, dims=3):
    # Order-independent digest of triangulated projected or full coordinates.
    # A translated/rotated instance is evaluated in its own world transform.
    fmt = struct.Struct("<" + "d"*dims*3)
    items = []
    for tri in faces:
        pts = sorted(tuple(round(v,6) or 0. for v in vertices[i][:dims]) for i in tri)
        if dims == 2:
            (x,y), (u,v), (a,b) = pts
            if abs((u-x)*(b-y)-(a-x)*(v-y)) <= 1e-12:
                continue
        items.append(fmt.pack(*pts[0], *pts[1], *pts[2]))
    if not items:
        return ""
    h = hashlib.sha256()
    for blob in sorted(items):
        h.update(blob)
    return h.hexdigest()


def _geometry(context, obj, depsgraph, metres, budget):
    imperv = _imperv(context, obj)
    evaluated = obj.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    if not mesh:
        _error(context, "无法读取网格", "Cannot evaluate mesh", obj.name)
    try:
        mesh.calc_loop_triangles()
        if not len(mesh.loop_triangles) or not len(mesh.vertices):
            _error(context, "网格没有面", "Empty mesh", obj.name)
        if len(mesh.loop_triangles)>budget or len(mesh.vertices)>3*LIMIT:
            _error(context, "分析面过多，请分组导出", "Too many triangles. Export fewer surfaces.")
        world = evaluated.matrix_world
        det = world.to_3x3().determinant()
        if not math.isfinite(det) or det == 0:
            _error(context, "缩放退化，请应用有效的缩放", "Singular world transform", obj.name)
        # Read the evaluated transform once and combine its entries in Python
        # double precision. Blender's local mesh coordinates remain float32.
        matrix = [tuple(row) for row in world]
        vertices = []
        for v in mesh.vertices:
            x,y,z = v.co
            p = [(a*x+b*y+c*z+d)*metres for a,b,c,d in matrix[:3]]
            if not all(math.isfinite(q) and abs(q) <= 1e12 for q in p):
                _error(context, "模型坐标无效", "Invalid world coordinates", obj.name)
            vertices.append(p)
        faces = [list(t.vertices)[::-1] if det < 0 else list(t.vertices) for t in mesh.loop_triangles]
        metadata = dict(object=obj.name, sourceId=_id(obj), geometry=_signature(vertices, faces),
                        mirrored=det<0, worldMatrix=matrix)
        # Metadata for strict reference verification only. The evaluated
        # matrix above already includes the translation and any user edits.
        origin=obj.get("swmm_vertex_origin_m")
        if origin is not None:
            if (not hasattr(origin, "__len__") or len(origin)!=3 or
                    any(type(t) not in (float,int) or not math.isfinite(t) or abs(t)>1e12 for t in origin)):
                _error(context,"局部原点标记无效","Invalid mesh origin metadata",obj.name)
            metadata["vertexOriginM"]=list(origin)
        return dict(name=_key(obj), vertices=vertices, faces=faces, imperv=imperv, blender=metadata)
    finally:
        evaluated.to_mesh_clear()


def _reference(context, data, reference):
    """Restore high precision only when every evaluated point matches the
    reference, either exactly or after Blender's single precision conversion.
    No proximity search, translation, rescaling or reassignment is performed.
    """
    if not isinstance(reference,dict):
        reference=json.loads(Path(bpy.path.abspath(str(reference))).read_text(encoding="utf-8-sig"))
    if reference.get("format")!="SWMM-Site/1" or reference.get("units")!="m":
        _error(context,"请选择原始米制场地 JSON","Expected a metric SWMM-Site/1 reference")
    zones=reference["zones"]
    lookup={z["name"]:z for z in zones}
    if len(lookup)!=len(zones):
        _error(context,"原始 JSON 名称重复","Duplicate keys in reference")
    f32=struct.Struct("<f")
    for zone in data["zones"]:
        name=zone["name"]
        original=lookup.get(name)
        if not original:
            _error(context,"原始 JSON 未包含该分区","Missing reference source",name)
        vertices=original["vertices"]
        faces=original["faces"]
        valid=(faces==zone["faces"] and len(vertices)==len(zone["vertices"]))
        if valid:
            # Never translate the exported data. Reproduce the exact float32
            # storage of an unchanged reference vertex in its recorded frame.
            # An edited vertex that happens to equal float32(world) must fail
            # when its original local encoding gave a different position.
            origin=zone["blender"].get("vertexOriginM",(0.,0.,0.))
            for expected,observed in zip(vertices,zone["vertices"]):
                if (len(expected)!=3 or any(type(s) not in (int,float) or not math.isfinite(s)
                        or abs(s)>1e12 or (s!=actual and f32.unpack(f32.pack(s-base))[0]+base!=actual)
                        for s,actual,base in zip(expected,observed,origin))):
                    valid=False
                    break
        if not valid:
            _error(context,"几何或拓扑已更改。清空原始 JSON 选项后导出当前网格并重新计算",
                   "Geometry or topology changed. Clear the reference, export the edits and recalculate",name)
        zone["vertices"]=vertices
        zone["blender"]["referenceVerified"]=True
        if "sketchup" in original:
            zone["sketchup"]=original["sketchup"]
    if reference.get("source")=="sketchup-ruby":
        data["source"]="sketchup-ruby"
        for key in ("project","sketchup"):
            data[key]=reference[key]
        data["sketchup"]=dict(data["sketchup"],zoneCount=len(data["zones"]),
                              triangleCount=sum(len(z["faces"]) for z in data["zones"]))
    data["blender"]["referenceVerified"]=True
    return data


def export_data(context, background=False, selection_only=False, reference=None):
    """Use all visible tagged sources by default in managed scenes, regardless of selection."""
    chosen, source, ignored = sources(context, background, selection_only)
    metres = _scale(context)
    for obj in chosen:
        if obj.mode == 'EDIT':
            obj.update_from_editmode()
    context.view_layer.update()
    depsgraph = context.evaluated_depsgraph_get()
    zones, seen = [], {}
    budget = LIMIT
    for obj in chosen:
        zone = _geometry(context, obj, depsgraph, metres, budget)
        budget -= len(zone["faces"])
        xy = _signature(zone["vertices"],zone["faces"],2)
        if not xy:
            _error(context, "没有有效的水平投影", "No horizontal footprint", obj.name)
        if xy in seen:
            _error(context, "重复的投影三角网，检查叠放面或展示副本",
                   "Duplicate projected mesh. Check stacked surfaces and display copies",
                   seen[xy] + " / " + obj.name)
        seen[xy] = obj.name
        zones.append(zone)
    data = {"format": "SWMM-Site/1", "units": "m", "source": source,
            "scene_scale": metres, "zones": zones,
            "blender": dict(schema="Flowline-Blender/2", ignoredVisibleMeshes=ignored,
                            selectionOnly=selection_only, frame=context.scene.frame_current)}
    return _reference(context,data,reference) if reference else data


def write_site(context, path, background=False, selection_only=False, reference=None):
    if Path(path).suffix.lower() != ".json":
        _error(context, "请选择 .json 文件名", "Use a .json filename")
    if reference and not isinstance(reference,dict) and Path(bpy.path.abspath(str(reference))).resolve()==Path(path).resolve():
        _error(context,"请选择不同于原始 JSON 的新文件名","Choose a different destination from the reference")
    data = export_data(context, background, selection_only, reference)
    with Path(path).open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    return len(data["zones"])



def _scalar(context, raw, key):
    try:
        number = float(raw)
    except (TypeError, ValueError, OverflowError):
        number = math.nan
    if not math.isfinite(number) or number < 0 or isinstance(raw,bool):
        _error(context, "径流值必须为非负有限数值", "Expected finite, non-negative runoff", key)
    return number


def _apply(context, values, missing, metric, unit, when=""):
    if not values:
        _error(context, "没有匹配的可编辑来源面", "No editable source meshes matched")
    clear_comparison()
    nums = [record[2] for record in values]
    lo, hi = min(nums), max(nums)
    stops = ((.012,.06,.25),(.01,.62,.56),(1.,.35,.024))
    snapshots=[]
    try:
        for obj,sid,value,details in values:
            q = 2*((value-lo)/(hi-lo)) if hi>lo else 1.
            i = 0 if q<1 else 1
            color = (*[a+(q-i)*(b-a) for a,b in zip(stops[i],stops[i+1])],1.)
            changes = dict(swmm_result=value,swmm_result_id=sid,swmm_result_metric=metric,
                           swmm_result_units=unit,swmm_result_time=when,
                           swmm_result_info=json.dumps(details, ensure_ascii=False, allow_nan=False))
            if not obj.get("swmm_id"):
                changes["swmm_id"] = _id(obj) or sid
            snapshots.append((obj,tuple(obj.color),{k:obj.get(k) for k in changes}))
            for key,updated in changes.items():
                obj[key]=updated
            obj.color=color
    except Exception:
        for obj,color,props in reversed(snapshots):
            obj.color=color
            for key,original in props.items():
                if original is not None:
                    obj[key]=original
                elif key in obj:
                    del obj[key]
        raise
    if context.screen:
        for area in context.screen.areas:
            if area.type=='VIEW_3D':
                shading=area.spaces.active.shading
                shading.type='SOLID'
                shading.color_type='OBJECT'
    return len(values),missing,lo,hi


def apply_results(context, path):
    """Return peaks from legacy CSV or CSV with optional units and source metadata."""
    pool,_,_ = sources(context,for_results=True)
    lookup={_key(o):o for o in pool if _editable(o)}
    values, names, identifiers = [], set(), set()
    signed = False
    missing = 0
    match = re.search(r"-peaks-(CFS|GPM|MGD|CMS|LPS|MLD)\.csv$",Path(path).name,re.I)
    unit=match[1].upper() if match else ""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as file:
        rows=csv.DictReader(file)
        fields=[s.strip().lower() for s in (rows.fieldnames or [])]
        if len(set(fields))!=len(fields) or not {"id","name","value"}.issubset(fields):
            _error(context,"CSV 须含唯一的 id、name、value 列","CSV requires unique id,name,value columns")
        rows.fieldnames=fields
        for row in rows:
            if None in row or any(v is None for v in row.values()):
                _error(context,"CSV 列数错误","Wrong CSV column count")
            row={k:v.strip() for k,v in row.items()}
            name, sid = row["name"],row["id"]
            if (not name or not sid or name in names or sid.casefold() in identifiers
                    or any(ord(c)<32 for c in name+sid)):
                _error(context,"来源或编号无效或重复","Invalid or duplicate source or ID",name)
            names.add(name)
            identifiers.add(sid.casefold())
            value=_scalar(context,row["value"],name)
            code=row.get("units","").upper()
            if code and (code not in UNITS or (unit and unit!=code)):
                _error(context,"流量单位不一致","Inconsistent flow units",name)
            unit=code or unit
            obj=lookup.get(name)
            if obj is None:
                missing+=1
                continue
            info={}
            for field in ("volume_m3","runoff_mm","peak_time","geometry"):
                if row.get(field):
                    info[field]=(_scalar(context,row[field],name) if field in ("volume_m3","runoff_mm")
                                 else row[field])
            if info.get("geometry"):
                if not signed:
                    context.view_layer.update()
                    depsgraph=context.evaluated_depsgraph_get()
                    signed=True
                zone=_geometry(context,obj,depsgraph,_scale(context),LIMIT)
                if info["geometry"].lower()!=zone["blender"]["geometry"]:
                    _error(context,"几何已改动，请重新计算","Source geometry changed. Recalculate.",name)
            values.append((obj,sid,value,info))
    return _apply(context,values,missing,"peak_runoff",unit)


def _times(scene):
    try:
        times=json.loads(scene.get("SWMM_TIME","[]"))
    except (TypeError,ValueError):
        return []
    return times if isinstance(times,list) and all(isinstance(t,str) for t in times) else []


def apply_frame(context, frame=None):
    """Read the design's existing time series. Frame 1 is each object's independent peak."""
    pool,_,_=sources(context,for_results=True)
    times=_times(context.scene)
    if frame is None:
        frame=context.scene.frame_current
    if type(frame) is not int or not 1<=frame<=len(times)+1:
        _error(context,"当前帧没有对应的报告时刻","No report sample at this frame")
    unit=str(context.scene.get("FLOW_UNITS","")).upper()
    rows=[]
    missing=0
    for obj in pool:
        if not _editable(obj):
            missing+=1
            continue
        if frame==1:
            v=obj.get("PEAK_RUNOFF")
        else:
            series=obj.get("RUNOFF_SERIES")
            if series is not None and len(series)!=len(times):
                _error(context,"对象报告时刻与场景不符","Mismatched series length",obj.name)
            v=series[frame-2] if series is not None else None
        if v is None:
            missing+=1
            continue
        code=str(obj.get("FLOW_UNITS",unit)).upper()
        if code not in UNITS or (unit and code!=unit):
            _error(context,"设计结果的流量单位不一致","Inconsistent stored units",obj.name)
        unit=code
        rows.append((obj,_id(obj) or _key(obj),_scalar(context,v,obj.name),
                     dict(frame=frame,source="design_snapshot")))
    return _apply(context,rows,missing,"peak_runoff" if frame==1 else "runoff",
                  unit,times[frame-2] if frame!=1 else "")


class SWMM_OT_export(bpy.types.Operator, ExportHelper):
    bl_idname="swmm.export_site"
    bl_label="SWMM → JSON"
    filename_ext=".json"
    filter_glob: StringProperty(default="*.json",options={'HIDDEN'})
    selection_only: BoolProperty(name="Selected sources only / 只导出选中来源",default=False)
    reference: StringProperty(name="Original JSON / 原始场地 JSON",subtype='FILE_PATH',options={'SKIP_SAVE'})

    def draw(self,context):
        self.layout.prop(self,"selection_only",text=local(context,"仅导出选中来源","Only selected sources"))
        self.layout.label(text=local(context,"可选 · 仅用于未修改的原始几何","Optional · unchanged source geometry"))
        self.layout.prop(self,"reference",text=local(context,"原始 JSON","Original JSON"))

    def execute(self,context):
        try:
            count=write_site(context,self.filepath,selection_only=self.selection_only,reference=self.reference)
            self.report({'INFO'},local(context,"已导出分区数","Zones exported")+f" · {count}")
            return {'FINISHED'}
        except Exception as error:
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}


class SWMM_OT_import(bpy.types.Operator, ImportHelper):
    bl_idname="swmm.import_results"
    bl_label="SWMM ← CSV"
    bl_options={'UNDO','REGISTER'}
    filename_ext=".csv"
    filter_glob: StringProperty(default="*.csv",options={'HIDDEN'})

    def execute(self,context):
        try:
            n,missing,low,high=apply_results(context,self.filepath)
            msg=local(context,f"已着色 {n} 项，未匹配 {missing} 项",
                      f"Coloured {n}, unmatched {missing}")
            self.report({'WARNING' if missing else 'INFO'},f"{msg} · {low:.4g} – {high:.4g}")
            return {'FINISHED'}
        except Exception as error:
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}


def _file_digest(path):
    h=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def _checked_comparison(context,path):
    """Read-only checks shared by change selection and timed comparison."""
    if context.mode!='OBJECT' or not _design(context) or not bpy.data.filepath:
        _error(context,"请在对象模式打开配套的 Landscape.blend","Open the matching Landscape.blend in Object Mode")
    try:
        source=Path(path)
        valid=(source.suffix.casefold()=='.json' and not source.is_symlink() and source.is_file()
               and 0<source.stat().st_size<=24*1024**2)
    except (TypeError,OSError,ValueError):
        valid=False
    if not valid:
        _error(context,"请选择有效的 Comparison.json","Choose a valid Comparison.json")
    def unique(items):
        record={}
        for key,value in items:
            if key in record:_error(context,"对照文件存在重复键","Duplicate comparison key",key)
            record[key]=value
        return record
    with source.open('r',encoding='utf-8-sig') as f:proof=json.load(f,object_pairs_hook=unique)
    if not isinstance(proof,dict) or proof.get('schema')!='Flowline.comparison/1':
        _error(context,"请使用设计对照包中的 Comparison.json","Use Comparison.json in a design comparison")
    expected=proof.get('models')
    if not isinstance(expected,list) or len(expected)!=2 or not all(isinstance(d,dict) for d in expected):
        _error(context,"缺少两版模型摘要，请重新导出对照包","Missing model digests. Export the comparison again")
    digest=_file_digest(Path(bpy.data.filepath))
    sides=[i for i,item in enumerate(expected) if item.get('Landscape.blend')==digest]
    if len(sides)!=1:
        _error(context,"当前文件与两份模型原件不匹配。请打开未改动的出图模型","The saved file must match exactly one original exported model")
    side=sides[0]
    return proof,side,_checked_origins(context,proof,side)


def _checked_origins(context,proof,side):
    meta=proof.get('metadata')
    records=meta.get('rows') if isinstance(meta,dict) else None
    if not isinstance(records,list) or not 1<=len(records)<=120:
        _error(context,"分区列表无效","Invalid catchment list")
    pool,_,_=sources(context,for_results=True)
    lookup={_id(o):o for o in pool}
    if len(lookup)!=len(pool) or len(lookup)!=len(records) or '' in lookup:
        _error(context,"原始分区有缺失或隐藏，请核对集合 01","Check missing or hidden zones in collection 01")
    scale=_scale(context)
    graph=context.evaluated_depsgraph_get()
    budget=LIMIT
    matched={}
    for row in records:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str) or not all(
                field in row for field in ('model','a','b','qa','qb','nonlid_m2','removed')):
            _error(context,"分区字段缺失","Missing catchment fields")
        key=row['id']
        obj=lookup.pop(key,None)
        if obj is None or row['model']!=_key(obj):
            _error(context,"来源对象与分区不匹配","Source or catchment mismatch",str(key))
        if not all(type(row[k]) in (int,float) and math.isfinite(row[k]) for k in ('a','b','qa','qb','nonlid_m2','removed')):
            _error(context,"参数错误","Invalid values",key)
        if not (0<=row['a']<=100 and 0<=row['b']<=100 and row['nonlid_m2']>=0 and
                min(row['qa'],row['qb'])>=0 and math.isclose(row['removed'],(row['a']-row['b'])*row['nonlid_m2']/100,abs_tol=1.e-6)):
            _error(context,"分区数值不一致","Inconsistent comparison values",key)
        saved=_imperv(context,obj)
        if saved is None or abs(saved-row['b' if side else 'a'])>1.e-5:
            _error(context,"当前分区参数已变化，请核对原件","Imperviousness has changed. Check the original model",key)
        shape=_geometry(context,obj,graph,scale,budget)
        budget-=len(shape['faces'])
        if shape['blender']['geometry']!=obj.get("swmm_shape_key"):
            _error(context,"三维位置已变或模型缺少定位记录，请用新版重新出图","Geometry changed or position records are missing. Re-export the design",key)
        matched[key]=(obj,row)
    return matched


def select_changes(context, path):
    """Select verified original surfaces. No materials, meshes or values are edited."""
    _,side,matched=_checked_comparison(context,path)
    found=[]
    for key,(obj,row) in matched.items():
        if abs(row['a']-row['b'])>=1.e-9:
            if obj.hide_select or obj not in context.selectable_objects[:]:
                _error(context,"请先解除来源对象的选择锁定","Unlock source selection first",key)
            found.append(obj)
    if not found:_error(context,"没有需要定位的改动","No edits to locate")
    before=list(context.selected_objects)
    active=context.view_layer.objects.active
    try:
        for obj in before:obj.select_set(False)
        for obj in found:obj.select_set(True)
        context.view_layer.objects.active=found[0]
        if set(context.selected_objects)!=set(found):
            _error(context,"对象无法正常选中","Selection unavailable")
    except Exception:
        for obj in found:obj.select_set(False)
        for obj in before:obj.select_set(True)
        context.view_layer.objects.active=active
        raise
    return 'AB'[side],[_id(obj) for obj in found]


def _checked_series(context,proof,side,matched):
    """Bind every stored frame to its exact full-resolution report index."""
    from datetime import datetime,timedelta
    meta=proof['metadata']
    data=meta.get('series')
    if not isinstance(data,dict):
        _error(context,"对照文件没有逐时段数据，请重新导出","No report series. Export a new comparison")
    def require(value,key=""):
        if not value:
            _error(context,"报告序列与模型记录不符","Report series does not match the design",key)
    unit=meta.get('flow')
    require(unit in UNITS and unit==context.scene.get("FLOW_UNITS"))
    n,step=data.get('n'),data.get('step')
    require(type(n) is int and 1<=n<=20000 and type(step) is int and step>=1)
    require(n*(len(matched)+1)<=250000)
    stamp=data.get('start')
    require(isinstance(stamp,str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d',stamp))
    try:
        start=datetime.fromisoformat(stamp)
        take=[round(i*(n-1)/max(1,min(n,240)-1)) for i in range(min(n,240))]
        expected=[(start+timedelta(seconds=index*step)).isoformat() for index in take]
    except (ValueError,OverflowError):
        _error(context,"无效的报告时间","Invalid report times")
    require(_times(context.scene)==expected and context.scene.frame_start==1 and
            context.scene.frame_end==len(expected)+1,"SWMM_TIME")
    def check_pair(pair,key):
        require(isinstance(pair,list) and len(pair)==2 and all(isinstance(seq,list)
                and len(seq)==n and all(type(x) in (int,float) and 0<=x<=3.403e38
                and math.isfinite(x) for x in seq) for seq in pair),key)
    def close(v,w):
        return type(v) in (int,float) and math.isfinite(v) and math.isclose(v,w,rel_tol=2e-7,abs_tol=1e-10)
    check_pair(data.get('system'),"System")
    zones=data.get('zones')
    require(isinstance(zones,dict) and zones.keys()==matched.keys())
    for key,(obj,row) in matched.items():
        pair=zones[key]
        check_pair(pair,key)
        require(close(row['qa'],max(pair[0])) and close(row['qb'],max(pair[1])),key)
        stored=obj.get('RUNOFF_SERIES')
        require(obj.get('FLOW_UNITS')==unit and close(obj.get('PEAK_RUNOFF'),max(pair[side]))
                and stored is not None and hasattr(stored,'__len__') and len(stored)==len(take)
                and all(close(stored[j],pair[side][i]) for j,i in enumerate(take)),key)
    return data,unit,take,expected


# In-memory preview. No comparison properties, material slots, source attributes
# or file paths are saved on the objects. Restore on frame change, save or exit.
_pair_preview={}


@bpy.app.handlers.persistent
def clear_comparison(*unused):
    state=_pair_preview.copy()
    _pair_preview.clear()
    if state.get('selection'):
        layer,target,previous,active=state['selection']
        try:
            if layer.objects.active==target and [o for o in layer.objects if o.select_get(view_layer=layer)]==[target]:
                target.select_set(False,view_layer=layer)
                for obj in previous:obj.select_set(True,view_layer=layer)
                layer.objects.active=active
        except (ReferenceError,RuntimeError,AttributeError):
            pass
    for obj,original,ours in state.get('colors',()):
        try:
            if tuple(obj.color)==ours:obj.color=original
        except (ReferenceError,RuntimeError,AttributeError):
            pass
    for space,kind,source in state.get('views',()):
        try:
            shade=space.shading
            if shade.type=='SOLID' and shade.color_type=='OBJECT':
                shade.color_type=source
                shade.type=kind
        except (ReferenceError,RuntimeError,AttributeError):
            pass


def _pair_path_changed(self,context):
    clear_comparison()


def _display_source(obj,matched):
    """Only the source itself or its raised, linked display surface."""
    if obj and obj.type=='MESH':
        key=_id(obj)
        if key in matched:
            original=matched[key][0]
            if obj==original or (obj.get('DISPLAY_COPY_OF')==_key(original) and obj.data==original.data):
                return key
    return ""


def _delta_preview(context,matched,info,colour):
    state=_pair_preview
    state.update(scene=context.scene,info=info,colors=[],views=[])
    channel=info.get('bookmarkMode',2)
    if info['mode']=='BOOKMARK':
        target=matched[info['id']][0]
        if target.hide_select or target not in context.selectable_objects[:]:
            _error(context,"请解除书签来源面的选择锁定","Unlock the bookmarked source",info['id'])
        layer=context.view_layer
        previous=list(context.selected_objects)
        active=layer.objects.active
        try:
            for obj in previous:obj.select_set(False)
            target.select_set(True)
            layer.objects.active=target
            if context.selected_objects[:]!=[target]:
                _error(context,"无法选中书签分区","Cannot select the bookmarked zone",info['id'])
        except Exception:
            target.select_set(False)
            for obj in previous:obj.select_set(True)
            layer.objects.active=active
            raise
        state['selection']=(layer,target,previous,active)
    if not colour:return
    changes=info['values']
    span=max(abs(v[channel]) for v in changes.values())
    # Source surfaces and their raised linked display copies get the same
    # temporary Object display colour. Material shading remains untouched.
    targets={obj:key for key,(obj,row) in matched.items()}
    for obj in context.view_layer.objects:
        if obj.type=='MESH' and 'DISPLAY_COPY_OF' in obj and obj.visible_get():
            key=_display_source(obj,matched)
            if key:
                original=matched[key][0]
                # Display copies are lifted along world Z. A moved overlay must
                # never paint the right value on a different plan location.
                if (obj.modifiers or any(abs(a-b)>1e-6 for r in (0,1)
                        for a,b in zip(obj.matrix_world[r],original.matrix_world[r]))):
                    _error(context,"展示面已移动或有修改器，请先隐藏该面","Hide moved or modified display surface",key)
                targets[obj]=key
    for obj,key in targets.items():
        if not _editable(obj):
            _error(context,"无法显示只读对象的差值","Read-only object cannot display differences",key)
        delta=changes[key][channel]
        amount=math.sqrt(abs(delta)/span) if span else 0.
        end=((.012,.18,.47),(.005,.42,.31))[channel] if channel<2 else (
            (.012,.18,.47) if delta<0 else (.90,.19,.024))
        color=tuple(x+amount*(y-x) for x,y in zip((.83,.84,.77),end))+(1.,)
        before=tuple(obj.color)
        obj.color=color
        state['colors'].append((obj,before,tuple(obj.color)))
    if context.screen:
        for area in context.screen.areas:
            if area.type=='VIEW_3D':
                space=area.spaces.active
                state['views'].append((space,space.shading.type,space.shading.color_type))
                space.shading.type='SOLID'
                space.shading.color_type='OBJECT'
                area.tag_redraw()


def sync_comparison(context,path,mode="SYSTEM_A",sid="",report=1,colour=True):
    """Jump to a 1-based report time. Never round to a neighbouring rendered frame."""
    if context.screen and context.screen.is_animation_playing:
        _error(context,"请先暂停动画","Pause playback before comparing")
    proof,side,matched=_checked_comparison(context,path)
    if mode=='BOOKMARK' and proof['metadata'].get('bookmark') is None:
        _error(context,"该对照包没有 A3 书签，请按选定时刻重新出图","No A3 bookmark. Export the chosen instant first")
    data,unit,take,times=_checked_series(context,proof,side,matched)
    if mode not in ('SYSTEM_A','SYSTEM_B','ZONE','ZONE_A','ZONE_B','REPORT','BOOKMARK') or type(colour) is not bool:
        _error(context,"无效的定位方式","Unknown time selection")
    target=0 if mode.endswith('_A') else 1 if mode.endswith('_B') else side
    zones=data['zones']
    key=""
    if mode=='BOOKMARK':
        mark=proof['metadata']['bookmark']
        if not (isinstance(mark,dict) and isinstance(mark.get('id'),str) and mark['id'] in zones
                and type(mark.get('report')) is int and 1<=mark['report']<=data['n']
                and type(mark.get('mode')) is int and mark['mode'] in (0,1,2)):
            _error(context,"A3 书签的编号、报告序号或图层无效","Invalid A3 bookmark ID, report or layer")
        key=mark['id']
        index=mark['report']-1
    elif mode=='REPORT':
        if type(report) is not int or not 1<=report<=data['n']:
            _error(context,"报告序号超出范围","Report number out of range",f"1–{data['n']}")
        index=report-1
    else:
        if mode.startswith('ZONE'):
            key=(sid.strip() if isinstance(sid,str) else '') or _display_source(context.active_object,matched)
            if key not in zones:
                _error(context,"请填写准确的分区编号或激活对应分区","Enter a valid catchment ID or activate its object",key)
            series=zones[key][target]
        else:
            series=data['system'][target]
        # In a tie, choose the first exact peak in the full report.
        index=series.index(max(series))
    if index not in take:
        _error(context,"该报告时刻未保存在抽样动画中，未跳转","Report absent from sampled animation. Frame unchanged",
               f"#{index+1} / {data['n']}")
    position=take.index(index)
    frame=position+2
    def pair(values):return [values[0][index],values[1][index]]
    system=pair(data['system'])
    values={k:[a,b,b-a] for k,(a,b) in ((k,pair(z)) for k,z in zones.items())}
    result=dict(side="AB"[side],report=index+1,n=data['n'],frame=frame,time=times[position],
                unit=unit,mode=mode,id=key,system=system,delta=system[1]-system[0],
                values=values,colour=colour,sampled=len(take)<data['n'])
    if mode=='BOOKMARK':result['bookmarkMode']=mark['mode']
    scene=context.scene
    before=(scene.frame_current,scene.frame_subframe)
    clear_comparison()
    try:
        scene.frame_set(frame)
        context.view_layer.update()
        if scene.frame_current!=frame or scene.frame_subframe:
            _error(context,"帧定位失败","Could not activate the exact frame")
        # A user may have added animated transforms or drivers in memory.
        # Validate the evaluated target frame as well as the starting frame.
        if before!=(frame,0.0):
            current=_checked_origins(context,proof,side)
            if current!=matched:
                _error(context,"目标帧的分析面已变化","Source surfaces changed at the target frame")
            _checked_series(context,proof,side,current)
        _delta_preview(context,matched,result,colour)
    except Exception:
        clear_comparison()
        scene.frame_set(before[0],subframe=before[1])
        raise
    return result


class SWMM_OT_sync(bpy.types.Operator):
    bl_idname="swmm.compare_sync"
    bl_label="SWMM · A / B"
    mode: StringProperty(options={'HIDDEN'})

    def execute(self,context):
        wm=context.window_manager
        try:
            result=sync_comparison(context,bpy.path.abspath(wm.swmm_pair_path),self.mode,
                                   wm.swmm_pair_id,wm.swmm_pair_report,wm.swmm_pair_colour)
            self.report({'INFO'},f"{result['side']} · #{result['report']} · {result['time']} · Δ {result['delta']:+.5g} {result['unit']}")
            return {'FINISHED'}
        except Exception as exc:
            self.report({'ERROR'},str(exc))
            return {'CANCELLED'}


class SWMM_OT_clear_pair(bpy.types.Operator):
    bl_idname="swmm.compare_clear"
    bl_label="SWMM · Reset comparison"

    def execute(self,context):
        clear_comparison()
        return {'FINISHED'}


def _pair_panel(layout,context,t):
    wm=context.window_manager
    box=layout.box()
    box.label(text=t("设计对照 · 同步时刻","Designs · same instant"),icon='TIME')
    box.prop(wm,"swmm_pair_path",text="Comparison.json")
    if not wm.swmm_pair_path and not _pair_preview:return
    box.prop(wm,"swmm_pair_colour",text=t("着色 · 书签按图层，其余 B − A","Colour · bookmark layer or B − A"))
    box.operator("swmm.compare_sync",text=t("定位 A3 同帧书签","Go to A3 bookmark"),icon='BOOKMARKS').mode="BOOKMARK"
    row=box.row(align=True)
    row.operator("swmm.compare_sync",text=t("系统峰值 A","System peak A")).mode="SYSTEM_A"
    row.operator("swmm.compare_sync",text=t("系统峰值 B","System peak B")).mode="SYSTEM_B"
    box.prop(wm,"swmm_pair_id",text=t("编号或活动对象","ID or active"))
    row=box.row(align=True)
    row.operator("swmm.compare_sync",text=t("本版分区峰","Local peak")).mode="ZONE"
    row.operator("swmm.compare_sync",text="A").mode="ZONE_A"
    row.operator("swmm.compare_sync",text="B").mode="ZONE_B"
    row=box.row(align=True)
    row.prop(wm,"swmm_pair_report",text=t("报告序号","Report"))
    row.operator("swmm.compare_sync",text=t("定位","Go")).mode="REPORT"
    state=_pair_preview
    if state.get('scene')!=context.scene:return
    info=state['info']
    box.label(text=f"{info['side']} · #{info['report']}/{info['n']} · {info['time'].replace('T',' ')}")
    channel=info.get('bookmarkMode',2)
    if 'bookmarkMode' in info:
        box.label(text=t("A3 书签","A3 bookmark")+" · "+info['id']+" · "+("A","B","B − A")[channel])
    box.label(text=t("系统径流","System runoff")+f" · {info['unit']}")
    def show(a,b,delta):
        box.label(text=f"A {a:.5g}    B {b:.5g}    Δ {delta:+.5g}")
    show(*info['system'],info['delta'])
    key=info['id']
    active=_id(context.active_object) if context.active_object else ""
    for name in dict.fromkeys((key,active)):
        if name and name in info['values']:
            box.label(text=f"{name} · {info['unit']}")
            show(*info['values'][name])
    if info['colour'] and channel<2:
        box.label(text=t("颜色越深，分区径流越大","Darker indicates higher runoff"))
        peak=max(v[channel] for v in info['values'].values())
        box.label(text=t("分区最大值","Largest local flow")+f"   {peak:.5g} {info['unit']}")
    elif info['colour']:
        box.label(text=t("蓝色减少 · 米白持平 · 橙色增加","Blue less · ivory zero · orange more"))
        span=max(abs(v[2]) for v in info['values'].values())
        box.label(text=t("本时刻分区最大 |Δ|","Largest local |Δ| now")+f"   {span:.5g} {info['unit']}")
    box.operator("swmm.compare_clear",text=t("结束对照并恢复颜色","End comparison and restore colours"))


_pair_handlers=(bpy.app.handlers.frame_change_pre,bpy.app.handlers.save_pre,
                bpy.app.handlers.load_pre,bpy.app.handlers.undo_pre)


class SWMM_OT_changes(bpy.types.Operator, ImportHelper):
    bl_idname="swmm.select_changes"
    bl_label="SWMM · Comparison.json"
    bl_options={'UNDO','REGISTER'}
    filename_ext=".json"
    filter_glob: StringProperty(default="*.json",options={'HIDDEN'})

    def execute(self,context):
        try:
            side,ids=select_changes(context,self.filepath)
            msg=local(context,"选中改动分区","Changed zones selected")
            self.report({'INFO'},f"{side} · {msg} · {len(ids)}")
            return {'FINISHED'}
        except Exception as error:
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}


class SWMM_OT_frame(bpy.types.Operator):
    bl_idname="swmm.frame_results"
    bl_label="SWMM · Frame"
    bl_options={'UNDO','REGISTER'}
    peaks: BoolProperty(name="Peaks / 峰值",default=False)

    def execute(self,context):
        try:
            count,missing,low,high=apply_frame(context,1 if self.peaks else None)
            self.report({'WARNING' if missing else 'INFO'},f"{count} · {low:.5g} – {high:.5g}")
            return {'FINISHED'}
        except Exception as error:
            self.report({'ERROR'},str(error))
            return {'CANCELLED'}


def _targets(context, active_only):
    targets=[context.active_object] if active_only else context.selected_editable_objects
    return [o for o in targets if o and o.type=='MESH' and _editable(o) and o.visible_get()]


class SWMM_OT_zone(bpy.types.Operator):
    bl_idname="swmm.set_zone"
    bl_label="SWMM · %"
    bl_options={'UNDO','REGISTER'}
    active_only: BoolProperty(default=False,options={'HIDDEN','SKIP_SAVE'})
    tag: BoolProperty(default=True)
    inherit: BoolProperty(default=False)
    imperv: FloatProperty(default=60.,min=0.,max=100.,precision=1)

    @classmethod
    def poll(cls,context):
        return context.mode=='OBJECT' and bool(_targets(context,False) or _targets(context,True))

    def invoke(self,context,event):
        targets=_targets(context,self.active_only)
        active=context.active_object if context.active_object in targets else next(iter(targets),None)
        if active:
            self.tag=_tagged(context,active) if "swmm_zone" in active else True
            self.inherit="swmm_imperv" not in active
            try:
                self.imperv=float(active.get("swmm_imperv",60.))
            except (TypeError,ValueError,OverflowError):
                self.imperv=60.
        return context.window_manager.invoke_props_dialog(self,width=350)

    def draw(self,context):
        targets=_targets(context,self.active_only)
        label=targets[0].name if self.active_only and targets else local(context,f"{len(targets)} 个选中网格",f"{len(targets)} selected meshes")
        self.layout.label(text=label)
        self.layout.prop(self,"tag",text=local(context,"作为分析面","Use as analysis surface"))
        if self.tag:
            self.layout.prop(self,"inherit",text=local(context,"沿用工程默认不透水率","Use model default imperviousness"))
            row=self.layout.row()
            row.enabled=not self.inherit
            row.prop(self,"imperv",text=local(context,"不透水率 (%)","Impervious (%)"))

    def execute(self,context):
        targets=_targets(context,self.active_only)
        if not targets:
            self.report({'ERROR'},local(context,"请选中可编辑网格","Select an editable mesh"))
            return {'CANCELLED'}
        design=_design(context)
        if any(_auxiliary(o,design) for o in targets):
            self.report({'ERROR'},local(context,"选中了展示对象，未修改任何网格。请选择 01 原始地表",
                                       "Display objects selected. Nothing changed. Select original surfaces in 01."))
            return {'CANCELLED'}
        for obj in targets:
            obj["swmm_zone"]=self.tag
            if self.tag:
                if not obj.get("SOURCE_NAME") and not obj.get("swmm_source_key"):
                    obj["swmm_source_key"]=obj.name
                if self.inherit:
                    if "swmm_imperv" in obj:
                        del obj["swmm_imperv"]
                else:
                    obj["swmm_imperv"]=self.imperv
        return {'FINISHED'}



class SWMM_PT_site(bpy.types.Panel):
    bl_idname="SWMM_PT_site"
    bl_label="SWMM"
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='SWMM'

    def draw(self,context):
        layout=self.layout
        t=lambda zh,en: local(context,zh,en)
        active=context.active_object
        mesh=active and active.type=='MESH'
        design=_design(context)
        block=layout.box()
        block.label(text=t("分析面","Source surfaces"),icon='MESH_GRID')
        try:
            pool,source,ignored=sources(context)
            block.label(text=t(f"{len(pool)} 个来源 · 忽略 {ignored} 个网格",
                               f"{len(pool)} sources · {ignored} ignored"))
            if source=="tagged":
                block.label(text=t("默认导出所有可见标记面","All visible tagged surfaces"))
        except ValueError as e:
            block.label(text=str(e),icon='ERROR')
        block.operator("swmm.set_zone",text=t("编辑选中对象","Edit selected"),icon='PREFERENCES').active_only=False
        if mesh:
            obj=block.box()
            obj.label(text=active.name,icon='OBJECT_DATA')
            if _auxiliary(active,design):
                obj.label(text=t("展示对象 · 不参与计算","Display only · ignored"))
            else:
                if _key(active)!=active.name:
                    obj.label(text=t("来源  ","Source  ")+_key(active))
                raw=active.get("swmm_imperv")
                obj.label(text=t("不透水率  ","Impervious  ")+(f"{raw:.5g}%" if isinstance(raw,(int,float)) else t("默认","Default")))
                if "OUTLET" in active:
                    obj.label(text=t("原出口  ","Original outlet  ")+str(active["OUTLET"]))
                obj.operator("swmm.set_zone",text=t("仅编辑此对象","Edit this object only"),icon='GREASEPENCIL').active_only=True
        block.operator("swmm.export_site",text=t("导出场地 JSON","Export site JSON"),icon='EXPORT')
        results=layout.box()
        results.label(text=t("径流结果","Runoff results"),icon='GRAPH')
        results.operator("swmm.import_results",text=t("从峰值 CSV 着色","Colour by peak CSV"),icon='IMPORT')
        if design:
            results.operator("swmm.select_changes",text=t("定位改动分区","Select changed zones"),icon='RESTRICT_SELECT_OFF')
            _pair_panel(layout,context,t)
            times=_times(context.scene)
            frame=context.scene.frame_current
            if times:
                results.prop(context.scene,"frame_current",text=t("当前帧","Frame"))
                results.label(text=times[frame-2] if 2<=frame<=len(times)+1 else
                              t("各对象峰值","Individual peaks") if frame==1 else t("无报告时刻","No time sample"))
                row=results.row(align=True)
                row.operator("swmm.frame_results",text=t("按当前帧着色","Show frame")).peaks=False
                row.operator("swmm.frame_results",text=t("显示峰值","Peak")).peaks=True
            results.label(text=t("设计时快照 · 修改后须重算","Design snapshot · rerun after edits"))
            results.label(text=t("若颜色被遮挡，请隐藏集合 03","Hide 03 if it covers source colours"))
        if not _pair_preview and mesh and "swmm_result" in active and not _auxiliary(active,design):
            show=results.box()
            value=active["swmm_result"]
            units=active.get("swmm_result_units",active.get("FLOW_UNITS",""))
            sid=active.get("swmm_result_id",_id(active))
            show.label(text=f"{sid}   {value:.6g} {units}" if isinstance(value,(float,int)) else str(value))
            if active.get("swmm_result_time"):
                show.label(text=active["swmm_result_time"])
            try:
                info=json.loads(active.get("swmm_result_info","{}"))
                if isinstance(info,dict):
                    for k,label in [("volume_m3","m³"),("runoff_mm","mm"),("peak_time",t("峰值时刻","Peak time"))]:
                        if k in info:
                            show.label(text=f"{label}   {info[k]}")
            except (TypeError,ValueError):
                pass
        if not _pair_preview:results.label(text=t("蓝 → 青 → 橙，数值从低到高","Blue → cyan → orange, low to high"))


CLASSES=(SWMM_OT_export,SWMM_OT_import,SWMM_OT_zone,SWMM_OT_frame,SWMM_OT_changes,SWMM_OT_sync,SWMM_OT_clear_pair,SWMM_PT_site)


def register():
    wm=bpy.types.WindowManager
    wm.swmm_pair_path=StringProperty(subtype='FILE_PATH',options={'SKIP_SAVE'},update=_pair_path_changed)
    wm.swmm_pair_id=StringProperty(options={'SKIP_SAVE'})
    wm.swmm_pair_report=IntProperty(default=1,min=1,max=20000,options={'SKIP_SAVE'})
    wm.swmm_pair_colour=BoolProperty(default=True,options={'SKIP_SAVE'})
    for handlers in _pair_handlers:
        if clear_comparison not in handlers:handlers.append(clear_comparison)
    for cls in CLASSES:
        bpy.utils.register_class(cls)


def unregister():
    clear_comparison()
    for handlers in _pair_handlers:
        if clear_comparison in handlers:handlers.remove(clear_comparison)
    for key in ('swmm_pair_path','swmm_pair_id','swmm_pair_report','swmm_pair_colour'):
        delattr(bpy.types.WindowManager,key)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)


if __name__=='__main__':
    if bpy.app.background and len(sys.argv)>=3 and sys.argv[-3:-1]==['--','SWMM_EXPORT']:
        write_site(bpy.context,sys.argv[-1],background=True)
    else:
        register()

