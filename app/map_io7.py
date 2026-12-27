"""Explicit, local backdrop exchange. No path is opened from INP or from the ZIP."""
import base64
import hashlib
from io import BytesIO
import json
import math
from pathlib import Path
import zipfile

from PIL import Image

LIMIT = 32 * 1024**2
MAX_PIXELS = 32_000_000
PREFIX = 'data:image/png;base64,'
SCHEMA = 'Flowline.backdrop/1'


def require(ok, text='底图文件无效 / Invalid backdrop'):
    if not ok:
        raise ValueError(text)


def local(path):
    p=Path(path)
    require(p.is_absolute() and not str(p).startswith(('\\\\','//')) and not p.is_symlink(),
            '请选择本机上的普通文件 / Choose a local regular file')
    return p


def pixels(raw):
    require(0 < len(raw) <= LIMIT, '底图应不超过 32 MiB / Limit the image to 32 MiB')
    with Image.open(BytesIO(raw), formats=['PNG','JPEG','BMP']) as img:
        require(img.width * img.height <= MAX_PIXELS and getattr(img,'n_frames',1)==1,
                '单帧图片最多 3200 万像素 / One image, up to 32 megapixels')
        mode='RGBA' if 'A' in img.getbands() or 'transparency' in img.info else 'RGB'
        # Preserve raster order for world-file registration. Drop metadata.
        data=Image.frombytes(mode,img.size,img.convert(mode).tobytes())
        target=BytesIO()
        data.save(target,'PNG',compress_level=3)
        require(target.tell()<=LIMIT,'转换后的 PNG 超过 32 MiB / Converted PNG exceeds 32 MiB')
        return dict(src=PREFIX+base64.b64encode(target.getvalue()).decode('ascii'),px=data.width,py=data.height)


def placement(d):
    def numeric(v):
        return type(v) in (int,float) and abs(v)<1e16 and math.isfinite(v)
    b=d.get('bounds')
    require(type(b) is list and len(b)==4 and all(map(numeric,b)) and b[0]<b[2] and b[1]<b[3])
    alpha,watermark=d.get('alpha'),d.get('watermark',False)
    require(numeric(alpha) and 0<=alpha<=1 and type(watermark) is bool)
    unit=d.get('unit') or 'NONE'
    require(unit in ('NONE','METERS','FEET','DEGREES'))
    m=d.get('world')
    if m is not None:
        require(type(m) is list and len(m)==6 and all(map(numeric,m)))
        a,j,k,e,c,f=m
        require(abs(a*e-k*j)>1e-12*math.hypot(a,j)*math.hypot(k,e))
        xx=[c,c+a,c+k,c+a+k]; yy=[f,f+j,f+e,f+j+e]
        real=[min(xx),min(yy),max(xx),max(yy)]
        require(all(math.isclose(i,v,abs_tol=1e-7,rel_tol=1e-12) for i,v in zip(real,b)),
                '仿射变换和范围不一致 / World transform does not match the bounds')
    return dict(bounds=b,alpha=alpha,world=m,watermark=watermark,unit=unit)


def archive(bg):
    require(isinstance(bg,dict))
    src=bg.get('src')
    require(type(src) is str and len(src)<2*LIMIT and ',' in src)
    prefix,s=src.split(',',1)
    require(prefix.lower() in ('data:image/png;base64','data:image/jpeg;base64','data:image/jpg;base64','data:image/bmp;base64'))
    packed=pixels(base64.b64decode(s,validate=True))
    raw=base64.b64decode(packed.pop('src')[len(PREFIX):])
    meta=dict(schema=SCHEMA,sha256=hashlib.sha256(raw).hexdigest(),**packed,**placement(bg))
    buf=BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_STORED) as z:
        z.writestr('Map.json',json.dumps(meta,allow_nan=False).encode('ascii'))
        z.writestr('Backdrop.png',raw)
    return buf.getvalue()


def unpack(data):
    require(len(data)<=LIMIT+64*1024)
    with zipfile.ZipFile(BytesIO(data)) as z:
        require(sorted(z.namelist())==['Backdrop.png','Map.json'])
        require(z.getinfo('Map.json').file_size<=8192 and z.getinfo('Backdrop.png').file_size<=LIMIT)
        meta=json.loads(z.read('Map.json').decode('utf8'))
        raw=z.read('Backdrop.png')
    require(isinstance(meta,dict) and meta.get('schema')==SCHEMA)
    require(hashlib.sha256(raw).hexdigest()==meta.get('sha256'))
    pic=pixels(raw)
    require(all(pic[k]==meta.get(k) for k in ('px','py')))
    return dict(**pic,**placement(meta))


