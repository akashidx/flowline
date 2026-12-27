"""Issue handoff models for Move Part, preserving the original shortlist binding."""
from __future__ import annotations
from pathlib import Path
import json
import math
import os

import choice_models
import choice_site
import handoff
import move_service as moves
from plan_session import guard

__all__=['write']


def _json(path,record):
    # Exactly the same serialization as choice_models.dump, with exclusive creation.
    with path.open('x',encoding='utf8')as f:
        json.dump(record,f,ensure_ascii=False,allow_nan=False,indent=2)


def _xy_equal(a,b):
    return (isinstance(a,(list,tuple))and len(a)==len(b)and all(
        isinstance(p,(list,tuple))and len(p)==2 and
        all(type(v)in(int,float)and math.isfinite(v)for v in p)and math.dist(p,q)<=1e-8
        for p,q in zip(a,b)))


def _check(app,task,ctx,s):
    guard(ctx.doc is task.proof and ctx.source==task.source and ctx.ticket==task.ticket and
          ctx.focus and (s.zone,s.part)==(ctx.focus['zone'],ctx.focus['index']) and
          ctx.focus['method']=='rg' and task.recover(task.source,task.ticket,ctx.selected)==s.text,
          '试算与原选案不同，请重新打开','Reopen the study from the same original choice')
    live,packet=moves.verify(app,task,ctx.selected)
    guard(s.origin and tuple(s.origin)==('models',packet['link_sha256']) and
          packet['source_sha256']==task.proof['source_sha256'],
          '原始地形关联不一致，请重新落位','Original terrain binding changed. Reconnect placement.')
    pos=ctx.check(s.dx,s.dy)
    guard((pos['allowed']or pos['cause']=='unchanged') and _xy_equal(s.garden,pos['after_xy']),
          '花园位置已变或不符合净距，请返回分块改图核对','Recheck this garden location and clearance in Move Part')
    seed=moves.one(packet,ctx.selected,s.zone,s.part)
    shift=moves.vector(seed['xy'],s.garden)
    guard(shift and math.dist(shift,(s.dx,s.dy))<=1.e-7,
          '仅支持当前分块的等面积平移','Only a translation of the current part is supported')
    return live,packet,bool(pos['allowed'])


def write(root,app,task,ctx,s,formats):
    """Return only files this function added to the Edit folder.

    Existing PSD/registration siblings are intentionally outside this manifest.
    An unchanged native model uses the verified parent ChoiceSite.json verbatim.
    A changed one carries a minimal, replayable revision beside it.
    """
    guard(isinstance(formats,(list,tuple))and formats and
          all(k in ('skp','blend')for k in formats)and len(set(formats))==len(formats),
          '请选已关联的三维格式','Select a linked model format')
    dest=moves.checked_folder(root).resolve(strict=True)
    live,packet,moved=_check(app,task,ctx,s)
    guard(all(dest!=Path(live[key]).resolve() for key in ('design','folder','plans')),
          '请使用新的改图目录，保留原件','Use a new Edit folder separate from the originals')
    reserved=['ChoiceSite.json','Edit.json','Placement.json','Choices.skp','Choices.blend']
    if any(os.path.lexists(dest/q)for q in reserved):
        raise FileExistsError('已有同名模型或落位记录，请另选目录 / Existing model or placement records. Use a fresh Edit folder.')
    selected=ctx.selected
    enabled=moves.ops(app,task)
    jobs=[]
    for key in formats:
        suffix='.'+key
        guard(suffix in enabled,'请先关联对应的原三维落位包','Connect a matching original placement first')
        worker,tool,base=choice_models.tool(app,suffix)
        guard(base in packet['files'],'原底模中没有这一格式','The original model lacks this format')
        jobs.append((worker,tool,live['design']/base,'Choices'+suffix))
    added=[]
    if moved:
        edit=moves.native_edit(packet,selected,s.zone,s.part,s.garden)
        current=choice_site.review(live['plans'],live['design'],edit)
        guard(current['review']['id']==selected and current['review']['changed']==1 and
              _xy_equal(moves.one(current,selected,s.zone,s.part)['xy'],s.garden),
              '无法复核唯一移动分块，请重试','Could not verify exactly one translated footprint')
        entry=dest/'ChoiceSite.json'
        _json(dest/'Edit.json',edit)
        _json(entry,current)
        added.extend(['Edit.json',entry.name])
        digest=handoff._hash(entry)
    else:
        entry=live['folder']/'ChoiceSite.json'
        digest=live['digest']
    for worker,tool,source,name in jobs:
        guard(handoff._hash(entry)==digest,'落位记录已变更','Placement packet changed')
        target=dest/name
        worker.generate(tool,source,entry,target,selected)
        guard(target.is_file()and not handoff._linked(target.lstat())and handoff._hash(entry)==digest,
              '三维改图副本核对失败','Unverified native work copy')
        added.append(name)
    if moved:
        record=dict(schema='Flowline.placement/1',id=selected,source=current['source'],
                    reference=current['source_sha256'],review=current['review'],
                    method='Original shortlist geometry, one XY translation only. No inflow or section simulation.',
                    files={k:handoff._hash(dest/k)for k in added})
        _json(dest/'Placement.json',record)
        added.append('Placement.json')
    live2,_,shifted=_check(app,task,ctx,s)
    guard(live2==live and shifted==moved and
          moves.ref_file(live2,task,selected,dest/jobs[0][-1])==(entry,digest),
          '落位记录与当前工程不一致，请重新生成','The exported work copy no longer matches the current project')
    return added
