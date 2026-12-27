"""One convex footprint, one integer translation, no new editable hydrology.

The application supplies the trusted original sheet and source polygon on every
read. A PSD cannot supply its own identity, scale, ground coordinates or area.
"""
from __future__ import annotations

from io import BytesIO
from pathlib import Path
import hashlib,math,os,re,struct,zlib
from PIL import Image,ImageDraw,ImageFilter

import native_psd as native
import psd_mask
import yard_pixels

SIZE=(2480,1754)
DPI=150
MAX_BYTES=64<<20
MASK='FL_MOVE'
PREFIX='FL_BASE_V1_'
MODE='请选择本次导出的分层 PSD 副本，保持 RGB 8 位 / Use a layered RGB 8-bit PSD copy of this export'
LAYERS='只保留原始底图和顶层 FL_MOVE，不能复制、隐藏或合并 / Keep the original base and visible FL_MOVE on top. No duplicates, hidden layers or merges'
LAYER_MODE='仅允许普通可见像素层，不透明度和填充均为 100%，无蒙版、效果或剪贴 / Use normal visible pixel layers at 100% opacity and fill without masks, effects or clipping'
PAPER='请保留原底图、方向、画布尺寸和 150 dpi / Keep the unchanged base, orientation, canvas and 150 dpi'
WRONG='场地、方案、分块、语言或图幅与原导出不同 / This site, option, part, language or map differs from the original export'
OUTSIDE='整个分块都须留在画布内 / Keep the entire footprint on the canvas'
SHAPE='需要画布内的单一凸多边形，含 3–256 个不同顶点 / Supply one convex polygon on the canvas with 3–256 distinct vertices'
ALTERED='分块轮廓已改变。只可按整像素移动 FL_MOVE，请勿缩放、旋转、重绘或裁切 / FL_MOVE changed. Move by whole pixels only. Do not resize, rotate, repaint or crop'
EMPTY='图上分块没有可见像素，请放大后重新导出 / No footprint pixels remain. Export at a larger map scale'
LOCKED='请选择新的 PSD 文件名，不覆盖原件 / Choose a new PSD path. Existing files will not be overwritten'

def _need(ok,msg):
    if not ok:raise ValueError(msg)

def _area(poly):
    """Fan area about the first point to avoid cancellation at distant page edges."""
    if len(poly)<3:return 0.
    x,y=poly[0]
    return .5*math.fsum((a-x)*(d-y)-(b-y)*(c-x)
                        for (a,b),(c,d)in zip(poly[1:],poly[2:]))

def _shape(shape):
    _need(isinstance(shape,(tuple,list)) and 3<=len(shape)<=256,SHAPE)
    clean=[]
    for pt in shape:
        _need(isinstance(pt,(tuple,list)) and len(pt)==2 and
              all(type(v)in (int,float) and abs(v)<100000 and math.isfinite(v)for v in pt),SHAPE)
        _need(all(-1e-8<=v<=size+1e-8 for v,size in zip(pt,SIZE)),OUTSIDE)
        clean.append(tuple(min(float(s),max(0.,round(float(v),9)))for v,s in zip(pt,SIZE)))
    _need(len(set(clean))==len(clean),SHAPE)
    area=_area(clean)
    _need(abs(area)>1e-8,SHAPE)
    if area<0:clean.reverse()
    # Test every point against every directed edge. Turn signs alone also accept a star.
    for (a,b),(c,d)in zip(clean,clean[1:]+clean[:1]):
        _need(all((c-a)*(y-b)-(d-b)*(x-a)>=-1e-8 for x,y in clean),SHAPE)
    first=min(range(len(clean)),key=clean.__getitem__)
    return clean[first:]+clean[:first]

def _clip(poly,axis,value,greater):
    """Sutherland–Hodgman half-plane clipping in continuous pixel coordinates."""
    if not poly:return []
    out=[]
    p=poly[-1]
    inside=p[axis]>=value if greater else p[axis]<=value
    for q in poly:
        here=q[axis]>=value if greater else q[axis]<=value
        if inside!=here:
            k=(value-p[axis])/(q[axis]-p[axis])
            v=p[1-axis]+k*(q[1-axis]-p[1-axis])
            out.append((value,v)if axis==0 else(v,value))
        if here:out.append(q)
        p=q;inside=here
    return out