def dispatch(app,a):
    op=a['op']
    if op=='save':
        data=archive(a['map'])
        path=app._ask('flmap','Flowline','Backdrop.flmap')
        if not path:return
        path=local(path)
        require(path.suffix.lower()=='.flmap' and not path.exists(),'请使用新文件名 / Choose a new .flmap filename')
        with path.open('xb') as f:f.write(data)
        return dict(name=path.name,sha256=hashlib.sha256(data).hexdigest())
    if op=='open':
        path=app._ask('flmap','Flowline')
        if not path:return
        path=local(path)
        require(path.suffix.lower()=='.flmap' and path.stat().st_size<=LIMIT+64*1024)
        return unpack(path.read_bytes())
    if op=='image':
        import webview
        parent=app._model.parent if getattr(app,'_model',None) else None
        sel=app._window.create_file_dialog(webview.FileDialog.OPEN,
                    file_types=('Images (*.png;*.jpg;*.jpeg;*.bmp;*.wmf;*.emf)',),
                    directory=str(parent) if parent else '')
        if not sel:return
        path=local(sel[0])
        # Only a known sibling can safely be written as a relative INP reference.
        rel=bool(parent and path.parent==parent)
        return dict(**selected_image(path),token=path.name if rel else str(path),relative=rel)
    raise ValueError('底图操作无效 / Unknown backdrop operation')


# Metafiles are accepted only after an explicit open dialog, never from a
# model path or archive. The in-memory and saved backdrop is a plain PNG.
def selected_image(path):
    path=local(path)
    ext=path.suffix.lower()
    require(ext in ('.png','.jpg','.jpeg','.bmp','.wmf','.emf') and 0<path.stat().st_size<=LIMIT)
    raw=path.read_bytes()
    if ext not in ('.wmf','.emf'):
        return pixels(raw)
    kind='EMF' if ext=='.emf' else 'WMF'
    if ext=='.emf':
        require(raw[:4]==b'\x01\0\0\0' and raw[40:44]==b' EMF' and int.from_bytes(raw[48:52],'little')==len(raw))
    else:
        require(raw.startswith(b'\xd7\xcd\xc6\x9a') or raw[:4] in (b'\x01\0\x09\0',b'\x02\0\x09\0'))
    import clr
    clr.AddReference('System.Drawing')
    from System import Array,Byte
    from System.IO import MemoryStream
    from System.Drawing import Bitmap,Graphics,Rectangle
    from System.Drawing.Imaging import Metafile,ImageFormat
    stream=MemoryStream(Array[Byte](raw))
    out=MemoryStream()
    meta=bmp=g=None
    try:
        meta=Metafile(stream)
        w,h=int(meta.Width),int(meta.Height)
        require(0<w<=24000 and 0<h<=24000 and w*h<=MAX_PIXELS,'矢量底图范围无效或过大 / Invalid or oversized metafile bounds')
        bmp=Bitmap(w,h)
        bmp.SetResolution(meta.HorizontalResolution,meta.VerticalResolution)
        g=Graphics.FromImage(bmp)
        g.DrawImage(meta,Rectangle(0,0,w,h))
        g.Dispose()
        g=None
        bmp.Save(out,ImageFormat.Png)
        require(out.Length<=LIMIT)
        data=bytes(out.ToArray())
        # Legacy GDI can store a large physical frame but draw on a
        # smaller opaque canvas anchored to the top left. Ignore that
        # invisible padding only if all remaining pixels are fully opaque.
        with Image.open(BytesIO(data)) as rendered:
            if 'A' in rendered.getbands():
                alpha=rendered.getchannel('A')
                box=alpha.getbbox()
                if box and box[:2]==(0,0) and box[2]<w and box[3]<h and alpha.crop(box).getextrema()==(255,255):
                    target=BytesIO()
                    rendered.crop(box).save(target,'PNG')
                    data=target.getvalue()
        return pixels(data)
    except ValueError:
        raise
    except Exception as ex:
        raise ValueError('无法读取矢量底图 / Cannot decode '+kind) from ex
    finally:
        for obj in (g,bmp,meta,out,stream):
            if obj is not None:obj.Dispose()
