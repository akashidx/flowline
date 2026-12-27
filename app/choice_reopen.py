"""Reconnect a completed search to an original native-placement export.

Only reads local files. No cache, launching of native software, or changes
to a search or its ticket. Call under the same application lock as readModel
and only replace _choice_binding after bind() returns successfully.
"""
from pathlib import Path
from contextlib import contextmanager
import csv
import io
import math
import os
import re

import choice_site as site
import handoff
from pair_export import cell
from plan_session import digest


class ReopenError(ValueError):
    """Short bilingual diagnostics with no user path or untrusted text."""


def _need(ok,zh,en):
    if not ok:
        raise ReopenError(zh+' / '+en)


def _folder(value):
    name=os.fspath(value)
    _need(isinstance(name,str) and name.strip() and not name.replace('/','\\').startswith('\\\\'),
          '请选择常规本地目录','Choose an ordinary local folder')
    path=Path(name).absolute()
    _need(path.is_dir(),'找不到原目录。请恢复底模和落位目录，或重新关联本轮文件。','Folder missing. Restore the reference and placement folders or reconnect this run.')
    _need(not handoff._linked(path.lstat()),
          '请使用普通目录，不能用链接或目录联接','Use a regular folder, not a link or junction')
    return path


def _same(a,b):
    # JSON writes Python tuples as arrays. An entered "1" and "1.0" both
    # mean exactly one metre. Never let booleans masquerade as those numbers.
    if type(a) is dict:
        return type(b) is dict and a.keys()==b.keys() and all(_same(v,b[k]) for k,v in a.items())
    if isinstance(a,(tuple,list)):
        return isinstance(b,(tuple,list)) and len(a)==len(b) and all(_same(x,y) for x,y in zip(a,b))
    if type(a) in (int,float):
        return type(b) in (int,float) and a==b and math.isfinite(a) and math.isfinite(b)
    return type(a) is type(b) and a==b


def _goals(value):
    _need(type(value) is dict and value.keys()<={'peak_pct','volume_pct'},
          '无法核实削峰或减量目标','Cannot verify the reduction targets')
    return {'peak_pct':0,'volume_pct':0,**value}


def _active(task,selected):
    p=getattr(task,'proof',None)
    _need(getattr(task,'progress',{}).get('stage')=='complete' and isinstance(p,dict)
          and p.get('schema')=='Flowline.search/1' and p.get('outcome')=='improved'
          and p.get('volume_only') is False and p.get('ticket')==task.ticket and task.ticket
          and p['source_sha256']==digest(task.source) and 1<=len(p['options'])<=3,
          '请打开原基准模型，以相同设置重新试算并取得短历时入选方案',
          'Rerun the original subdaily reference using the original settings and complete the shortlist')
    ids=[q['score']['id'] for q in p['options']]
    _need(isinstance(selected,str) and re.fullmatch(r'[0-9a-f]{16}',selected)
          and selected in ids and len(set(ids))==len(ids) and ids==p['selection']['recommended']
          and set(ids)==set(task.catalog) and all(_same(q,task.catalog[q['score']['id']]) for q in p['options']),
          '请选择本次试算的有效入选方案','Select an active finalist from the current search')
    return p,ids


_NATIVE=(('.blend','Choices.blend','Landscape.blend'),('.skp','Choices.skp','Analysis.skp'))
_FIXED={'Plans/Choices.json','ChoiceSite.json','Terrain.csv'}
_PLAN_FILES={'00-Reference.inp','Measures.csv','Footprints.csv','Footprints.dxf',
             'Choices.svg','Choices.pdf','Choices.png','Choices.psd'}


