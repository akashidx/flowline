"""Flowline's 3D plate export. Runtime dependencies: Pillow and the standard library.

from_plates(tmp, summary, lettering, outdir, *, ground=None, keep_layers=True)
from_psd(psd, outdir, ground=None, *, keep_layers=True)
Only the narrow RGB/8 PSD v1 subset emitted by Flowline is supported.
"""
from pathlib import Path
import json
import struct
import math
from PIL import Image, ImageChops

KEYS=("00","01","02","03","04","05","05b","05c","06","07")
FILES={"00":"paper","01":"ground","02":"runoff","03":"contours","04":"network",
       "05":"gardens","05b":"section","05c":"planting","06":"badges","07":"type"}
W,H=2000,1310
ERR="Expected an RGB/8 layered Flowline 3D PSD"


def _code(name):
    token=name.strip().split(" ",1)[0]
    if token not in KEYS:
        raise ValueError("Unknown design plate: "+name)
    return token


def _read(f,n):
    if n<0 or n>512_000_000:
        raise ValueError(ERR)
    block=f.read(n)
    if len(block)!=n:
        raise ValueError("Truncated layer data")
    return block


def _unpack(f,fmt):
    return struct.unpack(">"+fmt,_read(f,struct.calcsize(">"+fmt)))


def _psd_info(path):
    """Read layer names, pixel coordinates and point-text anchors from our PSD writer."""
    size=path.stat().st_size
    records=[]
    with path.open("rb") as f:
        magic,version,channels,h,w,depth,mode=_unpack(f,"4sH6xHIIHH")
        if ((magic,version,depth,mode)!=(b"8BPS",1,8,3) or channels not in (3,4)
                or not 640<=w<=7680 or abs(h-.655*w)>1):
            raise ValueError(ERR)
        for _ in range(2):
            f.seek(_unpack(f,"I")[0],1)
        outer,info,count=_unpack(f,"IIh")
        end=f.tell()-2+info
        if not 1<=abs(count)<=2048 or outer<info or end>size:
            raise ValueError(ERR)
        for _ in range(abs(count)):
            y,x,b,r,n=_unpack(f,"iiiiH")
            if not (0<=x<=r<=w and 0<=y<=b<=h and n==4):
                raise ValueError(ERR)
            channels=[_unpack(f,"hI") for _ in range(n)]
            signature,blend,opacity,clip,flags,extra=_unpack(f,"4s4sBBBxI")
            if (signature!=b"8BIM" or blend not in (b"norm",b"pass") or opacity!=255
                    or clip or flags&2 or extra>8_000_000 or extra<12):
                raise ValueError(ERR)
            raw=_read(f,extra)
            if not raw.startswith(bytes(8)):
                raise ValueError("Masked PSD layers unsupported")
            at=8
            name=raw[9:9+raw[8]].decode("ascii","replace")
            at+=(raw[8]+4)//4*4
            text=None
            anchor=None
            while at+12<=len(raw):
                sig,code,length=struct.unpack_from(">4s4sI",raw,at)
                at+=12
                if sig!=b"8BIM" or at+length>len(raw):
                    raise ValueError(ERR)
                data=raw[at:at+length]
                if code==b"luni":
                    count_chars=struct.unpack_from(">I",data)[0]
                    name=data[4:4+2*count_chars].decode("utf-16-be")
                elif code==b"TySh":
                    *_,tx,ty=struct.unpack_from(">H6d",data)
                    anchor=[tx,ty]
                    i=data.find(b"Txt TEXT")
                    if i>=0:
                        length16=struct.unpack_from(">I",data,i+8)[0]
                        text=data[i+12:i+12+2*length16].decode("utf-16-be").rstrip("\0")
                at+=length+(length%2)
            records.append(dict(name=name,box=(x,y,r,b),channels=channels,text=text,anchor=anchor))
        for rec in records:
            rec["offset"]=f.tell()
            f.seek(sum(x[1] for x in rec["channels"]),1)
        if not 0<=end-f.tell()<=4:
            raise ValueError(ERR)
    return (w,h),records


