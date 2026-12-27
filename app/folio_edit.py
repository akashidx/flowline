"""Register a new, independently reproducible PSD origin at the reviewed location."""
from pathlib import Path
import json,copy,math,os
from plan_session import guard
import handoff,move_service,move_psd,choice_models

REG='FolioXY.json'
WRONG=('改图登记和当前选案、分块或画布不符，保留原登记文件并检查来源','Registration mismatch. Keep this work copy beside its registration and check the selected parcel.')

def _page(ctx,x,y,en):
    import shift_base
    result=ctx.check(x,y)
    guard(result['cause']=='unchanged' or result['allowed'],*WRONG)
    f=ctx.focus;zone=f['zone'];idx=f['index']
    # Shift a copy before rasterising to preserve every fractional metre.
    # Re-centering allows the editable frame to follow a distant move on a large parcel.
    doc=copy.deepcopy(ctx.doc)
    record=next(o for o in doc['options']if o['score']['id']==ctx.selected)
    row=next(q for q in record['layout']['rows']if q['id']==zone)
    part=row['parts'][idx-1]
    if result['cause']!='unchanged':
        part.update(xy=result['after_xy'],clearance_m=result['distance'])
    sheet=shift_base.draw(doc,move_service.original(doc),ctx.selected,zone,idx,en)
    ref=dict(schema='Flowline.origin/1',zone=zone,part=idx,language='en'if en else'zh',
        input_sha256=ctx.score['input_sha256'],site_sha256=doc['source_sha256'],option=ctx.selected,
        dx_m=x,dy_m=y,ppm=sheet['ppm'],frame=sheet['frame'],origin=sheet['origin'],
        original=ctx.art(en)['identity'],vertices=result['after_xy'])
    ref['identity']=move_service._fingerprint(ref)
    return sheet,ref

def write(root,ctx,s,en):
    page,ref=_page(ctx,s.dx,s.dy,en)
    guard(ref['vertices']==s.garden,*WRONG)
    path=root/'Move.psd'
    try:
        move_psd.write(path,page['base'],page['shape'],ref['identity'],en,method=ctx.focus['method'])
        choice_models.dump(root/REG,ref)
    finally:page['base'].close()
    return ref

def read(ctx,file):
    p=file.parent/REG
    if not os.path.lexists(p):return None
    try:
        guard(p.is_file() and not handoff._linked(p.lstat()) and p.stat().st_size<65536,*WRONG)
        data=json.loads(p.read_bytes())
        x,y=data['dx_m'],data['dy_m']
        guard(all(type(q)in(int,float)and math.isfinite(q)and abs(q)<1.e8 for q in (x,y)) and
              data['zone']==ctx.focus['zone'] and data['part']==ctx.focus['index'] and
              data['language']in ('zh','en'),*WRONG)
        en=data['language']=='en'
        page,expected=_page(ctx,x,y,en)
    except (ValueError,KeyError,TypeError,RecursionError,OSError,OverflowError):
        raise ValueError(' / '.join(WRONG))from None
    try:
        guard(data==expected and move_service._fingerprint(data)==move_service._fingerprint(expected),*WRONG)
        delta=move_psd.read(file,page['base'],page['shape'],expected['identity'],en)
        i,j=delta['dx'],delta['dy']
        left,top,right,bottom=page['frame']
        guard(all(left<=a+i<=right and top<=b+j<=bottom for a,b in page['shape']),
              '移出图框，请在场地上直接输入米数','Outside the edit frame. Enter a metric offset in the placement view.')
        rate=page['ppm']
        return dict(ctx.check(x+i/rate,y-j/rate),source='PSD',pixels=[i,j],ppm=rate,registered=[x,y])
    finally:page['base'].close()