def _issue(folder):
    _need((folder/'Placement.json').is_file(),
          '请选择含 Placement.json 和 Plans 的首次三维落位目录',
          'Choose the first 3D placement folder containing Placement.json and Plans')
    hdr=site._decode(site._read(folder,'Placement.json',1))
    _need(isinstance(hdr,dict) and hdr.get('schema')=='Flowline.placement/1'
          and 'review' in hdr and hdr['review'] is None and (folder/'Plans').is_dir(),
          '请选择首次落位包，改绘包不能代替原件','Choose the original placement, not a revised export')
    _need(hdr.keys()=={'schema','id','source','reference','method','review','files'}
          and hdr['method']=='TIN drape, plan area unchanged. Display lifts are not elevation changes.',
          '首次落位清单格式或计算说明已改变','Original placement record or method changed')
    files=hdr['files']
    formats=[ext for ext,k,_ in _NATIVE if k in files]
    _need(isinstance(files,dict) and formats and
          set(files)==_FIXED|{k for ext,k,_ in _NATIVE if ext in formats},
          '首次落位清单缺少原件或含未知项目','Missing or unexpected entries in the placement manifest')
    try:
        pack=site._Bundle(folder,'Placement.json')
        _need(site._equal(hdr,pack.doc) and all(pack.stamps[k][0]>0 for k in files),
              '落位清单发生变化或存在空文件','Placement manifest changed or a file is empty')
    except ReopenError:
        raise
    except (ValueError,TypeError,OSError,KeyError) as exc:
        raise ReopenError('落位清单与文件不符，请保留三维原件，编辑时另存副本 / '
                          'Placement files changed. Keep the original models and save edits separately') from exc
    return pack,formats


def _ground_files(plans,doc):
    """Issued land views are optional for historic exports. Verify every declared view."""
    if 'Ground.json' not in doc['files']:return set()
    record=site._decode(site._read(plans,'Ground.json',4,doc['files']['Ground.json']))
    _need(record.get('schema')=='Flowline.ground/1' and record.get('source')==doc['source_sha256'],
          '原位图与基准不符','Ground study reference mismatch')
    successful=[r for r in record['drawings'] if not r.get('unavailable')]
    expected={'Ground.pdf'} if successful else set()
    _need(len(successful)<=3,'原位图页数不符','Unexpected ground view count')
    for index,item in enumerate(successful,1):
        name='Ground-%02d'%index
        _need(item['label']==name and set(item['options'])<=set(doc['proposals'].values()),
              '原位图与入选编号不符','Ground view or proposal mismatch')
        expected.update(name+ext for ext in ('.svg','.png','.psd'))
    _need(set(record['files'])==expected,'原位图清单不完整','Ground view inventory incomplete')
    for name in expected:
        path=handoff._file(plans,'Terrain/'+name)
        _need(0<path.stat().st_size<1024**3 and handoff._hash(path)==record['files'][name],
              '原位图已改变，请另存副本。','Ground sheet changed. Edit copies only.')
    return {'Ground.json'}


def _compare(task,live,ids,pack,doc):
    p=pack.doc
    _need(p.get('source')==live['source_sha256'][:10] and
          p.get('reference')==doc.get('source_sha256')==live['source_sha256'],
          '基准 INP 与首次导出不同，请打开原 Plans 中的 00-Reference.inp',
          'Reference INP differs. Open 00-Reference.inp from the original Plans folder')
    _need(p.get('id') in ids and doc['selection']['recommended']==ids,
          '入选编号或顺序不同，请使用相同模型、约束和试算设置',
          'Finalists or their order differ. Use the original model, constraints and trial settings')
    # The initial visible choice may differ from the one the user edits later.
    # Every option, not just the selected one, has to match this new search.
    constraints=('capacity','budget_m2','methods','trials_per_method','setback_m','map','volume_only')
    _need(all(_same(doc[k],live[k]) for k in constraints) and _same(_goals(doc['goal']),_goals(live['goal'])),
          '面积、保护区、禁改范围、退距、目标或试算设置已改变，请按原设置重新计算',
          'Budget, protection, exclusions, setback, targets or search settings differ. Repeat the original search')
    # Ignore only the per-process ticket and export-only file metadata.
    current={k:v for k,v in live.items() if k not in ('ticket','goal')}
    saved={k:v for k,v in doc.items() if k not in ('files','text_layers','proposals','goal')}
    _need(_same(current,saved),
          '入选方案、落位、试算指标或时序与原包不一致，请重新生成三维落位包',
          'Options, geometry, simulation metrics or time series differ. Export a new placement')
    names={f'{i:02d}-{o["role"]}.inp':o['score']['id'] for i,o in enumerate(live['options'],1)}
    _need(doc['proposals']==names and set(doc['files'])==_PLAN_FILES|set(names)|_ground_files(pack.path/'Plans',doc)
          and type(doc.get('text_layers')) is int and doc['text_layers']>0,
          '请保留 Plans 子目录、全部入选模型及原始图表','Keep the complete Plans folder with all input files and charts')
    _need(doc['files']['00-Reference.inp']==live['source_sha256'] and all(
          doc['files'][name]==digest(task.recover(task.source,task.ticket,key)) for name,key in names.items()),
          '按当前试算恢复的模型与入选文件不符','Reconstructed INPs differ from the issued files')