def _decode(f,record):
    x,y,r,b=record["box"]
    w,h=r-x,b-y
    f.seek(record["offset"])
    channels={}
    for k,n in record["channels"]:
        if n>2*w*h+4*h+2:
            raise ValueError(ERR)
        kind=_unpack(f,"H")[0]
        if kind==1:
            sizes=_unpack(f,str(h)+"H")
            if sum(sizes)!=n-2-2*h:
                raise ValueError(ERR)
            channel=Image.frombytes("L",(w,h),_read(f,sum(sizes)),"packbits","L")
        elif kind==0 and n==w*h+2:
            channel=Image.frombytes("L",(w,h),_read(f,w*h))
        else:
            raise ValueError(ERR)
        channels[k]=channel
    return Image.merge("RGBA",tuple(channels[k] for k in (0,1,2,-1)))


def _psd_layers(path,size,records,labels,check):
    merged=Image.new("RGBA",size)
    with path.open("rb") as f:
        text=None
        for rec in records:
            x,y,r,b=rec["box"]
            if not (r-x and b-y):
                continue
            im=_decode(f,rec)
            if rec["anchor"] is not None:
                if text is None:
                    text=Image.new("RGBA",size)
                text.alpha_composite(im,(x,y))
                labels.append(dict(text=rec["text"] or rec["name"],box=[x,y,r,b],
                                   x=rec["anchor"][0],y=rec["anchor"][1],basis="PSD baseline"))
            else:
                code=_code(rec["name"])
                merged.alpha_composite(im,(x,y))
                if im.size!=size:
                    full=Image.new("RGBA",size)
                    full.paste(im,(x,y))
                    im=full
                yield code,im
        if text is not None:
            merged.alpha_composite(text)
            yield "07",text
    with Image.open(path) as flat:
        diff=ImageChops.difference(flat.convert("RGB"),merged.convert("RGB"))
    check["mergedMaxError"]=max(max(v) for v in diff.getextrema())
    check["mergedExact"]=diff.getbbox() is None
    if not check["mergedExact"]:
        raise ValueError("Extracted layers differ from the saved composite")


def _camera_labels(lettering,size):
    for x,y,body,fontsize,bold,align,colour in lettering:
        yield dict(text=body,x=x*size[0]/W,y=y*size[1]/H,size=fontsize*size[0]/W,
                   align=align,bold=bold,colour=colour,basis="design baseline")


def _labels(summary,lettering,size):
    if not summary.get("camera_labels"):
        return list(_camera_labels(lettering,size))
    items=[]
    for label in summary["camera_labels"]:
        x,y,r,b=label["box"]
        box=[math.floor(x*size[0]/W),math.floor(y*size[1]/H),
             math.ceil(r*size[0]/W),math.ceil(b*size[1]/H)]
        items.append(dict(text=label["text"],box=box,x=label["x"]*size[0]/W,
                          y=label["y"]*size[1]/H,basis="camera text origin"))
    return items


def _feather(mask,scale):
    # A shadow catcher can introduce scattered low-alpha pixels at the
    # canvas edge. Keep the full opaque silhouette and contact shadows,
    # then feather only the faint penumbra outside its bounding box.
    core=mask.point([0]*64+[255]*192).getbbox()
    if core is None:
        return mask
    margin=max(4,round(38*scale))
    def ramp(n,start,stop):
        a=max(0,start-margin)
        b=min(n-1,stop+margin)
        values=bytearray(n)
        for i in range(a,b+1):
            t=max(0,min(1,(i-a)/max(1,start-a),(b-i)/max(1,b-stop)))
            values[i]=round(255*t*t*(3-2*t))
        return bytes(values)
    w,h=mask.size
    for side,limits in (((w,1),(core[0],core[2])),((1,h),(core[1],core[3]))):
        strip=Image.frombytes("L",side,ramp(max(side),*limits))
        mask=ImageChops.multiply(mask,strip.resize((w,h),Image.Resampling.NEAREST))
    return mask


def _png(path):
    with Image.open(path) as im:
        if im.format!="PNG":
            raise ValueError("Expected PNG passes")
        return im.convert("RGBA")


def _save(im,path):
    with path.open("xb") as out:
        im.save(out,format="PNG",compress_level=4,dpi=(300,300))


