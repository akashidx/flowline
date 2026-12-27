"""Read-only inventory comparison for a Flowline Design directory. Python 3.11+, standard library.

The manifest is an inventory, not a digital signature. This never opens a native
model in an editor, follows manifest-supplied paths outside the selected folder,
changes filenames, or rewrites Link.json. Provide optional *input* files explicitly.
"""
from dataclasses import dataclass
from io import BytesIO
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import stat


def _reject(message):
    raise ValueError(message)


def _unique(items):
    d={}
    for key,value in items:
        if key in d:_reject("重复 JSON 键 / Duplicate JSON key")
        d[key]=value
    return d


def _safe_name(name):
    if not isinstance(name,str):return False
    for part in name.split('/'):
        if not part or part in ('.','..') or part.endswith((' ','.')):return False
        if re.search(r'[\x00-\x1f<>:"\\|?*]',part):return False
        if re.fullmatch(r'(?:con|nul|aux|prn|com\d|lpt\d)(?:\..*)?',part,re.I):return False
    return True


def _stamp(s):
    return (s.st_size,s.st_mtime_ns,s.st_ino,s.st_dev)

def _hash(path):
    before=path.lstat()
    if _linked(before) or not stat.S_ISREG(before.st_mode):
        _reject('此文件不可读取 / Not an ordinary file')
    with path.open('rb') as inp:
        value=hashlib.file_digest(inp,'sha256').hexdigest()
    after=path.lstat()
    if _linked(after) or _stamp(before)!=_stamp(after):
        _reject('检查时文件已改变，请重试 / File changed during inspection. Retry.')
    return value


def project_key(text,full=False):
    return hashlib.sha256(text.replace('\r\n','\n').encode('utf8')).hexdigest()[:64 if full else 10]


def _inp_text(path):
    if path.stat().st_size>64*1024*1024:_reject("INP 超过 64 MB / INP over 64 MB")
    raw=path.read_bytes()
    for codec in ('utf-8-sig','gb18030','cp1252','latin1'):
        try:text=raw.decode(codec)
        except UnicodeDecodeError:continue
        break
    # Same normalization as Studio._open and atlas.Atlas.
    return text.replace('\r\n','\n')


def _linked(st):
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st,'st_file_attributes',0)&0x400)


def _enumerate(folder):
    found={}
    skip=[]
    todo=[folder]
    visited=0
    while todo:
        directory=todo.pop()
        with os.scandir(directory) as it:
            for entry in it:
                f=Path(entry.path)
                rel=f.relative_to(folder).as_posix()
                st=entry.stat(follow_symlinks=False)
                if _linked(st):
                    skip.append(rel)
                elif stat.S_ISDIR(st.st_mode):
                    todo.append(f)
                elif stat.S_ISREG(st.st_mode):
                    found[rel]=f
                visited+=1
                if visited>15000:
                    _reject("目录过大 / Select only the Design directory")
    return found,sorted(skip)


def _path_texts(obj):
    if isinstance(obj,str):
        return int(bool(re.search(r'[A-Za-z]:[/\\]|\\\\[^\\]+\\|file:/|^/(?:home|Users|tmp|var)/',obj,re.I)))
    if isinstance(obj,list):return sum(map(_path_texts,obj))
    if isinstance(obj,dict):return sum(map(_path_texts,obj.values()))
    return 0