def _coverage(points):
    """Quantize exact per-pixel polygon intersections to 8-bit alpha, once.

    A full span inside both strip boundaries is inside the whole convex strip.
    Only the edge cells require a second clip. No blur or outer stroke.
    """
    left=math.floor(min(x for x,y in points));right=math.ceil(max(x for x,y in points))
    top=math.floor(min(y for x,y in points));bottom=math.ceil(max(y for x,y in points))
    w=right-left;h=bottom-top
    pixels=bytearray(w*h)
    for row in range(top,bottom):
        strip=_clip(_clip(points,1,row,True),1,row+1,False)
        if len(strip)<3:continue
        pos=(row-top)*w-left
        lo=max(left,math.floor(min(x for x,y in strip)))
        hi=min(right,math.ceil(max(x for x,y in strip)))
        a=[x for x,y in strip if y==row]
        b=[x for x,y in strip if y==row+1]
        full0=full1=lo
        if a and b:
            full0=min(hi,max(lo,math.ceil(max(min(a),min(b)))))
            full1=max(full0,min(hi,math.floor(min(max(a),max(b)))))
            pixels[pos+full0:pos+full1]=b'\xff'*(full1-full0)
        for start,stop in ((lo,full0),(full1,hi)):
            for col in range(start,stop):
                cell=_clip(_clip(strip,0,col,True),0,col+1,False)
                pixels[pos+col]=min(255,int(abs(_area(cell))*255+.5))
    tile=Image.frombytes('L',(w,h),bytes(pixels))
    crop=tile.getbbox()
    _need(crop,EMPTY)
    return (left+crop[0],top+crop[1],left+crop[2],top+crop[3]),tile.crop(crop)

def _base(base):
    _need(isinstance(base,Image.Image) and base.size==SIZE and base.mode in ('RGB','RGBA') and
          (base.mode=='RGB' or base.getchannel('A').getextrema()==(255,255)),PAPER)
    return base.convert('RGB')if base.mode=='RGBA'else base

def _sha(image):
    return hashlib.sha256(image.tobytes()).hexdigest()

def _source(base,shape,identity,en):
    _need(isinstance(identity,str) and re.fullmatch('[0-9a-f]{64}',identity),WRONG)
    base=_base(base)
    points=_shape(shape)
    box,alpha=_coverage(points)
    # Retain the source mask's location in the consistency check. Unchanged
    # shape with a different starting point must not become a false move.
    footprint=hashlib.sha256(struct.pack('>4I',*box)+alpha.tobytes()).hexdigest()[:24]
    label=PREFIX+('EN_'if en else'ZH_')+identity+'_'+_sha(base)+'_'+footprint
    return base,points,box,alpha,label