def _render(size,stream,labels,outdir,ground,keep_layers,check):
    w,h=size
    if not 640<=w<=7680 or abs(.655*w-h)>1:
        raise ValueError("Unexpected camera dimensions")
    out=Path(outdir)
    out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        raise FileExistsError("Choose an empty asset folder")
    if keep_layers:
        (out/"layers").mkdir()
    manifest={"format":"Flowline-Axon/1","canvas":[w,h],"camera":[W,H],"assets":{},
              "labels":labels,"layers":{},"quality":check}
    model=Image.new("RGBA",size)
    detail=None
    annotations=Image.new("RGBA",size)
    sections=False
    seen=set()
    for code,im in stream:
        if code in seen or im.size!=size or im.mode!="RGBA":
            raise ValueError("Duplicate or incompatible pass: "+code)
        seen.add(code)
        if code=="00":
            continue
        if code=="01":
            if ground is not None:
                im=_png(ground)
                if im.size!=size:
                    raise ValueError("Transparent base must match the camera dimensions")
            if im.getchannel("A").getextrema()[0]==255:
                raise ValueError("Opaque paper in layer 01. Supply the matching transparent base with floor shadow catcher.")
        record=dict(name=FILES[code],box=im.getchannel("A").getbbox())
        manifest["layers"][code]=record
        if keep_layers:
            file=f"layers/{code}-{FILES[code]}.png"
            record["file"]=file
            _save(im,out/file)
        if code in ("06","07"):
            annotations.alpha_composite(im)
        elif code=="05b":
            sections=True
            detail=im.copy()
        else:
            # The same planting render has trees above both the site and
            # the section. The section must receive its share before cropping.
            if code=="05c" and detail is not None:
                detail.alpha_composite(im)
            model.alpha_composite(im)
    if not {"01","06","07"}<=seen:
        raise ValueError("Missing ground, annotation plates or type")
    manifest["hasDetail"]=sections
    def bounds(box):
        x,y,r,b=box
        return round(x*w/W),round(y*h/H),round(r*w/W),round(b*h/H)
    def piece(key,im,box=None,pad=8):
        if box is None:
            mask=im.getchannel("A")
            box=mask.getbbox()
            if not box:return None
            p=max(3,round(pad*w/W))
            box=(box[0]-p,box[1]-p,box[2]+p,box[3]+p)
        cropped=im.crop(box)
        file=key+".png"
        _save(cropped,out/file)
        entry={"file":file,"box":list(box),"size":list(cropped.size)}
        manifest["assets"][key]=entry
        return box
    def mask_region(im,rect,shadow=False):
        crop=im.crop(rect)
        if shadow:
            # Cycles can leave one- to three-level residual alpha across the
            # receiver. Keep lossless raw layers and clean only the cutouts.
            a=crop.getchannel("A")
            low=a.point([round(v*max(0,min(1,(v-3)/13))) for v in range(256)])
            crop.putalpha(_feather(low,w/W))
        canvas=Image.new("RGBA",size)
        canvas.paste(crop,rect[:2])
        return canvas
    def panel(key,visual,area,ink_area=None):
        rect=bounds(area)
        art=mask_region(visual,rect,True)
        ink=mask_region(annotations,bounds(ink_area) if ink_area else rect)
        combined=Image.alpha_composite(art,ink)
        box=piece(key,combined,pad=16)
        if not box:raise ValueError("Empty "+key)
        piece(key+"-clean",art,pad=16)
        piece(key+"-labels",ink,box)
        piece(key+"-base",art,box)
        # The separated layers share the exact crop origin with the composite.
        for item in labels:
            if box[0]<=item["x"]<box[2] and box[1]<=item["y"]<box[3]:
                item["asset"]=key
    panel("main",model,(0,166,1450 if sections else 2000,1156))
    if sections:
        panel("detail",detail,(1457,176,2000,1156))
    for key,rect in (("legend",(0,1179,2000,1310)),("heading",(0,0,2000,166)),
                     ("orientation",(1850,30,1980,160)),("legend-scale",(0,1179,600,1310)),
                     ("legend-network",(620,1179,1100,1310)),("legend-time",(1100,1179,2000,1310))):
        piece(key,mask_region(annotations,bounds(rect)),pad=5)
    for item in labels:
        if "asset" not in item:
            item["asset"]="heading" if item["y"]<166*h/H else "legend"
        box=manifest["assets"][item["asset"]]["box"]
        item["relative"]=[item["x"]-box[0],item["y"]-box[1]]
        if "box" in item:
            item["relativeBox"]=[pos-box[i%2] for i,pos in enumerate(item["box"])]
    manifest["scaleText"]=[i["text"] for i in labels if i["asset"]=="legend" and i["x"]<.30*w]
    manifest["labelsCount"]=len(labels)
    manifest["quality"].update(retainedLayers=len(seen),residualAlphaCutoff=3,
                              shadowFeather=True,paddingPx=max(3,round(16*w/W)))
    if "site_positions" in manifest["quality"]:
        manifest["site_positions"]=manifest["quality"].pop("site_positions")
    with (out/"anchors.json").open("x",encoding="utf8") as f:
        json.dump(manifest,f,ensure_ascii=False,indent=2)
    return manifest


