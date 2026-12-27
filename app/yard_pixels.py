"""A two-layer Photoshop exercise. Only the measured alpha rectangle is returned.

A separate RGB base checksum protects accidental edits. It is not a signature of
authorship or proof that this model is suitable for a particular site.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import hashlib,math,os,random,re,struct,zlib
from PIL import Image,ImageDraw,ImageFont
import native_psd as native
import psd_mask

SIZE=(2480,1754)
DPI=150
PPM=64
LEFT,TOP=125,242
RIGHT,BOTTOM=LEFT+25*PPM,TOP+20*PPM
PAVED=LEFT+5*PPM
AREAS=(10,20,40,60,80)
MASK='SWMM_YARD'
OUTPUT='Yard-Edit.psd'
VERSION='YARD_BASE_V1'
MODE='请选择本课 Yard-Edit.psd 的 RGB 8 位分层副本 / Choose a layered RGB 8-bit copy of Yard-Edit.psd'
PAPER='请保留原始底图、画布方向、尺寸和 150 dpi / Keep the original base, orientation, canvas size and 150 dpi'
LAYERS='仅保留原底图和顶层 SWMM_YARD，请勿复制、合并或改名 / Keep only the base and SWMM_YARD on top. No duplicates, merges or renaming'
FORM='只保留一个水平或竖直边的实心矩形，请勿旋转、添加孔洞或分片 / Keep one solid axis-aligned rectangle without rotation, holes or separate pieces'
WIDTH='花园宽度须为 64、128、256、384 或 512 px / Use a width of 64, 128, 256, 384 or 512 px'
HEIGHT='请保留南北高度 640 px，变换时关闭宽高联动 / Keep the height at 640 px. Unlink width and height before transforming'
BOUND='花园不能进入西侧绿地或超出铺装边界 / Keep the entire garden inside the paved area, clear of the west planting'
INK='#203f43';TEAL='#0d746a';DARK='#07524f';SLATE='#446462';MID='#60766d'
ORANGE='#b55327';AMBER='#d97540';CREAM='#fbfaf5';PAVE='#e8e2d5';LIGHT='#dae2d7';WHITE='#ffffff'

def _check(ok,msg):
    if not ok:raise ValueError(msg)

def _geometry(data):
    _check(isinstance(data,dict),MODE)
    a,x,y=data.get('area'),data.get('x',6),data.get('y',2)
    _check(type(a)in (float,int)and a in AREAS,WIDTH)
    _check(type(x)in (float,int) and type(y)in (float,int) and 5<=x<=25-a/10 and 0<=y<=10,BOUND)
    return int(a),round(float(x)*PPM),round(float(y)*PPM)

@lru_cache(maxsize=60)
def _font(en,size,bold):
    name=(('segoeuib.ttf'if bold else'segoeui.ttf')if en else('msyhbd.ttc'if bold else'msyh.ttc'))
    return ImageFont.truetype(str(native.FONTS/name),size)

def _tree(draw,x,y,r,seed):
    rnd=random.Random(seed)
    def circle(px,py,rad,fill):
        draw.ellipse((px-rad,py-rad,px+rad,py+rad),fill)
    def point(angle,rad):
        return (x+math.cos(angle)*rad,y+math.sin(angle)*rad)
    def cluster(px,py,rad,c):
        coords=[]
        for i in range(17):
            a=math.tau*i/17;u=rnd.uniform(.85,1.13)*rad
            coords.append((px+u*math.cos(a),py+u*math.sin(a)))
        draw.polygon(coords,c)
    circle(x+r*.08,y+r*.17,r*1.03,'#84a485')
    cluster(x,y,r*.97,'#3f715c')
    for j in range(9):
        a=j*math.tau/9+seed
        px,py=point(a,rnd.uniform(.47,.61)*r)
        c=['#8aaf73','#7fa478','#65956b','#537e5b','#629061','#538267','#719b61','#7aa467','#96b975'][j]
        cluster(px,py,r*.46,c)
    for j in range(34):
        a=rnd.random()*math.tau
        px,py=point(a,rnd.uniform(.08,.81)*r)
        circle(px,py,rnd.uniform(.045,.13)*r,rnd.choice(('#638c62','#81a76d','#8cb07a','#adc27a','#80a367')))
    for j in range(6):
        a=j*math.tau/6+seed
        tip=point(a,.72*r);knee=point(a+.21,.44*r)
        draw.line([(x,y),knee,tip],fill='#3e6a54',width=max(1,r//35))
        draw.line([knee,point(a+.45,.61*r)],fill='#456f54',width=1)
    circle(x,y,r*.065,'#f6f5db')

def _map(draw):
    draw.rectangle((LEFT,TOP,RIGHT-1,BOTTOM-1),PAVE)
    draw.rectangle((LEFT,TOP,PAVED-1,BOTTOM-1),'#b4cba2')
    for x in range(5,25):
        for j in range(20):
            sx=LEFT+PPM*x;sy=TOP+PPM*j
            if (x+2*j)%4==0:draw.rectangle((sx,sy,sx+PPM-1,sy+PPM-1),'#ece7db')
    for x in range(26):
        px=LEFT+PPM*x
        draw.line((px,TOP,px,BOTTOM),fill=('#b9b5a5'if x%5==0 else'#d5cebc')if x>5 else'#91b18e',width=2 if x%5==0 else 1)
    for j in range(21):
        py=TOP+PPM*j
        draw.line((LEFT,py,PAVED,py),'#92b190',width=2 if j%5==0 else 1)
        draw.line((PAVED,py,RIGHT,py),'#b9b5a5'if j%5==0 else'#d5cebc',width=2 if j%5==0 else 1)
    for i,(x,y,r)in enumerate([(2.2,2.3,1.49),(3.45,5.1,.94),(1.82,8.1,1.54),
                                (3.1,11.8,1.55),(1.52,15.3,.97),(2.92,17.75,1.58)]):
        _tree(draw,round(LEFT+x*PPM),round(BOTTOM-y*PPM),round(r*PPM),39+i)
    for i in range(21):
        x=LEFT+25 if i%2 else PAVED-25;y=TOP+33+60*i
        draw.ellipse((x-14,y-14,x+14,y+14),'#6a976a')
        draw.ellipse((x-11,y-11,x+5,y+5),'#b0c67e')
    draw.rectangle((LEFT,TOP,RIGHT,BOTTOM),outline='#777f6d',width=3)
    draw.line((PAVED,TOP,PAVED,BOTTOM),'#68896c',width=3)

def _template(en):
    canvas=Image.new('RGBA',SIZE,CREAM)
    dr=ImageDraw.Draw(canvas)
    def t(x,y,v,size=30,c=INK,bold=False,anchor='lm',limit=0):
        font=_font(en,size,bold)
        while limit and font.getlength(v)>limit and size>=19:
            size-=1;font=_font(en,size,bold)
        bounds=dr.textbbox((x,y),v,font=font,anchor=anchor)
        _check(min(bounds)>=0 and bounds[2]<SIZE[0] and bounds[3]<SIZE[1] and
               (not limit or bounds[2]-bounds[0]<limit+4),'底图字体排版失败 / Base lettering overflow')
        dr.text((x,y),v,font=font,anchor=anchor,fill=c)
    def L(zh,us):return us if en else zh
    def line(x,y,w,color=LIGHT,weight=2):dr.line((x,y,x+w,y),fill=color,width=weight)
    # Top register. Typography is baked into the protected base, never the editable mask.
    dr.rectangle((0,0,2480,14),DARK)
    t(90,70,L('FLOWLINE    /    雨水花园 · 改绘练习','FLOWLINE    /    RAIN GARDEN WORKSHOP'),27,TEAL,True)
    t(86,142,L('给雨水花园换个位置','Move the rain garden'),64,INK,True,limit=1095)
    t(1200,93,L('院子  500 m²','Courtyard  500 m²'),32,INK,True)
    t(1200,150,L('25 × 20 m     /     向南坡降 1%','25 × 20 m     /     1% slope south'),27,SLATE,limit=464)
    dr.polygon([(1713,77),(1689,162),(1713,146)],fill=DARK)
    dr.polygon([(1713,77),(1737,162),(1713,146)],fill=AMBER)
    t(1713,51,'N',24,INK,True,'mm')
    _map(dr)
    for i in range(0,26,5):
        x=LEFT+i*PPM
        dr.line((x,TOP-10,x,TOP),INK,2)
        t(x,TOP-31,str(i),23,SLATE,True,'mm')
        t(x,BOTTOM+29,str(i),23,SLATE,True,'mm')
    for i in range(0,21,5):
        y=BOTTOM-i*PPM
        t(LEFT-25,y,str(i),23,SLATE,True,'rm')
        dr.line((LEFT-12,y,LEFT,y),INK,2)
    t(54,TOP+3,'Y',24,TEAL,True,'rm')
    t(RIGHT+33,BOTTOM+29,'X',24,TEAL,True,'mm')
    dr.ellipse((LEFT-7,BOTTOM-7,LEFT+7,BOTTOM+7),fill=ORANGE)
    xout=LEFT+int(12.5*PPM)
    dr.polygon([(xout-12,BOTTOM+8),(xout+12,BOTTOM+8),(xout,BOTTOM+26)],fill=ORANGE)
    t(xout,BOTTOM+51,L('向南排水','South outlet'),23,ORANGE,True,'mm')
    dr.line((1792,65,1792,1655),fill='#c5d2c7',width=2)
    t(1852,84,L('如何改绘','How to edit'),45,INK,True)
    t(1853,153,L('只编辑顶部像素层','Edit only the top pixel layer'),28,SLATE,limit=525)
    dr.rounded_rectangle((1853,197,2391,288),radius=13,fill=DARK)
    dr.rectangle((1884,221,1916,262),fill='#4ca594',outline='#f5b77f',width=3)
    t(1945,241,MASK,35,WHITE,True)
    def step(y,n,zh,us,rows):
        dr.ellipse((1852,y-23,1898,y+23),fill=TEAL)
        t(1875,y,str(n),25,WHITE,True,'mm')
        t(1919,y,L(zh,us),32,INK,True,limit=470)
        for j,pair in enumerate(rows):t(1853,y+62+j*44,L(*pair),27,SLATE,limit=530)
    step(367,1,'先另存，再移动','Save a copy, then move',[
        ('按 V 移动整个矩形，放入浅色铺装内。','Use V to move onto the light paving.'),
        ('不能越过左侧绿地。','Stay clear of the west planting.')])
    line(1853,523,535)
    step(588,2,'只改宽度','Change the width only',[
        ('按 Ctrl+T，取消宽高联动。','Press Ctrl+T. Unlink W and H.'),
        ('高度固定为 640 px，宽度按下表填写。','Keep H at 640 px. Choose W below.')])
    dr.rounded_rectangle((1853,755,2391,1076),radius=13,fill='#eef2e9')
    t(1882,791,L('宽度 W','Width W'),23,TEAL,True)
    t(2356,791,L('花园占地','Garden area'),23,TEAL,True,'rm')
    for j,area in enumerate(AREAS):
        w=area//10;y=851+48*j
        t(1882,y,str(w*PPM)+' px',27,INK,True)
        dr.rounded_rectangle((2022,y-6,2022+w*18,y+6),radius=4,fill='#499184')
        t(2356,y,f'{area} m²',27,INK,True,'rm')
    step(1145,3,'保存并回读','Save and read back',[
        ('按 Enter 确认，保留分层 PSD。','Press Enter. Save as a layered PSD.'),
        ('回到院子练习读取另存的文件。','Load your copy in the yard lesson.')])
    line(1853,1309,535)
    t(1853,1377,L('保留原画布和底图','Keep the base and canvas'),30,ORANGE,True,limit=530)
    for j,v in enumerate([
        ('不要复制、旋转、裁切或合并图层。','No copies, rotation, cropping or merging.'),
        ('保持矩形实心、可见，不透明度 100%。','Keep one solid shape at 100% opacity.'),
        ('不要添加蒙版或图层效果。','No masks or layer effects.'),
        ('RGB 8 位    /    150 dpi','RGB 8-bit    /    150 dpi')]):
        t(1853,1445+47*j,L(*v),26,SLATE,limit=533)
    for x,color,zh,us in [(125,'#a3bc90','保留绿地','Existing planting'),(463,PAVE,'铺装','Paving'),(733,'#238e83','雨水花园','Rain garden')]:
        dr.rounded_rectangle((x,1622,x+34,1655),4,fill=color,outline='#96a58e')
        t(x+49,1638,L(zh,us),26,INK,True)
    t(1719,1638,L('每格 1 m    /    64 px 对应 1 m','1 m grid    /    64 px per metre'),27,TEAL,True,'rm')
    line(90,1689,2300)
    t(92,1723,L('坐标原点在院子西南角。回读使用矩形的水平投影。','Coordinates start at the south-west corner. The rectangle defines the plan footprint.'),23,MID)
    t(2391,1723,'YARD    /    EDIT    01',22,MID,True,'rm')
    return canvas

def _garden(width):
    # The entire rectangle is opaque. All decorative strokes use the same coverage.
    img=Image.new('RGBA',(width,PPM*10),'#19877c')
    dr=ImageDraw.Draw(img)
    for j in range(10):
        for i in range(width//PPM):
            x,y=32+i*PPM,32+j*PPM
            if (i+j)%2:dr.rectangle((x-32,y-32,x+31,y+31),'#1e8e82')
            for k in range(6):
                a=math.tau*k/6+j*.43+i*.29
                u,v=math.cos(a),math.sin(a)
                dr.polygon([(x+3*u,y+3*v),(x+11*u+4*v,y+11*v-4*u),
                    (x+21*u,y+21*v),(x+11*u-4*v,y+11*v+4*u)],
                    fill='#5eb192'if k%2 else'#44a38e')
            dr.ellipse((x-2,y-2,x+2,y+2),'#a8d1a1')
    dr.rectangle((0,0,width-1,PPM*10-1),outline='#bc5a29',width=4)
    dr.rectangle((4,4,width-5,PPM*10-5),outline='#fff5da',width=2)
    return img

def _signature(base):
    return hashlib.sha256(base.convert('RGB').tobytes()).hexdigest()

def _name(en,base):
    return VERSION+('_EN_'if en else'_ZH_')+_signature(base)

@lru_cache(maxsize=1)
def _grid_fingerprint():
    # No font matching. The geometry is deterministic and identical in both language editions.
    img=Image.new('RGB',SIZE,CREAM)
    _map(ImageDraw.Draw(img))
    return _signature(img.crop((LEFT+10,TOP+10,RIGHT-10,BOTTOM-10)))

def _layers(data,en):
    a,px,py=_geometry(data)
    paper=_template(en)
    garden=_garden(a//10*PPM)
    pos=(LEFT+px,BOTTOM-py-10*PPM)
    base=native._Layer(_name(en,paper),paper,tags=native._tag(b'lspf',struct.pack('>I',0x80000000)))
    edit=native._Layer(MASK,garden,pos)
    merged=paper.copy();merged.alpha_composite(garden,pos)
    return [base,edit],merged

def _check_exif(raw):
    if raw.startswith(b'Exif\0\0'):raw=raw[6:]
    _check(raw[:2]in (b'II',b'MM'),PAPER)
    order='<'if raw[:2]==b'II'else'>'
    magic,index=struct.unpack_from(order+'HI',raw,2)
    _check(magic==42 and index>=8,PAPER)
    n=struct.unpack_from(order+'H',raw,index)[0]
    _check(index+2+n*12<=len(raw),PAPER)
    for i in range(n):
        tag,kind,count,orientation=struct.unpack_from(order+'HHIH',raw,index+2+12*i)
        if tag==274:_check(kind==3 and count==1 and orientation==1,PAPER)

class _Reader(psd_mask.Reader):
    """Keep the shared decoder's bounds. Also check orientation and reject alternate layer tables."""
    def resources(self):
        pos=self.fp.tell()
        dpi=super().resources()
        after=self.fp.tell()
        self.move(pos)
        until=self.enter()
        while self.left():
            self.tick();self.skip(4)
            kind=self.num('H');n=self.num('B');self.skip(n+(n+1)%2)
            size=self.num()
            if kind in (1058,1059):_check_exif(self.read(size))
            elif kind==1060:
                xmp=self.read(size)
                for it in re.findall(rb'(?:tiff|exif):Orientation(?:>|=["\'])\s*(\d+)',xmp):
                    _check(int(it)==1,PAPER)
            else:self.skip(size)
            self.skip(size%2)
        self.leave(until)
        _check(self.fp.tell()==after and dpi==DPI,PAPER)
        outer=self.enter()
        inner=self.enter()
        _check(abs(self.num('h'))==2,LAYERS)
        self.leave(inner)
        if self.left()==1:self.skip(1)
        if self.left()>=4:
            size=self.num()
            _check(size==0,LAYERS)
            while self.left()>=12:
                self.tick()
                signature,tag,length=self.unpack('4s4sI')
                _check(signature==b'8BIM' and tag not in (b'Layr',b'Lr16',b'Lr32',b'lnkD',b'lnk2',b'lnk3',b'lnkE'),LAYERS)
                self.skip(length+(-length)%4)
        _check(self.left()<=3 and not self.read(self.left()).strip(b'\0'),LAYERS)
        self.leave(outer)
        self.move(after)
        return dpi

