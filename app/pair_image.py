"""Register two Flowline-Axon/1 transparent plates using their shared orthographic camera.

Only supplied bytes are read. Callers verify package hashes, model geometry and
hydrology separately. Coordinates are image-edge pixels from top left, with +Y
downward. No estimated warp or automatic colour adjustment is ever applied.
"""
import io
import json
import math
import re
from statistics import median

from PIL import Image, ImageChops, ImageOps


_CAMERA=(2000,1310)
_MAIN='Artwork/'
_BAD='轴测图层或锚点格式无效 / Invalid axonometric artwork or anchors'
_VIEW='轴测视角、场地轮廓或定位不一致，请以相同视角重新出图 / Incompatible projection or site silhouette'
_COLOR='径流图例的单位或颜色不一致 / Runoff units or colour keys differ'
_RANGE='两图色标范围不同，请分别查看 / Different colour ranges require separate legends'


def _check(test,why=_BAD):
    if not test:
        raise ValueError(why)


def _unique(pairs):
    obj={}
    for key,val in pairs:
        _check(key not in obj)
        obj[key]=val
    return obj


def _numbers(v,n,integral=False):
    _check(isinstance(v,list) and len(v)==n)
    for x in v:
        _check((type(x) is int or (not integral and type(x) is float)) and -1e7<x<1e7)
    return tuple(v)


def _meta(files):
    raw=files.get(_MAIN+'anchors.json')
    _check(isinstance(raw,bytes) and 0<len(raw)<=4*1024*1024,
           '缺少有效的定位文件 / Missing or oversized Artwork/anchors.json')
    try:
        doc=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=_unique,
                       parse_constant=lambda _: _check(False))
    except (ValueError,RecursionError):
        raise ValueError(_BAD) from None
    _check(isinstance(doc,dict) and doc.get('format')=='Flowline-Axon/1')
    _check(_numbers(doc.get('camera'),2,True)==_CAMERA,_VIEW)
    w,h=_numbers(doc.get('canvas'),2,True)
    _check(640<=w<=7680 and abs(h-w*.655)<=1,_VIEW)
    _check(type(doc.get('hasDetail')) is bool and isinstance(doc.get('assets'),dict))
    labels=doc.get('labels')
    _check(isinstance(labels,list) and 1<=len(labels)<=3000 and doc.get('labelsCount',len(labels))==len(labels))
    return doc,w,h


def _box(doc,key):
    item=doc['assets'].get(key)
    _check(isinstance(item,dict) and item.get('file')==key+'.png')
    x,y,r,b=_numbers(item.get('box'),4,True)
    w,h=doc['canvas']
    # The official crop can extend beyond the paper by its 16 camera-unit pad.
    pad=math.ceil(w*.009)+2
    _check(-pad<=x<r<=w+pad and -pad<=y<b<=h+pad)
    _check(_numbers(item.get('size'),2,True)==(r-x,b-y) and (r-x)*(b-y)<=40_000_000)
    return x,y,r,b


def _png(files,key,box):
    raw=files.get(_MAIN+key+'.png')
    _check(isinstance(raw,bytes) and 0<len(raw)<=120*1024*1024,
           '缺少可用的透明图片 / Missing or oversized transparent PNG')
    expected=(box[2]-box[0],box[3]-box[1])
    try:
        with Image.open(io.BytesIO(raw),formats=('PNG',)) as im:
            _check(im.mode=='RGBA' and im.size==expected and not im.is_animated)
            im.verify()
        result=Image.open(io.BytesIO(raw),formats=('PNG',))
        result.load()
        return result
    except (OSError,ValueError,Image.DecompressionBombError,EOFError,SyntaxError,OverflowError):
        raise ValueError('透明 PNG 的尺寸或内容与清单不符 / Invalid RGBA PNG or crop dimensions') from None


