"""Apply a reviewed preview only to the exact INP that produced the sheet."""
import re
def replace(source,preview):
    changes={row['id']:row for row in preview['rows'] if row['changed']}
    output=[];found=set();section=''
    for line in source.splitlines(keepends=True):
        # Preserve spacing, comments, encoding characters and section order.
        code=line.partition(';')[0]
        header=re.match(r'^\s*\[([^\]]+)\]',code)
        if header:section=header[1].upper().strip()
        elif section=='SUBCATCHMENTS':
            fields=list(re.finditer(r'\S+',code))
            if fields and fields[0][0] in changes:
                key=fields[0][0];row=changes[key]
                if key in found or len(fields)<7 or float(fields[4][0])!=row['before']:
                    raise ValueError('分区已改变 / Catchment has changed: '+key)
                if not 0<=row['after']<=row['before']<=100:raise ValueError('参数范围错误 / Check bounds')
                found.add(key)
                s,e=fields[4].span()
                value=f"{row['after']:.6f}".rstrip('0').rstrip('.')
                line=line[:s]+value.ljust(e-s)+line[e:]
        output.append(line)
    if found!=set(changes):raise ValueError('未找到全部分区 / Incomplete match')
    return ''.join(output)
def preview(studio,options):
    book=studio._book
    if not book or book.source!=options['text']:raise ValueError('请刷新图集 / Refresh the atlas')
    studio._painting=None
    studio._paint_art=None
    if options.get('sample'):
        from handoff import _file
        p=_file(studio._handoff.examples,'09-Landscape-painted.psd')
    else:p=studio._ask('psd','Photoshop')
    if not p:return None
    return inspect_sheet(studio,options,book,p)

def inspect_sheet(studio,options,book,p):
    from ps_feedback import read_feedback,FeedbackError
    from exchange import digest
    fingerprint=digest(p)
    try:
        import paint_mesh
        retained={}
        def capture(*a):
            try:retained.update(paint_mesh.capture(*a))
            except ValueError as e:retained.update(error=str(e))
        info=read_feedback(p,book,assumption=options['assumption'],strength=float(options['strength']),geometry=capture)
    except FeedbackError as e:
        raise ValueError(getattr(e,'en' if book.en else 'zh',str(e))) from e
    if digest(p)!=fingerprint:raise ValueError('文件变化，请重新选择 / PSD changed while reading')
    info.update(file=p.name,digest=fingerprint)
    new=replace(book.source,info)
    studio._painting=(book.source,new,fingerprint)
    info.update(spatialError=retained.get('error',''))
    studio._paint_art=(book,p,info,retained)
    return info
def apply(studio,options):
    job=getattr(studio,'_painting',None)
    if job is None or job[0]!=options['text'] or job[2]!=options['digest']:
        raise ValueError('请重新读取原图 / Refresh the preview')
    art=getattr(studio,'_paint_art',None)
    if art and 'strength' in options and (options['strength']!=art[2]['strength'] or options.get('assumption')!=art[2]['assumption']):
        raise ValueError('比例或涂色含义已变 / Fraction or interpretation changed')
    if art:
        from handoff import _linked,_hash
        if art[0] is not studio._book or not art[1].is_file() or _linked(art[1].lstat()) or _hash(art[1])!=job[2]:
            raise ValueError('图纸或模拟已变，请重新读取 / Sheet or model changed. Read it again.')
    studio._painting=None
    studio._paint_art=None
    return job[1]

