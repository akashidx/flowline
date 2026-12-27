"""Read native SketchUp groups and build new colour-coded SKP analysis overlays.
Uses the local SketchUp C API. Runs in a child process, without the SketchUp GUI.
"""
import ctypes as ct
from ctypes import c_size_t as Size,c_void_p as Ref,byref as ptr,c_double as D,c_bool as Bool
import sys,os,subprocess,tempfile,math,json,traceback
from pathlib import Path

class P(ct.Structure):_fields_=[('x',D),('y',D),('z',D)]
T=D*16
identity=T(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1)
def multiply(a,b):
    return T(*(sum(a[r+4*k]*b[k+4*c] for k in range(4)) for c in range(4) for r in range(4)))
def world(p,t):
    w=t[3]*p.x+t[7]*p.y+t[11]*p.z+t[15]
    return [round((t[i]*p.x+t[i+4]*p.y+t[i+8]*p.z+t[i+12])*.0254/w,9) for i in range(3)]

def find():
    path=os.environ.get('SKETCHUP_API','')
    if path and Path(path).is_absolute() and Path(path).name.lower()=='sketchupapi.dll' and Path(path).is_file():return path
    opts=[]
    if os.environ.get('ProgramFiles'):
        opts+=sorted((Path(os.environ['ProgramFiles'])/'SketchUp').glob('SketchUp */SketchUpAPI.dll'),reverse=True)
    if os.name=='nt':
        from cadfinder7 import registered
        opts.extend(registered()['sketchup'])
    return next((str(p) for p in opts if p.is_file() and p.with_name('SketchUp.exe').is_file()),None)