def _legend(files,doc,w,h,legend_labels):
    text=doc.get('scaleText')
    _check(isinstance(text,list) and len(text)==3 and all(isinstance(t,str) for t in text)
           and text==legend_labels,'图例缺失或不是数值径流量 / Missing numeric runoff legend')
    title=' '.join(text[0].split())
    hit=re.fullmatch(r'(地表径流量|SURFACE RUNOFF)\s*/\s*(L/s|LPS|CMS|MLD|CFS|GPM|MGD)',title,re.I)
    _check(hit,_COLOR)
    unit=hit.group(2).upper().replace('L/S','LPS')
    _check(all(re.fullmatch(r'\d+(?:\.\d+)?',t) and len(t)<40 for t in text[1:]),_RANGE)
    low,high=map(float,text[1:])
    _check(0<=low<high,_RANGE)
    colors=[]
    if _MAIN+'legend-scale.png' in files:
        box=_box(doc,'legend-scale')
        img=_png(files,'legend-scale',box)
        # The six emitted Blender legend swatches begin at (80,1232) on this camera.
        # Sample their interiors, away from labels, antialiasing and separator gaps.
        previous=None
        for i in range(6):
            samples=[]
            for dx in (20,38,56):
                for dy in (5,7,9):
                    x=int((80+i*77+dx)*w/2000)-box[0]
                    y=int((1232+dy)*h/1310)-box[1]
                    _check(0<=x<img.width and 0<=y<img.height,_COLOR)
                    samples.append(img.getpixel((x,y)))
            rgba=tuple(int(median(c)) for c in zip(*samples))
            _check(rgba[3]>=245 and sum(max(abs(a-b) for a,b in zip(p,rgba))<6 for p in samples)>=6,_COLOR)
            brightness=sum(a*b for a,b in zip(rgba,(.2126,.7152,.0722)))
            _check(previous is None or brightness<previous-3,_COLOR)
            previous=brightness
            colors.append('#%02X%02X%02X'%rgba[:3])
        img.close()
    return dict(label=title,min=low,max=high,unit=unit,colors=colors)


def _read(files,ids,meta,projected):
    doc,w,h=meta
    main=_box(doc,'main')
    key='main-clean' if _MAIN+'main-clean.png' in files else 'main-base'
    crop=_box(doc,key)
    sx,sy=w/2000,h/1310
    rect=tuple(t/f for t,f in zip(crop,(sx,sy,sx,sy)))
    _check(rect[1]>=145 and rect[3]<=1180 and rect[2]<=(1475 if doc['hasDetail'] else 2020),_VIEW)
    positions={}
    if projected:
        entries=doc['site_positions']
        _check(isinstance(entries,list) and len(entries)==len(ids),_VIEW)
        for rec in entries:
            _check(isinstance(rec,dict) and isinstance(rec.get('id'),str) and rec['id'] in ids and rec['id'] not in positions,_VIEW)
            px,py=_numbers(rec.get('point'),2)
            _check(rect[0]<px<rect[2] and rect[1]<py<rect[3],_VIEW)
            positions[rec['id']]=(px,py)
    legend=[]
    found=[]
    for label in doc['labels']:
        _check(isinstance(label,dict) and isinstance(label.get('text'),str))
        title=label['text']
        x,y=_numbers([label.get('x'),label.get('y')],2)
        if label.get('asset')=='legend' and x<.30*w:
            legend.append(title)
        if projected or label.get('asset')!='main':
            continue
        found.append((title,x/sx,y/sy))
        if title not in ids:
            continue
        _check(title not in positions,'重复的分区锚点 / Duplicate zone anchor · '+title[:48])
        _check(main[0]<=x<main[2] and main[1]<=y<main[3],_VIEW)
        dx,dy=_numbers(label.get('relative'),2)
        _check(abs(x-main[0]-dx)<.01 and abs(y-main[1]-dy)<.01,_VIEW)
        if 'box' in label or 'relativeBox' in label:
            a,b,c,e=_numbers(label.get('box'),4)
            rel=_numbers(label.get('relativeBox'),4)
            _check(a<c and b<e and a-3*sx<=x<=c+3*sx and b-3*sy<=y<=e+6*sy,_VIEW)
            _check(all(abs(v-main[i%2]-rel[i])<.01 for i,v in enumerate((a,b,c,e))),_VIEW)
        positions[title]=(x/sx,y/sy)
    absent=sorted(ids-set(positions))
    if absent:
        raise ValueError('缺少可识别的分区锚点 / Missing zone anchors · '+', '.join(k[:36] for k in absent[:4]))
    _check(len(set(positions.values()))==len(ids),_VIEW)
    # Very large readings can widen a badge. The ID portion then shifts left
    # by exactly half the added width, with the terrain projection unchanged.
    for name,(x,y) in (() if projected else positions.items()):
        title_width=max(51,18+sum(14 if c.isascii() else 20 for c in name))
        shifts=[]
        for value,px,py in found:
            if not re.fullmatch(r'[0-9]+(?:\.[0-9]+)?(?:e[+-]?[0-9]+)?',value,re.I):
                continue
            delta=(max(65.,11.*len(value)+10)-65.)/2
            if abs(py-y)<1.5 and abs(px-x-(title_width*.5+31.5+delta))<.25:
                shifts.append(delta)
        if len(shifts)==1:
            positions[name]=(x+shifts[0],y)
    legend=_legend(files,doc,w,h,legend)
    return dict(files=files,key=key,sx=sx,sy=sy,box=crop,rect=rect,positions=positions,
                detail=doc['hasDetail'],scale=legend)