def _rgb(reader,rec):
    reader.move(rec.start)
    x,y,r,b=rec.box;size=(r-x,b-y)
    planes={}
    for ch,n in rec.channels.items():
        if ch==-1:reader.skip(n)
        else:planes[ch]=Image.frombytes('L',size,psd_mask._decode(reader.read(n),*size))
    return Image.merge('RGB',tuple(planes[k]for k in range(3)))

def _axis(values):
    n=len(values)
    _check(n>5 and min(values[2:-2])==255 and 0<values[0]<=values[1] and
           0<values[-1]<=values[-2],FORM)
    total=sum(values)
    center=sum((i+.5)*v for i,v in enumerate(values))/total
    return total/255,center

def _measure(layer,tile):
    from PIL import ImageChops
    bounds=tile.getbbox()
    _check(bounds,FORM)
    l,t,r,b=bounds
    x0=layer.box[0]+l;y0=layer.box[1]+t
    rect=tile.crop(bounds)
    w,h=rect.size
    _check(10*PPM<=h<=10*PPM+4,HEIGHT)
    _check(any(a//10*PPM<=w<=a//10*PPM+4 for a in AREAS),WIDTH)
    _check(PAVED<=x0 and x0+w<=RIGHT and TOP<=y0 and y0+h<=BOTTOM,BOUND)
    xline=rect.crop((0,h//2,w,h//2+1))
    yline=rect.crop((w//2,0,w//2+1,h))
    width,cx=_axis(xline.tobytes());height,cy=_axis(yline.tobytes())
    # Coverage of a single axis-aligned rectangular transform is separable.
    # Never fill holes, drop islands, sum overlapping layers or use the bounding box alone.
    horiz=xline.resize(rect.size,Image.Resampling.NEAREST)
    vert=yline.resize(rect.size,Image.Resampling.NEAREST)
    expected=ImageChops.multiply(horiz,vert)
    diff=ImageChops.difference(rect,expected)
    _check(diff.getextrema()[1]<=1 and not diff.crop((2,0,w-2,h)).getbbox()
           and not diff.crop((0,2,w,h-2)).getbbox(),FORM)
    _check(abs(height-10*PPM)<.15,HEIGHT)
    area=min(AREAS,key=lambda a:abs(a//10*PPM-width))
    _check(abs(width-area//10*PPM)<.15,WIDTH)
    x=(x0+cx-LEFT)/PPM-area/20
    y=(BOTTOM-y0-cy)/PPM-5
    _check(5<=x<=25-area/10 and 0<=y<=10,BOUND)
    return dict(area=area,x=round(x,8),y=round(y,8),width=area//10,length=10,format='psd')

def _parse(fp):
    reader=_Reader(fp)
    _check(reader.unpack('4sH6xHIIHH')==(b'8BPS',1,3,SIZE[1],SIZE[0],8,3),MODE)
    reader.move(0)
    size,dpi,records=reader.header()
    _check(size==SIZE and dpi==DPI,PAPER)
    _check(len(records)==2 and records[-1].name==MASK,LAYERS)
    base,top=records
    _check(base.box==(0,0,*SIZE) and re.fullmatch(VERSION+'_(EN|ZH)_[0-9a-f]{64}',base.name),PAPER)
    for rec in records:
        allowed={b'luni',b'lyid',b'lspf',b'lclr',b'lnsr',b'clbl',b'infx',b'knko',b'shmd',
                 b'iOpa',b'fxrp',b'trnf',b'lyvr',b'name',b'lsdk',b'lsct'}
        _check(not rec.flags&16 and rec.tags<=allowed,LAYERS)
    _check(reader.alpha(base,size).getextrema()==(255,255),PAPER)
    rgb=_rgb(reader,base)
    _check(_signature(rgb)==base.name.rsplit('_',1)[1] and _signature(
        rgb.crop((LEFT+10,TOP+10,RIGHT-10,BOTTOM-10)))==_grid_fingerprint(),PAPER)
    tile=reader.alpha(top,size)
    _rgb(reader,top)  # validate channel framing, but garden color is never an input
    return _measure(top,tile)

def read(path:Path)->dict:
    """Read a copy. Do not invoke Photoshop or execute embedded data."""
    path=Path(path)
    try:
        _check(path.suffix.lower()=='.psd'and path.is_file()and not path.is_symlink()
               and 32<path.stat().st_size<=64<<20,MODE)
        with path.open('rb')as fp:return _parse(fp)
    except (OSError,OverflowError,UnicodeError,struct.error,zlib.error)as exc:
        raise ValueError(MODE)from exc

def write(root:Path,data:dict,en:bool=False)->Path:
    """Write a new Yard-Edit.psd after reading the proposed bytes back in memory."""
    from io import BytesIO
    dest=Path(root)/OUTPUT
    _check(dest.parent.is_dir()and not os.path.lexists(dest),
           '请选择新目录，原有 PSD 不会被覆盖 / Choose a new directory. Existing PSD files will not be overwritten')
    area,px,py=_geometry(data)
    records,merged=_layers(data,en)
    buf=BytesIO()
    native._write(buf,records,merged,DPI)
    buf.seek(0)
    check=_parse(buf)
    _check((check['area'],check['x'],check['y'])==(area,px/PPM,py/PPM),MODE)
    with dest.open('xb')as fp:
        view=buf.getbuffer()
        _check(fp.write(view)==len(view),'写入 PSD 失败 / Incomplete PSD write')
    return dest