class API:
    def __init__(self,dll):
        if Path(dll).name.lower()!='sketchupapi.dll':raise ValueError('SketchUpAPI.dll')
        self.dir=os.add_dll_directory(str(Path(dll).parent))
        self.lib=ct.CDLL(str(dll));self.lib.SUInitialize()
        self.model=Ref();self.zones=[];self.faces=0
    def close(self):
        if self.model:self.lib.SUModelRelease(ptr(self.model))
        self.lib.SUTerminate()
    def call(self,op,*args):
        status=getattr(self.lib,'SU'+op)(*args)
        if status!=0:raise ValueError(f'SketchUp {op} ({status})')
    def ref(self,op,*args):
        r=Ref()
        self.call(op,*args,ptr(r))
        return r
    def string(self,op,x,trim=True):
        a=self.ref('StringCreate')
        try:
            if getattr(self.lib,'SU'+op)(x,ptr(a))!=0:return ''
            size=Size()
            self.call('StringGetUTF8Length',a,ptr(size))
            buf=ct.create_string_buffer(size.value+1)
            self.call('StringGetUTF8',a,Size(len(buf)),buf,ptr(size))
            text=buf.value.decode('utf8','replace')
            return text.strip() if trim else text
        finally:self.call('StringRelease',ptr(a))
    def children(self,entities,kind):
        size=Size()
        self.call('EntitiesGetNum'+kind,entities,ptr(size))
        if size.value>1500000:raise ValueError('Simplify the SketchUp model')
        if not size.value:return
        refs=(Ref*size.value)()
        self.call('EntitiesGet'+kind,entities,size,refs,ptr(size))
        import skp_return
        # Use the same tag-folder chain on import and verified return. A visible
        # tag in a hidden folder is still hidden. The parent object is checked
        # separately on each occurrence, even for a shared definition.
        cast={'Faces':'Face','Groups':'Group','Instances':'ComponentInstance'}[kind]+'ToDrawingElement'
        for i in range(size.value):
            obj=Ref(refs[i])
            element=skp_return._cast(self,cast,obj)
            if skp_return._layer_state(self,element)[1]:yield obj
    def _instance_dictionary(self,obj,kind):
        # SUEntityGetAttributeDictionary creates missing dictionaries. Enumerate
        # instead, borrowing only existing dictionaries from this occurrence.
        import skp_return
        entity=skp_return._cast(self,kind+'ToEntity',obj)
        for dictionary in skp_return._entities(self,entity,'AttributeDictionaries','Entity'):
            if self.string('AttributeDictionaryGetName',dictionary,trim=False)==skp_return.DICT:
                return dictionary
        return None

    def _instance_percent(self,dictionaries,name):
        # See SUTypedValueType in typed_value.h. Native Ruby Float is Double;
        # accept legacy numeric scalars but never treat false as explicit 0%.
        numeric={1:('Byte',ct.c_uint8),2:('Int16',ct.c_int16),3:('Int32',ct.c_int32),
                 4:('Float',ct.c_float),5:('Double',D)}
        for dictionary in reversed(dictionaries):
            val=self.ref('TypedValueCreate')
            try:
                status=self.lib.SUAttributeDictionaryGetValue(dictionary,b'imperv',ptr(val))
                if status==9:continue  # SU_ERROR_NO_DATA. Inherit from the parent.
                if status!=0:raise ValueError(f'SketchUp imperv ({status}) / {name}')
                code=ct.c_int()
                self.call('TypedValueGetType',val,ptr(code))
                if code.value==0:continue  # SUTypedValueType_Empty
                number=None
                if code.value in numeric:
                    kind,ctype=numeric[code.value]
                    value=ctype()
                    self.call('TypedValueGet'+kind,val,ptr(value))
                    number=float(value.value)
                elif code.value==9:  # Legacy numeric string
                    text=self.string('TypedValueGetString',val)
                    if not text:continue
                    try:number=float(text)
                    except ValueError:pass
                if number is None or not math.isfinite(number) or not 0<=number<=100:
                    raise ValueError('不透水率应为 0–100% / Invalid imperviousness (0–100%) · '+name)
                return number
            finally:
                self.call('TypedValueRelease',ptr(val))
        return None

    def traverse(self,entities,matrix,names,depth=0,dictionaries=()):
        if depth>48:raise ValueError('Too many group levels')
        vertices=[];faces=[];index={}
        for face in self.children(entities,'Faces'):
            mesh=Ref();self.call('MeshHelperCreate',ptr(mesh),face)
            try:
                nv=Size();nt=Size();nc=Size()
                self.call('MeshHelperGetNumVertices',mesh,ptr(nv))
                self.call('MeshHelperGetNumTriangles',mesh,ptr(nt))
                if not nt.value:continue
                if self.faces+nt.value>750000:raise ValueError('Over 750,000 triangles. Export just the surface groups.')
                vs=(P*nv.value)();idx=(Size*(nt.value*3))()
                self.call('MeshHelperGetVertices',mesh,nv,vs,ptr(nc))
                self.call('MeshHelperGetVertexIndices',mesh,Size(len(idx)),idx,ptr(nc))
                ids=[]
                for v in vs:
                    pt=tuple(world(v,matrix))
                    if pt not in index:index[pt]=len(vertices);vertices.append(pt)
                    ids.append(index[pt])
                for i in range(0,nc.value,3):faces.append([ids[j] for j in idx[i:i+3]])
                self.faces+=nt.value
            finally:self.call('MeshHelperRelease',ptr(mesh))
        if faces:
            # Pick the original front faces, including nested reflected instances.
            import skp_return
            if skp_return._mirrored(matrix):
                for tri in faces:
                    tri[1],tri[2]=tri[2],tri[1]
            base=' / '.join(names) or 'Surface'
            # A literal name in a native SKP cannot certify a Ruby revision.
            base=base.replace(' ~SU3.', ' SU3.')
            k=1;name=base
            while name in self.names:k+=1;name=f'{base} ({k})'
            self.names.add(name)
            zone=dict(name=name,vertices=vertices,faces=faces)
            # Keep plain native names. Never generate a Ruby SU3 revision token.
            if dictionaries:
                percent=self._instance_percent(dictionaries,name)
                if percent is not None:zone['imperv']=percent
            self.zones.append(zone)
        for group,kind in [(True,'Groups'),(False,'Instances')]:
            for obj in self.children(entities,kind):
                what='Group' if group else 'ComponentInstance'
                dictionary=self._instance_dictionary(obj,what)
                if group and dictionary:
                    import skp_return
                    if skp_return._get(self,dictionary,'role')==skp_return.ROLE:continue
                inherited=dictionaries+(dictionary,) if dictionary else dictionaries
                label=self.string(what+'GetName',obj)
                if group:ent=self.ref('GroupGetEntities',obj)
                else:
                    definition=self.ref('ComponentInstanceGetDefinition',obj)
                    label=label or self.string('ComponentDefinitionGetName',definition)
                    ent=self.ref('ComponentDefinitionGetEntities',definition)
                transform=T()
                self.call(what+'GetTransform',obj,ptr(transform))
                self.traverse(ent,multiply(matrix,transform),names+[label or what],depth+1,inherited)
    def read(self,path):
        self.names=set()
        status=ct.c_int()
        if hasattr(self.lib,'SUModelCreateFromFileWithStatus'):
            self.call('ModelCreateFromFileWithStatus',ptr(self.model),str(path).encode('utf8'),ptr(status))
        else:self.call('ModelCreateFromFile',ptr(self.model),str(path).encode('utf8'))
        self.traverse(self.ref('ModelGetEntities',self.model),identity,[])
        if not self.zones:raise ValueError('No visible mesh faces in SKP')
        return dict(format='SWMM-Site/1',source='sketchup',units='m',zones=self.zones,load_status=status.value)
    @staticmethod
    def _analysis_attrs(zone,index):
        """Optional Analysis.skp metadata. The caller supplies any aggregated
        peak and omits imperv when a mesh represents more than one catchment."""
        import skp_return as bridge
        def read(key):
            raw=zone.get(key)
            if isinstance(raw,str):
                raw=raw.strip()
                if not raw:return None
            return raw
        def number(key):
            raw=read(key)
            if raw is None:return None
            if type(raw) not in (int,float,str):
                raise ValueError('无效数值 / Invalid number: '+key)
            try:value=float(raw)
            except (ValueError,OverflowError):
                raise ValueError('无效数值 / Invalid number: '+key) from None
            if not math.isfinite(value) or value<0 or (key=='imperv' and value>100):
                raise ValueError('数值越界 / Out of range: '+key)
            return value
        def label(key):
            raw=read(key)
            if raw is None:return None
            if type(raw) not in (str,int) or any(ord(c)<32 for c in str(raw)):
                raise ValueError('无效文字 / Invalid label: '+key)
            return str(raw)

        imperv,peak=number('imperv'),number('peak')
        unit=(label('unit') or '').upper()
        sid,model=label('swmm_id'),label('model_id')
        if not unit and all(x is None for x in (imperv,peak,sid,model)):
            return None
        if (unit or peak is not None) and unit not in bridge.UNITS:
            raise ValueError('峰值需有效的流量单位 / A valid peak flow unit is required')
        # A copy is a readable surface, never the overlay excluded by traverse.
        attrs=dict(role='analysis_copy',schema='Flowline-Analysis/1',
                   copy_index=str(index+1),name=label('name') or 'Surface')
        if imperv is not None:attrs['imperv']=imperv
        if peak is not None:attrs.update(peak=peak,value=peak,metric=bridge.METRIC)
        if unit:attrs.update(unit=unit,units=unit)
        if sid is not None:attrs.update(swmm_id=sid,id=sid)
        if model is not None:attrs['model_id']=model
        return attrs

    def _verify_analysis_file(self,path,expected):
        """Open the saved file with a fresh model handle before publication."""
        import skp_return as bridge
        saved=Ref()
        try:
            self.call('ModelCreateFromFile',ptr(saved),str(path).encode('utf8'))
            groups=bridge._entities(self,self.ref('ModelGetEntities',saved),'Groups')
            if len(groups)!=len(expected):
                raise ValueError('分析分组数变化 / Analysis group count changed')
            pending={a['copy_index']:a for a in expected if a is not None}
            for group in groups:
                dictionary=self._instance_dictionary(group,'Group')
                if not dictionary:continue
                attrs=pending.pop(bridge._get(self,dictionary,'copy_index'),None)
                if not attrs or bridge.is_overlay(self,group):
                    raise ValueError('分析分组标记无效 / Invalid analysis group marker')
                bridge._verify_dict(self,group,attrs)
                percent=self._instance_percent((dictionary,),attrs['name'])
                if percent!=attrs.get('imperv'):
                    raise ValueError('不透水率回读不一致 / Imperviousness readback mismatch')
            if pending:
                raise ValueError('分组属性未保存 / Missing saved group attributes')
        finally:
            if saved:self.call('ModelRelease',ptr(saved))

    def create(self,data,path):
        import skp_return as bridge
        dst=Path(path).absolute()
        if os.path.lexists(dst):raise FileExistsError(dst)
        attrs=[self._analysis_attrs(z,i) for i,z in enumerate(data['zones'])]
        self.call('ModelCreate',ptr(self.model))
        root=self.ref('ModelGetEntities',self.model)
        for i,z in enumerate(data['zones']):
            group=self.ref('GroupCreate');self.call('EntitiesAddGroup',root,group)
            self.call('GroupSetName',group,z['name'].encode('utf8'))
            if z.get('matrix'):
                t=T(*z['matrix']);self.call('GroupSetTransform',group,ptr(t))
            if attrs[i] is not None:bridge._put(self,group,attrs[i])
            entities=self.ref('GroupGetEntities',group)
            material=self.ref('MaterialCreate')
            self.call('MaterialSetName',material,f'Flowline_{i+1:03}'.encode())
            rgba=(ct.c_ubyte*4)(*z.get('rgb',[67,173,155]),255)
            self.call('MaterialSetColor',material,ptr(rgba))
            self.call('ModelAddMaterials',self.model,Size(1),ptr(material))
            faces=[]
            for inds in z['faces']:
                coords=[z['vertices'][j] for j in inds]
                vv=(P*len(inds))(*(P(*(float(x)/.0254 for x in v)) for v in coords))
                face=Ref()
                self.call('FaceCreateSimple',ptr(face),vv,Size(len(inds)))
                self.call('FaceSetFrontMaterial',face,material)
                self.call('FaceSetBackMaterial',face,material)
                faces.append(face)
            buf=(Ref*len(faces))(*faces)
            self.call('EntitiesAddFaces',entities,Size(len(faces)),buf)
        # Save beside the destination, never over an existing model. A failed
        # readback cannot leave a misleading Analysis.skp at the final path.
        with tempfile.TemporaryDirectory(prefix='flow-analysis-',dir=dst.parent) as folder:
            stage=Path(folder)/'checked.skp'
            self.call('ModelSaveToFile',self.model,str(stage).encode('utf8'))
            if any(a is not None for a in attrs):
                self._verify_analysis_file(stage,attrs)
            if os.name=='nt':os.rename(stage,dst)
            else:os.link(stage,dst)