def from_psd(psd,outdir,ground=None,*,keep_layers=True):
    """Extract and verify the saved RGB/8 layers. Legacy paper needs a transparent base."""
    path=Path(psd)
    size,records=_psd_info(path)
    labels=[]
    check=dict(source="psd",records=len(records))
    stream=_psd_layers(path,size,records,labels,check)
    return _render(size,stream,labels,outdir,ground,keep_layers,check)


def add_psd_paper(tmp,summary,style="landscape"):
    """Supply the native PSD writer's required opaque paper, leaving 01 transparent."""
    folder=Path(tmp)
    records=summary["layers"]
    if any(_code(item["name"])=="00" for item in records):
        return
    first=next(item for item in records if _code(item["name"])=="01")
    with Image.open(folder/first["file"]) as im:
        if im.mode!="RGBA" or im.getchannel("A").getextrema()[0]==255:
            raise ValueError("01 must have been rendered over the shadow catcher")
        paper=Image.new("RGBA",im.size,"#F5F2E6" if style=="landscape" else "#F3F6F6")
    _save(paper,folder/"plate-0.png")
    records.insert(0,dict(name="00  Paper",file="plate-0.png"))


def _native_ink(psd,size):
    """Use the native type caches if Photoshop's type renderer replaced the Blender pass."""
    shape,records=_psd_info(psd)
    if shape!=size:raise ValueError("The type sheet does not match these passes")
    text=Image.new("RGBA",size)
    labels=[]
    with Path(psd).open("rb") as f:
        for rec in records:
            if not rec["anchor"]:continue
            x,y,r,b=rec["box"]
            text.alpha_composite(_decode(f,rec),(x,y))
            labels.append(dict(text=rec["text"] or rec["name"],box=[x,y,r,b],
                               x=rec["anchor"][0],y=rec["anchor"][1],basis="PSD baseline"))
    if not labels:raise ValueError("No native text layer records")
    return text,labels


def from_plates(tmp,summary,lettering,outdir,*,ground=None,keep_layers=True,native_psd=None):
    """Consume the exact Blender plate PNGs already produced by design3.convert."""
    folder=Path(tmp)
    records=summary["layers"]
    if not records:raise ValueError("Enable 3D layer export")
    def path(item):
        p=folder/item["file"]
        if p.resolve().parent!=folder.resolve():
            raise ValueError("Invalid plate path")
        return p
    with Image.open(path(records[0])) as im:
        size=im.size
    if ground is None and summary.get("transparent_ground"):
        ground=path({"file":summary["transparent_ground"]})
    labels=_labels(summary,lettering,size)
    ink=None
    if native_psd:
        ink,labels=_native_ink(Path(native_psd),size)
    def stream():
        for item in records:
            code=_code(item["name"])
            if code=="00": continue
            yield code,ink if code=="07" and ink is not None else _png(path(item))
    return _render(size,stream(),labels,outdir,ground,keep_layers,
                   dict(source="plates",typeSource="native" if native_psd else "blender",
                        **({"site_positions":summary["site_positions"]} if summary.get("site_positions") else {})))