def inventory(folder,source=None,inp=None):
    """Compare a selected Design directory and optionally its source and INP.
    Output roles are relative to that directory. An omitted source is unchecked.
    Renames require exactly one unused file of the same type and digest, and one
    missing manifest role. An existing-but-modified original is never substituted.
    """
    root=Path(folder).absolute()
    if _linked(root.lstat()):_reject("请选择实际目录 / Select an ordinary directory")
    record=root/'Link.json'
    if not record.is_file() or _linked(record.lstat()) or record.stat().st_size>8*1024*1024:
        _reject("缺少有效的 Link.json / Missing or oversized Link.json")
    raw=record.read_bytes()
    fingerprint=hashlib.sha256(raw).hexdigest()
    try:
        manifest=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_unique,
                            parse_constant=lambda _: _reject("无效数字 / Nonfinite number"))
    except (json.JSONDecodeError,UnicodeError,RecursionError):
        _reject('Link.json 格式有误，请选用原始导出清单 / Invalid Link.json. Choose the original export inventory.')
    if not isinstance(manifest,dict):_reject("清单结构不符 / Expected an inventory")
    files=manifest.get('files')
    if not isinstance(files,dict) or not 0<len(files)<=4096:
        _reject("缺少清单项 / Missing files inventory")
    def valid_hash(s,n):return isinstance(s,str) and len(s)==n and bool(re.fullmatch('[a-fA-F0-9]+',s))
    if not valid_hash(manifest.get('sha256'),64) or not valid_hash(manifest.get('inp'),10):
        _reject("来源校验信息无效 / Invalid source or project identifier")
    full=manifest.get('input_sha256')
    if 'input_sha256' in manifest and (not valid_hash(full,64) or not full.lower().startswith(manifest['inp'].lower())):
        _reject("原工程标识矛盾 / Inconsistent project identifier")
    name=manifest.get('file')
    if not _safe_name(name) or '/' in name:_reject("来源文件名无效 / Invalid source filename")
    seen=set()
    for key,value in files.items():
        if (not _safe_name(key) or key.casefold() in seen or key.casefold()=='link.json'
                or not valid_hash(value,64)):
            _reject("文件清单中存在无效路径、重复名或错误摘要 / Invalid inventory entry")
        seen.add(key.casefold())
    warnings=manifest.get('warnings',[])
    if not isinstance(warnings,list) or any(not isinstance(w,str) for w in warnings):
        _reject("清单警告格式不符 / Invalid inventory warnings")
    actual,links=_enumerate(root)
    # Windows resolves Parameters.csv to PARAMETERS.CSV. Claim any existing
    # native path before considering backups with identical digests. Preserve
    # physical spelling for the report. No manifest-provided path is opened.
    native={}
    for found in actual:
        normalized=os.path.normcase(found)
        if normalized in native:
            _reject("目录中存在大小写冲突 / Conflicting filename case")
        native[normalized]=found
    link_name=native.pop(os.path.normcase('Link.json'),None)
    if not link_name:_reject("清单已移走 / Inventory moved during check")
    actual.pop(link_name)
    matched=[]
    changed=[]
    missing=[]
    ambiguous={}
    renamed={}
    needs=defaultdict(list)
    def ext(s):return Path(s).suffix.lower()
    for rel,expected in sorted(files.items()):
        found=native.get(os.path.normcase(rel))
        path=actual.pop(found,None)
        if path is None:needs[(ext(rel),expected.lower())].append(rel)
        elif _hash(path)!=expected.lower():changed.append(rel)
        elif found!=rel:renamed[rel]=found
        else:matched.append(rel)
    candidates=defaultdict(list)
    types={k[0] for k in needs}
    for rel,path in sorted(actual.items()):
        if ext(rel) in types:candidates[(ext(rel),_hash(path))].append(rel)
    for key,roles in needs.items():
        options=candidates.get(key,[])
        if len(roles)==len(options)==1:
            renamed[roles[0]]=options[0]
            actual.pop(options[0])
        elif options:
            for role in roles:ambiguous[role]=options
        else:missing.extend(roles)
    def compare(p,want,fn):
        if p is None:return 'unchecked'
        item=Path(p)
        if not item.is_file() or _linked(item.lstat()):return 'unavailable'
        return 'match' if fn(item)==want.lower() else 'mismatch'
    origin=compare(source,manifest['sha256'],_hash)
    project=compare(inp,full or manifest['inp'],lambda p:project_key(_inp_text(p),bool(full)))
    complete=not (changed or missing or ambiguous or links)
    checkedOK=complete and all(v in ('match','unchecked') for v in (origin,project))
    if _hash(record)!=fingerprint:_reject('检查时清单已改变 / Inventory changed while reading')
    return manifest,dict(digest=fingerprint,ok=checkedOK,inventoryComplete=complete,expected=len(files),matched=len(matched),
                renamed=renamed,changed=changed,missing=sorted(missing),ambiguous=ambiguous,
                unlisted=sorted(actual),ignoredLinks=links,source=origin,project=project,
                possiblePathsInLink=_path_texts(manifest),exportWarnings=len(manifest.get('warnings',[]))
                if isinstance(manifest.get('warnings',[]),list) else None)


def verify(folder,source=None,inp=None):
    return inventory(folder,source,inp)[1]