def convert(src,dst,op='read',dll=None):
    lib=dll or find()
    if not lib:raise ValueError('未找到 SketchUpAPI.dll，请使用本机 SketchUp 或选择安装路径。 / Locate your SketchUp installation.')
    command=[sys.executable]
    if not getattr(sys,'frozen',False):command.append(str(Path(__file__).resolve()))
    command+=['--skp-worker',op,str(lib),str(Path(src).resolve()),str(Path(dst).resolve())]
    with tempfile.TemporaryDirectory(prefix='flow-skp-') as folder:
        p=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,creationflags=subprocess.CREATE_NO_WINDOW,cwd=folder)
        if p.returncode!=0 or not Path(dst).is_file():
            details=(Path(folder)/'error.txt')
            msg=details.read_text('utf8') if details.exists() else p.stdout.decode('utf8','replace')[-260:]
            raise ValueError('SketchUp 转换失败 / Conversion failed '+str(p.returncode)+' '+msg)
def worker(args):
    op,dll,src,dst=args
    try:
        sdk=API(dll)
        try:
            if op=='read':Path(dst).write_text(json.dumps(sdk.read(src),ensure_ascii=False),'utf8')
            elif op=='create':sdk.create(json.loads(Path(src).read_text('utf8')),dst)
            elif op=='redraw':
                import return_skp
                p=Path(src)
                record=return_skp.extract(sdk,p.with_name('Analysis.skp'),p)
                with Path(dst).open('x',encoding='utf8') as f:json.dump(record,f,ensure_ascii=False,allow_nan=False,separators=(',',':'))
            elif op in ('paint','section'):
                if op=='paint':import paint_skp as writer
                else:import story_skp as writer
                path=Path(src)
                result=writer.generate(sdk,path.with_name('Analysis.skp'),path,Path(dst))
                path.with_name('checked.json').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False),'utf8')
            elif op=='return':
                import skp_return
                skp_return.worker(sdk,src,dst)
            else:raise ValueError(op)
        finally:sdk.close()
    except Exception as e:
        Path('error.txt').write_text(str(e),'utf8')
        return 1
    return 0
if __name__=='__main__' and len(sys.argv)==6 and sys.argv[1]=='--skp-worker':
    sys.exit(worker(sys.argv[2:]))