def _paint(alpha,method):
    """Inner double keyline and diagonal strokes. The contour alpha stays untouched."""
    _need(method in (None,'deseal','rg'),'未知措施 / Unknown measure')
    body,light,dark=('#008678','#56c5b4','#073d40')if method=='rg'else('#db5926','#ffae70','#663421')
    w,h=alpha.size
    image=Image.new('RGB',(w,h),body)
    if min(w,h)>19:
        dr=ImageDraw.Draw(image)
        sep=max(10,min(26,round(max(w,h)*.072)))
        for x in range(-h,w,sep):
            dr.line((x,h,x+h,0),light,max(1,round(sep*.13)))
    # Erode in L mode with zero padding. Every border pixel is inside FL_MOVE.
    if min(w,h)>=5:
        width=min(4,max(1,min(w,h)//42))
        pad=width*2
        field=Image.new('L',(w+2*pad,h+2*pad))
        field.paste(alpha.point([0]+[255]*255),(pad,pad))
        cut=(pad,pad,pad+w,pad+h)
        inner=field.filter(ImageFilter.MinFilter(2*width+1))
        core=inner.filter(ImageFilter.MinFilter(2*width+1))
        if core.getbbox():
            output=Image.new('RGB',(w,h),dark)
            output.paste('#fff6d9',(0,0,w,h),inner.crop(cut))
            output.paste(image,(0,0),core.crop(cut))
            image=output
    image.putalpha(alpha)
    return image

def _layers(source,method):
    paper,_,box,alpha,label=source
    locked=native._Layer(label,paper.convert('RGBA'),tags=native._tag(b'lspf',struct.pack('>I',0x80000000)))
    edit=native._Layer(MASK,_paint(alpha,method),box[:2])
    merged=locked.tile.copy();merged.alpha_composite(edit.tile,edit.origin)
    return [locked,edit],merged

class _Reader(yard_pixels._Reader):
    """Share the bounded PSD decoder and its Exif, XMP and alternate layer checks."""
    def resources(self):
        try:return super().resources()
        except ValueError as e:
            if str(e)==yard_pixels.LAYERS:raise ValueError(LAYERS)from e
            raise

    def layer(self):
        pos=self.fp.tell()
        rec=super().layer()
        end=self.fp.tell()
        # Do not silently accept custom Blend If ranges that hide part of the polygon.
        self.move(pos+18+6*len(rec.channels)+12)
        block=self.enter()
        self.skip(self.num())
        n=self.num()
        _need(n<=8*17 and n%8==0 and self.read(n)==b'\0\0\xff\xff\0\0\xff\xff'*(n//8),LAYER_MODE)
        fallback=self.read(self.num('B')).decode('mac_roman')
        _need(fallback==rec.name or (rec.name.startswith(PREFIX) and len(fallback)>=31
                                     and rec.name.startswith(fallback)),LAYERS)
        self.leave(block)
        _need(self.fp.tell()==end,MODE)
        return rec

_ALLOWED={b'luni',b'lyid',b'lspf',b'lclr',b'lnsr',b'clbl',b'infx',b'knko',b'shmd',
          b'iOpa',b'fxrp',b'trnf',b'lyvr',b'name'}

def _parse(fp,source):
    base,points,box,original,label=source
    reader=_Reader(fp)
    size,dpi,layers=reader.header()
    _need(size==SIZE and dpi==DPI,PAPER)
    _need(len(layers)==2 and layers[1].name==MASK,LAYERS)
    locked,front=layers
    _need(locked.name==label,WRONG)
    _need(locked.box==(0,0,*SIZE),PAPER)
    for item in layers:
        _need(not item.flags&16 and item.tags<=_ALLOWED,LAYER_MODE)
    _need(reader.alpha(locked,size).getextrema()==(255,255),PAPER)
    _need(yard_pixels._rgb(reader,locked).tobytes()==base.tobytes(),PAPER)
    tile=reader.alpha(front,size)
    yard_pixels._rgb(reader,front)  # Decode for integrity; hue and luminance are not inputs.
    bounds=tile.getbbox()
    _need(bounds,ALTERED)
    current=tile.crop(bounds)
    _need(current.size==original.size and current.tobytes()==original.tobytes(),ALTERED)
    dx=front.box[0]+bounds[0]-box[0];dy=front.box[1]+bounds[1]-box[1]
    _need(all(0<=x+dx<=SIZE[0]and 0<=y+dy<=SIZE[1]for x,y in points),OUTSIDE)
    return dict(dx=dx,dy=dy)

def read(path:Path,base:Image.Image,shape:list,identity:str,en:bool=False)->dict:
    """Return rightward and downward signed pixel offsets. No project file is opened."""
    path=Path(path)
    source=_source(base,shape,identity,en)
    try:
        _need(path.suffix.lower()=='.psd'and path.is_file() and not path.is_symlink()
              and 32<path.stat().st_size<=MAX_BYTES,MODE)
        with path.open('rb')as fp:return _parse(fp,source)
    except (UnicodeError,struct.error,zlib.error,OverflowError,OSError)as exc:
        raise ValueError(MODE)from exc

def write(path:Path,base:Image.Image,shape:list,identity:str,en:bool=False,*,method=None)->dict:
    """Write a new editable RGB/8 PSD, never replace a prior file or an A3 presentation sheet."""
    path=Path(path)
    _need(path.parent.is_dir()and path.suffix.lower()=='.psd'and not os.path.lexists(path),LOCKED)
    source=_source(base,shape,identity,en)
    layers,merged=_layers(source,method)
    buf=BytesIO()
    native._write(buf,layers,merged,DPI)
    _need(buf.tell()<=MAX_BYTES,MODE)
    buf.seek(0)
    result=_parse(buf,source)
    _need(result==dict(dx=0,dy=0),ALTERED)
    view=buf.getbuffer()
    with path.open('xb')as fp:
        _need(fp.write(view)==len(view),'写入 PSD 失败 / Incomplete PSD write')
    return dict(result,box=list(source[2]),identity=identity,sha256=hashlib.sha256(view).hexdigest())