def _role(key):
    stem=Path(key).suffix.casefold()
    if key.startswith('Artwork/'):return 'art'
    if stem=='.blend':return 'blend'
    if stem=='.skp':return 'skp'
    if stem=='.psd':return 'psd'
    if stem in ('.svg','.pdf','.png'):return 'plate'
    return 'data'


def _known(key):
    return bool(re.fullmatch(r'(?:Analysis|Overlay)\.skp|Landscape\.(?:blend|png|psd)|Flowline-A1\.(?:png|pdf|svg|psd)|(?:Surfaces|ModelSite|Runoff)\.json|(?:Parameters|Locations|SWMM-peaks-(?:CFS|GPM|MGD|CMS|LPS|MLD))\.csv|Artwork/(?:anchors\.json|(?:detail|heading|legend|main|orientation)[A-Za-z0-9_-]*\.png)', key))


def _project(text):
    if not isinstance(text,str) or not re.search(r'(?m)^\s*\[[\w ]+\]',text):
        _reject('未找到工程数据 / No project sections found')
    return text.replace('\r\n','\n')


def _file(root,rel):
    if not _safe_name(rel):_reject('无效文件名 / Invalid name')
    path=root/rel
    for parent in [path,*path.parents]:
        if _linked(parent.lstat()):_reject('请使用常规文件 / Use ordinary files')
        if parent==root:break
    if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
        _reject('文件不可用 / File unavailable')
    return path


def _rows(manifest,d):
    rows=[]
    for key in sorted(manifest['files']):
        if key in d['missing']:state='missing'
        elif key in d['changed']:state='changed'
        elif key in d['ambiguous']:state='ambiguous'
        elif key in d['renamed']:state='renamed'
        else:state='matched'
        rows.append(dict(name=key,group=_role(key),state=state,actual=d['renamed'].get(key),
                         options=d['ambiguous'].get(key,[])[:6],choices=len(d['ambiguous'].get(key,[]))))
    for group,state in (('ignoredLinks','skipped'),('unlisted','extra')):
        rows.extend(dict(name=key,group=_role(key),state=state) for key in d[group])
    order=['changed','missing','ambiguous','skipped','renamed','extra','matched']
    groups=['blend','skp','psd','plate','data','art']
    return sorted(rows,key=lambda r:(order.index(r['state']),groups.index(r['group']),r['name'].casefold()))


@dataclass
class Selection:
    folder:Path
    source:Path|None=None
    project:Path|None=None
    example:str=''