class _Terrain:
    """Run the existing terrain CSV writer into memory only."""
    def __truediv__(self,name):
        _need(name=='Terrain.csv','地形表格式不符','Unexpected terrain table')
        return self

    @contextmanager
    def open(self,mode,encoding,newline):
        with io.StringIO(newline=newline) as stream:
            yield stream
            self.digest=site._sha(stream.getvalue().encode(encoding))


def _measures(doc):
    # Mirror the tabular field order of choice_save.export. Each row repeats
    # a system total; do not sum it or interpret it as a catchment value.
    with io.StringIO(newline='') as stream:
        writer=csv.writer(stream)
        writer.writerow(['file','selection','measure','catchment','area_m2','impervious_before_pct',
                         'impervious_after_pct','new_RG_units','new_RG_unit_area_m2',
                         'new_RG_from_impervious_pct','system_peak_repeated','flow_unit',
                         'system_surface_rpt_m3_repeated'])
        for i,option in enumerate(doc['options'],1):
            score=option['score']
            plan=score['plan']
            role=option['role']
            design=score['design']
            for row in plan['rows']:
                writer.writerow([f'{i:02d}-{role}.inp',role,row.get('method',plan['kind']),cell(row['id']),row['area_m2'],
                                 row['before'],row['after'],row.get('units',''),row.get('unit_area_m2',''),
                                 row.get('from_imperv_pct',''),'' if doc.get('volume_only') else design['peak'],design['flow'],design['volume_m3']])
        return site._sha(stream.getvalue().encode('utf-8-sig'))


def _rebuild(plans,design,pack,formats,doc):
    from choice_models import measurements
    # Recheck every Plans and Design asset, reconstruct each INP, reproduce
    # placement and footprint tables, then recompute TIN clipping and heights.
    try:
        packet=site.bind(plans,design)
    except (OSError,ValueError,KeyError,TypeError) as exc:
        raise ReopenError('原 Plans 或 Design 不完整、已更改或不是同一基准，请选择原始完整目录 / '
                          'Original Plans or Design files are missing, changed or mismatched') from exc
    _need(packet['choices_sha256']==pack.files['Plans/Choices.json'] and
          all(base in packet['files'] for ext,_,base in _NATIVE if ext in formats)
          and site._equal(packet,site._decode(pack.read('ChoiceSite.json'))),
          '原落位包与所选 Design 的地形、项目或文件标识不符',
          'The issued geometry or provenance differs from the selected Design')
    table=_Terrain()
    measurements(table,packet)
    _need(table.digest==pack.files['Terrain.csv'] and _measures(doc)==doc['files']['Measures.csv'],
          '地形或措施表与重新核对的方案不一致','Terrain or measure table differs from the verified layout')
    pack.confirm()


def bind(task,design,placement_folder,selected):
    """Return a fresh _choice_binding only for the same completed search.

    This is a consistency check against local manifests and live computation,
    not authentication of a publisher. Extraction still validates native
    geometry using the original, exact ChoiceSite.json from the selected folder.
    """
    try:
        live,ids=_active(task,selected)
        ticket=task.ticket
        folder=_folder(placement_folder)
        origin=_folder(design)
        pack,formats=_issue(folder)
        plans=folder/'Plans'
        doc=site._decode(pack.read('Plans/Choices.json'))
        _compare(task,live,ids,pack,doc)
        _rebuild(plans,origin,pack,formats,doc)
        _need(task.ticket==ticket and task.proof is live and task.progress.get('stage')=='complete'
              and digest(task.source)==live['source_sha256'],
              '校验期间工程或试算发生变化，请重试','Search or project changed during verification')
        return dict(folder=folder,ticket=ticket,plans=plans,formats=formats,
                    digest=pack.files['ChoiceSite.json'],design=origin)
    except ReopenError:
        raise
    except (OSError,ValueError,TypeError,AttributeError,IndexError,KeyError,ArithmeticError,
            RecursionError,AssertionError,csv.Error) as exc:
        raise ReopenError('无法核实落位记录，请选择首次导出的完整三维落位包和对应的原始 Design / '
                          'Cannot verify placement. Select the first complete export and its original Design') from exc