def _resample(im,box,size):
    # Pillow uses premultiplied alpha for RGBA Lanczos. Keep subpixel crop
    # offsets, and pad only when a different crop extends beyond this plate.
    a,b,c,d=box
    pad=(max(0,math.ceil(-a)),max(0,math.ceil(-b)),
         max(0,math.ceil(c-im.width)),max(0,math.ceil(d-im.height)))
    if any(pad):
        im=ImageOps.expand(im,pad,fill=0)
        box=(a+pad[0],b+pad[1],c+pad[0],d+pad[1])
    return im.resize(size,Image.Resampling.LANCZOS,box=box)


def _render(source,rect,size,mask_size):
    orig=_png(source['files'],source['key'],source['box'])
    box=tuple(coord*k-source['box'][i%2] for i,(coord,k) in enumerate(
         zip(rect,(source['sx'],source['sy'],source['sx'],source['sy']))))
    _check(box[2]-box[0]<=1.20*orig.width and box[3]-box[1]<=1.20*orig.height,_VIEW)
    alpha=orig.getchannel('A')
    _check(alpha.getextrema()==(0,255),'主图必须有透明背景与实体 / Expected a transparent plate with opaque geometry')
    mask=_resample(alpha,box,mask_size).point([0]*220+[255]*36)
    area=mask.histogram()[255]
    _check(.025*math.prod(mask_size)<area<.98*math.prod(mask_size),_VIEW)
    del alpha
    image=_resample(orig,box,size)
    orig.close()
    buffer=io.BytesIO()
    image.save(buffer,format='PNG',compress_level=4)
    image.close()
    return buffer.getvalue(),mask,area


def _compare_silhouettes(left,right,la,ra,anchors):
    """Independent registration check on opaque silhouettes, not rendered runoff RGB."""
    overlap=ImageChops.multiply(left,right).histogram()[255]
    iou=overlap/(la+ra-overlap)
    envelope=max(abs(v-w) for v,w in zip(left.getbbox(),right.getbbox()))
    _check(iou>=.986 and envelope<=3,_VIEW)
    # Reject an incorrect crop origin even if it only changes the overall IoU
    # slightly. A one-pixel translation must not improve the match materially.
    for dx,dy in ((-1,0),(1,0),(0,1),(0,-1)):
        neighbor=ImageChops.offset(right,dx,dy)
        trial=ImageChops.multiply(left,neighbor).histogram()[255]
        _check(trial-overlap <= .00060*min(la,ra),_VIEW)
    w,h=left.size
    radius=max(4,round(w*.013))
    for point in anchors:
        x,y=round(w*point['u']),round(h*point['v'])
        area=(x-radius,y-radius,x+radius+1,y+radius+1)
        _check(all(mask.crop(area).getbbox() for mask in (left,right)),
               '分区锚点远离可见场地 / Zone anchor outside visible site · '+point['name'][:48])
    return iou