class Handoff:
    """One modal session. File handles and directory choices stay in Python."""
    def __init__(self,pick,choose,home,example_dir=None):
        self.pick=pick
        self.choose=choose
        self.home=home
        self.examples=example_dir or home.parent/'Studio'
        self.selection=None
        self.token=''
        self.snapshot=None
        self.output=None

    def options(self,studio):
        return dict(last=bool(studio._design),loaded=studio._site_source[0].name if studio._site_source else '',
                    sample=(self.examples/'Design/Link.json').is_file(),
                    revision=(self.examples/'Revision/Design/Link.json').is_file())

    def select(self,studio,op):
        import copy
        if op=='file':
            path=self.pick('json','Link.json')
            if not path:return
            if path.name.casefold()!='link.json':
                _reject('请选择 Design 目录里的 Link.json / Select Link.json in Design')
            return Selection(path.parent)
        if op=='folder':
            root=self.choose()
            if not root:return
            if not (root/'Link.json').is_file() and (root/'Design/Link.json').is_file():
                if _linked(root.lstat()):_reject('请选择常规文件夹 / Select an ordinary folder')
                root=root/'Design'
            return Selection(root)
        if op=='last' and studio._design:
            return Selection(studio._design[0])
        if op=='sample':
            return Selection(self.examples/'Design',self.home/'blender/Brookside.skp',self.home/'examples/RainGarden.inp',op)
        if op=='revision':
            return Selection(self.examples/'Revision/Design',self.examples/'Design/Landscape.blend',self.examples/'Revision/PostDesign.inp',op)
        if not self.selection:_reject('请先选择设计清单 / Select an inventory')
        new=copy.copy(self.selection)
        if op=='current':new.project=None
        elif op=='source':
            new.source=self.pick('skp blend obj json','Source')
            if not new.source:return
            if new.source.suffix.lower() not in {'.skp','.blend','.json','.obj'}:
                _reject('请选择场地模型 / Select a site model')
        elif op=='loaded' and studio._site_source:new.source=studio._site_source[0]
        elif op=='clearSource':new.source=None
        elif op=='project':
            new.project=self.pick('inp','SWMM')
            if not new.project:return
            if new.project.suffix.lower()!='.inp':_reject('请选择 INP / Select an INP file')
        elif op!='refresh':_reject('请重新选择 / Select again')
        return new

    def _read(self,key,limit=32*1024**2):
        sel,manifest,info=self.snapshot
        if (key not in manifest['files'] or key in info['missing'] or key in info['ambiguous']
                or key in info['changed']):return
        path=_file(sel.folder,info['renamed'].get(key,key))
        if path.stat().st_size>limit:return
        with path.open('rb') as f:raw=f.read(limit+1)
        if len(raw)>limit or hashlib.sha256(raw).hexdigest()!=manifest['files'][key].lower():
            _reject('文件已变化，请重新核对 / File changed. Recheck the delivery.')
        return raw

    def preview(self,key):
        import base64
        from PIL import Image
        if key not in ('Flowline-A1.png','Landscape.png'):_reject('无预览 / No preview')
        raw=self._read(key,96*1024**2)
        if not raw:return
        with Image.open(BytesIO(raw),formats=['PNG']) as image:
            w,h=image.size
            if w*h>75000000 or min(w,h)<1:return
            image.thumbnail((1560,1620))
            buf=BytesIO();image.convert('RGB').save(buf,'JPEG',quality=91)
        return dict(src='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode('ascii'),width=w,height=h)

    def restore(self):
        """Reassemble the original relative names inside a *new* folder. Only a known complete inventory suffices."""
        import tempfile,shutil
        sel,m,d=self.snapshot
        if not d['inventoryComplete'] or not d['renamed'] or not all(map(_known,m['files'])):
            _reject('需要完整的原始文件 / Original files required')
        parent=self.choose()
        if not parent:return
        if _linked(parent.lstat()) or parent.resolve().is_relative_to(sel.folder.resolve()):
            _reject('请选择原目录之外的位置 / Choose a destination outside the source folder')
        # Recheck after folder selection. Scan by role so an edited substitute cannot slip in.
        _,current=inventory(sel.folder)
        if current['digest']!=d['digest'] or not current['inventoryComplete'] or current['renamed']!=d['renamed']:
            _reject('文件已改变，请重新检查 / Files changed. Check again.')
        target=Path(tempfile.mkdtemp(prefix='Flowline_Restored_',dir=parent))/'Design'
        target.mkdir()
        for key,expected in sorted(m['files'].items()):
            path=_file(sel.folder,d['renamed'].get(key,key))
            out=target/key
            out.parent.mkdir(exist_ok=True,parents=True)
            with path.open('rb') as f,out.open('xb') as dest:
                shutil.copyfileobj(f,dest,1024*1024)
            if _hash(out)!=expected.lower():
                _reject('复制时文件已更改，副本不完整 / File changed during transfer. Copy incomplete.')
        raw=_file(sel.folder,'Link.json').read_bytes()
        if hashlib.sha256(raw).hexdigest()!=d['digest']:_reject('清单已更改，副本不完整 / Inventory changed. Copy incomplete.')
        with (target/'Link.json').open('xb') as f:f.write(raw)
        _,result=inventory(target)
        if result['matched']!=len(m['files']) or result['digest']!=d['digest']:
            _reject('副本需要复查 / Verify copy before use')
        self.output=target
        return dict(name=target.parent.name,matched=result['matched'])

    def run(self,studio,a):
        op=a['op']
        if op=='options':return self.options(studio)
        if op=='clear':
            self.selection=self.snapshot=self.output=None
            self.token=''
            return True
        if op not in ('file','folder','last','sample','revision'):
            if not self.snapshot or a.get('token')!=self.token:
                _reject('请重新选择设计包 / Select the package again')
            if op in ('plan','apply'):return self.sync(studio,a)
            if op=='preview':return self.preview(a['key'])
            if op=='restore':return self.restore()
            if op in ('reveal','destination'):
                folder=self.selection.folder if op=='reveal' else self.output
                if not folder or not folder.is_dir() or _linked(folder.lstat()):
                    _reject('文件夹不可用 / Folder unavailable')
                os.startfile(str(folder))
                return True
        sel=self.select(studio,op)
        if not sel:return
        try:manifest,d=inventory(sel.folder,sel.source)
        except PermissionError:_reject('读取失败，请检查文件是否被占用 / Check permissions and locked files')
        except FileNotFoundError:_reject('交接文件已移动，请重新选择 / Selection moved. Select the package again.')
        if sel.project:
            if not sel.project.is_file() or _linked(sel.project.lstat()):
                _reject('工程文件不可用 / Project file unavailable')
            txt=_project(_inp_text(sel.project))
        else:
            txt=a.get('text','')
            if not isinstance(txt,str):_reject('工程数据无效 / Invalid project')
            txt=txt.replace('\r\n','\n')
        actual=project_key(txt,True)
        full=manifest.get('input_sha256')
        key_ok=actual==(full or '').lower() if full else actual[:10]==manifest['inp'].lower()
        rows=_rows(manifest,d)
        info=dict(folder=sel.folder.name,parent=sel.folder.parent.name,
                  origin=manifest['file'],source=sel.source.name if sel.source else '',
                  project=sel.project.name if sel.project else '',example=sel.example,
                  key=manifest['inp'],actual=actual[:10],strong=bool(full),keyOK=key_ok,
                  rows=rows,match=d['matched'],expected=d['expected'],complete=d['inventoryComplete'],
                  sourceState=d['source'],warnings=d['exportWarnings'],paths=d['possiblePathsInLink'],
                  restore=bool(d['inventoryComplete'] and d['renamed'] and all(map(_known,manifest['files']))),
                  previews=[key for key in ('Flowline-A1.png','Landscape.png') if any(
                    z['name']==key and z['state'] in ('matched','renamed') for z in rows)])
        previous=self.snapshot
        self.snapshot=sel,manifest,d
        try:
            info['analysis']=self.details(txt,manifest)
        except Exception:
            self.snapshot=previous
            raise
        info['eligibility']=self.eligibility(sel,d,info.get('analysis'))
        self.active=actual
        self.token=os.urandom(16).hex()
        self.selection=sel
        self.output=None
        return dict(info,token=self.token)

    def details(self,txt,manifest):
        params=self._read('Parameters.csv')
        if not params:return None
        import link_audit
        return link_audit.audit(txt,manifest,params,self._read('ModelSite.json'),source=self._read('Surfaces.json'))

    @staticmethod
    def eligibility(sel,d,z):
        if sel.project:return 'editor'
        if not z or any(z.get('files',{}).get(k)!='match' for k in ('ModelSite.json','Surfaces.json','Parameters.csv')):
            return 'noSite'
        if d['source'] not in ('match','unchecked'):return 'source'
        if z['relation'] in ('conflict','units_changed') or set(z['issues'])-{'percentages_changed','external_inputs_unchecked'}:
            return 'conflict'
        if not z['different']:return 'same'
        return 'review'

    def sync(self,studio,a):
        import sync_site,terrain,tempfile
        sel,m,d=self.snapshot
        text=_project(a.get('text'))
        if project_key(text,True)!=self.active:
            _reject('当前工程已更新，请重新核对 / Project changed. Check again.')
        if _hash(_file(sel.folder,'Link.json'))!=d['digest']:
            _reject('交接清单已更新，请重新核对 / Inventory changed. Check again.')
        if sel.source and (_linked(sel.source.lstat()) or _hash(sel.source)!=m['sha256'].lower()):
            _reject('原场地已变化 / Original site changed.')
        z=self.details(text,m)
        if self.eligibility(sel,d,z)!='review':
            _reject('请确认当前工程和原始参数表 / Verify the active project and original parameter table.')
        # Pass a verified byte snapshot through the same site reader used on manual import.
        # No external model is launched and no active site state is replaced.
        model=self._read('ModelSite.json')
        with tempfile.NamedTemporaryFile(suffix='.json',dir=studio._wd,delete=False) as f:
            f.write(model);temp=Path(f.name)
        site=terrain.read_site(temp)
        opts=dict(slope=False,map_units=a.get('map_units') or None)
        if a['op']=='plan':return sync_site.preview(text,site,**opts)
        return sync_site.apply(text,site,ids=a.get('ids',[]),token=a.get('planToken'),**opts)