def align(left,right,ids,width=1740,allow_rescale=False):
    """Return two equal-size transparent PNG byte strings and ordered ID anchors.

    Each mapping requires Artwork/anchors.json and Artwork/main-clean.png or
    Artwork/main-base.png. Pass Artwork/legend-scale.png on both sides to
    validate the six emitted colours. If it is absent, paletteVerified is false.
    Numeric legend limits must match unless allow_rescale is explicitly True.
    A caller must not present unequal scales as a common colour ramp.
    """
    _check(type(width) is int and 128<=width<=4096 and type(allow_rescale) is bool,
           '合成宽度应为 128–4096 像素 / Output width must be 128–4096 px')
    _check(isinstance(ids,(list,tuple)) and len(ids)<=120,
           '当前轴测对照支持不超过 120 个独立分区 / Up to 120 individual zones are supported.')
    _check(len(ids)>0 and
           all(isinstance(s,str) and 0<len(s)<=256 and s.strip()==s and not any(ord(c)<32 for c in s) for s in ids)
           and len(set(ids))==len(ids),'请提供唯一分区编号 / Unique zone IDs required')
    _check(isinstance(left,dict) and isinstance(right,dict))
    metas=(_meta(left),_meta(right))
    projected=all('site_positions' in d[0] for d in metas)
    a,b=(_read(files,set(ids),meta,projected) for files,meta in zip((left,right),metas))
    _check(a['detail']==b['detail'],_VIEW)
    la,lb=a['scale'],b['scale']
    verified=bool(la['colors'] and lb['colors'])
    _check(la['unit']==lb['unit'] and (not verified or la['colors']==lb['colors']),_COLOR)
    same=(la['min'],la['max'])==(lb['min'],lb['max'])
    _check(same or allow_rescale,_RANGE)
    # Common camera-space extent. Rounding is applied only to the output
    # height, never to independent crop origins or source label coordinates.
    x,y,r,t=(fn(v,w) for fn,v,w in zip((min,min,max,max),a['rect'],b['rect']))
    ratio=width/(r-x)
    height=math.ceil((t-y)*ratio)
    _check(32<=height<=8192 and width*height<=16_777_216,_VIEW)
    rect=(x,y,r,y+height/ratio)
    size=(width,height)
    check_width=max(512,min(1400,round(1000*width/height)))
    mask_size=(check_width,round(check_width*height/width))
    anchors=[]
    max_error=0.
    for name in ids:
        p=a['positions'][name]
        q=b['positions'][name]
        err=math.dist(p,q)
        max_error=max(max_error,err*ratio)
        _check(err<=.7,_VIEW+' · '+name[:48])
        ax=((p[0]+q[0])/2-x)*ratio
        ay=((p[1]+q[1])/2-y)*ratio
        _check(0<ax<width and 0<ay<height,_VIEW)
        anchors.append(dict(name=name,x=ax,y=ay,u=ax/width,v=ay/height))
    lpng,lmask,larea=_render(a,rect,size,mask_size)
    rpng,rmask,rarea=_render(b,rect,size,mask_size)
    iou=_compare_silhouettes(lmask,rmask,larea,rarea,anchors)
    return dict(width=width,height=height,left=lpng,right=rpng,anchors=anchors,
                scale=la,scaleRight=lb,sameScale=same,
                quality=dict(anchorSource='projected' if projected else 'label',maxAnchorErrorPx=round(max_error,6),silhouetteIoU=round(iou,7),
                             paletteVerified=verified,method='Flowline-Axon/1',cameraBox=list(rect),
                             leftAsset=a['key'],rightAsset=b['key']))
