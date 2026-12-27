"""Read-only preflight for complete bilingual Flowline A1 study folders.

work/env/Scripts/python.exe -B -X utf8 work/plan52/audit_plate.py path/to/Flowline_Study_x [another_folder ...]
Accepts each directory containing Study.json. JSON on stdout. Exit 1 on mismatch.
No exporter is imported. All measurements are taken from the finished files.
"""
from __future__ import annotations
import argparse
import base64
from collections import Counter
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops, ImageStat
import resvg_py

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'testdeps'))
from psd_tools import PSDImage
from psd_tools.constants import Resource
from pypdf import PdfReader

W,H = 1680,1188
MM = 841,594
SIZE = 4967,3508
DPI = 150
FONTS = Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'
FONT_PATHS = [str(FONTS/k) for k in ('msyh.ttc','msyhbd.ttc','segoeui.ttf','segoeuib.ttf')]
SX,SY = 841*72/25.4/W,594*72/25.4/H
INK_LABEL = '{http://www.inkscape.org/namespaces/inkscape}label'
XLINK = '{http://www.w3.org/1999/xlink}href'
LOCAL = re.compile(r'(?i)(?:[A-Z]:[\\/](?:users|documents|codex|program files|windows|temp|work)[\\/]|'
                   r'file:/{2}|[\\/]AppData[\\/]|[\\/]Users[\\/]|/home/|/private/var/|'
                   r'localhost[:/]|127\.0\.0\.1[:/]|\\\\[^\\/ ]+\\(?:users|share)\\|'
                   r'(?:craft-anything-g-swmm|return-stage-|Flowline_Edit_))')


def check(ok,message):
    if not ok:
        raise ValueError(message)


def scan(value,where,strict=True):
    if isinstance(value,bytes):
        value = value.decode('latin1').replace('\0','')
    value = str(value)
    check(not LOCAL.search(value), 'Local path or machine marker: '+where)
    if strict:
        check(not re.search(r'(?:^|[\s"=])[a-zA-Z]:[\\/]',value),'Absolute path in '+where)
        for key in ('COMPUTERNAME','USERNAME'):
            local = os.environ.get(key) or ''
            if len(local)>=3 and local.lower() not in ('admin','administrator','user','default','system','windows'):
                check(not re.search(r'(?<!\w)'+re.escape(local)+r'(?!\w)',value,re.I),
                      'Local identifier in '+where)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inspect_folder(folder):
    doc = json.loads((folder/'Study.json').read_text('utf-8-sig'))
    check(doc.get('schema')=='Flowline.study/1','Study schema')
    sheet = doc['sheet']
    name = sheet['base']
    check(name in ('Flowline-Study-ZH','Flowline-Study-EN')
          and name.endswith(doc['settings']['lang'].upper()),'Sheet language or stem')
    check(tuple(sheet['mm'])==MM and sheet['dpi']==DPI,'Paper settings in Study.json')
    expected = {name+'.'+ext for ext in ('pdf','svg','png','psd')}
    check(expected <= doc['files'].keys(),'Missing artwork hashes')
    scan(doc,'Study metadata')
    for file,h in doc['files'].items():
        check(Path(file).name==file and ':' not in file and '/' not in file and '\\' not in file,
              'Expected plain manifest filenames')
        path = folder/file
        check(not path.is_symlink() and path.is_file(),'Missing manifest entry')
        data = path.read_bytes()
        check(digest(data)==h,'SHA-256 mismatch: '+file)
        if path.suffix.lower() in ('.csv','.dxf','.json'):
            scan(data.decode('utf-8-sig'),file)
        else:
            scan(data,file,False)
    return doc,folder/name


def rgb(parts):
    return '#'+''.join(f'{round(float(value)*255):02x}' for value in parts)


def bounds(points):
    x,y = zip(*points)
    return min(x),min(y),max(x),max(y)


def geometry(tag,pts,fill='',stroke='',width=0):
    if not stroke:
        width = 0.
    return tag,fill.lower(),stroke.lower(),round(width,5),tuple(pts)


def compact(shape):
    kind,fill,stroke,_,pts=shape
    return dict(kind=kind,colour=fill or stroke,rect=[round(x,3)for x in bounds(pts)])


def read_svg(base,report):
    raw = base.with_suffix('.svg').read_text('utf8')
    check(not re.search(r'(?i)(?:<script|url\(|<!DOCTYPE|<foreignObject)',raw),
          'Active or linked SVG content')
    root = ET.fromstring(raw)
    check(root.get('width')=='841mm' and root.get('height')=='594mm'
          and root.get('viewBox')=='0 0 1680 1188' and root.get('preserveAspectRatio')=='none',
          'SVG paper or viewBox')
    groups,shapes,labels,photos = [],[],[],[]
    outside = []
    for group in root.findall('./{*}g'):
        groups.append(group.get(INK_LABEL))
        for el in group:
            kind = el.tag.split('}')[-1]
            check(el.get('transform') is None,'Unexpected transformed SVG primitive')
            get = lambda name:float(el.get(name))
            fill = el.get('fill','none')
            stroke = el.get('stroke','none')
            width = float(el.get('stroke-width','0'))
            if kind=='text':
                text = el.text or ''
                check(text and not any(q in text for q in ('�','undefined','NaN','Infinity')),
                      'Invalid SVG label')
                scan(text,'SVG text')
                labels.append(dict(text=text,x=get('x'),y=get('y'),size=get('font-size'),
                                   bold=el.get('font-weight')=='700',anchor=el.get('text-anchor'),fill=fill))
                continue
            if kind=='image':
                url=el.get(XLINK) or ''
                check(url.startswith('data:image/png;base64,'),'Linked SVG image')
                with Image.open(BytesIO(base64.b64decode(url.split(',',1)[1],validate=True))) as src:
                    scan(src.info,'Embedded image')
                    photos.append((get('x'),get('y'),get('width'),get('height'),src.size,digest(src.convert('RGB').tobytes())))
                continue
            check(el.get(XLINK) is None and el.get('href') is None,'External SVG reference')
            if kind=='rect':
                x,y=get('x'),get('y')
                pts = [(x,y),(x+get('width'),y+get('height'))]
            elif kind=='circle':
                x,y,r=get('cx'),get('cy'),get('r')
                pts = [(x-r,y-r),(x+r,y+r)]
            else:
                check(kind in ('polyline','polygon'),'Unsupported SVG shape')
                pts = [tuple(map(float,q.split(','))) for q in el.get('points').split()]
            x,y,r,b=bounds(pts)
            if min(x,y,W-r,H-b)<-.001:
                outside.append((kind,tuple(round(v,3)for v in (x,y,r,b))))
            if fill!='none' or stroke!='none':
                shapes.append(geometry(kind,pts,'' if fill=='none' else fill,'' if stroke=='none' else stroke,width))
    check(len(groups)==7 and len(photos)==2,'Expected seven layers and two local axonometric views')
    check(not outside,'Off-page artwork: '+str(outside[:3]))
    sizes=[q['size']for q in labels]
    report['svg']=dict(physical_mm=MM,labels=len(labels),min_design_size=min(sizes),
                       min_print_pt=round(min(sizes)*SY,3),placed_images=len(photos),primitives=len(shapes),
                       ellipses=sum('…' in q['text'] for q in labels))
    return raw,groups,shapes,labels,photos


def mult(m,n):
    a,b,c,d,e,f=m
    u,v,w,x,y,z=n
    return (a*u+b*w,a*v+b*x,c*u+d*w,c*v+d*x,e*u+f*w+y,e*v+f*x+z)


def point(x,y,tm):
    a,b,c,d,e,f=tm
    return ((x*a+y*c+e)/SX,H-(x*b+y*d+f)/SY)


def read_pdf(base,labels,photos,report):
    pdf=PdfReader(base.with_suffix('.pdf'))
    check(len(pdf.pages)==1 and not pdf.is_encrypted,'PDF page count or encryption')
    scan(pdf.metadata,'PDF metadata')
    page=pdf.pages[0]
    check(not page.get('/Annots') and '/OpenAction' not in pdf.trailer['/Root'],'Unexpected PDF link/action')
    check(page.rotation==0 and page.user_unit==1,'PDF rotation or user units')
    for box in (page.mediabox,page.cropbox):
        check(max(abs(float(box[i])-target)for i,target in enumerate((0.,0.,W*SX,H*SY)))<.002,
              'PDF CropBox / MediaBox dimensions')
    visible=[]
    def visit(s,*_):
        if s.strip():
            visible.append(s.strip())
    scan(page.extract_text(visitor_text=visit),'PDF text')
    check(visible==[q['text'] for q in labels],'PDF/SVG visible text or ordering')
    tm=(1.,0.,0.,1.,0.,0.)
    text_tm=tm
    stack=[]
    fill=stroke='#000000'
    width=1.
    shapes=[]
    paths=[]
    n_text=n_image=0
    curkind=None
    source=page['/Resources']
    font=None
    size=None
    max_error=0.
    max_image_error=0.
    photos_before=[]
    for args,op in page.get_contents().operations:
        if op==b'cm':
            tm=mult(tuple(map(float,args)),tm)
        elif op==b'q':
            stack.append((tm,fill,stroke,width))
        elif op==b'Q':
            tm,fill,stroke,width=stack.pop()
        elif op==b'Do':
            q=source['/XObject'][args[0]].get_object()
            check(q.get('/Subtype')=='/Image' and q.get('/ColorSpace')=='/DeviceRGB'
                  and int(q.get('/BitsPerComponent'))==8,'Unexpected PDF image')
            x,y,w,h,src_size,rgb_digest=photos[n_image]
            check((q.get('/Width'),q.get('/Height'))==src_size and digest(q.get_data())==rgb_digest,
                  'PDF/SVG image pixels differ')
            max_image_error=max(max_image_error,math.dist(point(0,1,tm),(x,y)),math.dist(point(1,0,tm),(x+w,y+h)))
            photos_before.append(len(shapes))
            n_image+=1
        elif op==b'rg':
            fill=rgb(args)
        elif op==b'RG':
            stroke=rgb(args)
        elif op==b'w':
            width=float(args[0])
        elif op==b'n':
            paths=[]
        elif op==b're':
            x,y,w,h=map(float,args)
            paths=[point(x,y+h,tm),point(x+w,y,tm)]
            curkind='rect'
        elif op==b'm':
            paths=[point(*map(float,args),tm)]
            curkind='polyline'
        elif op==b'l':
            paths.append(point(*map(float,args),tm))
        elif op==b'h':
            curkind='polygon'
        elif op==b'c':
            curkind='circle'
            paths.extend(point(float(x),float(y),tm)for x,y in zip(args[::2],args[1::2]))
        elif op in (b'B*',b'B',b'f*',b'f',b'S'):
            if curkind=='circle':
                a,b,c,d=bounds(paths)
                paths=[(a,b),(c,d)]
            shapes.append(geometry(curkind,paths,fill if op!=b'S' else '',
                                   stroke if op in (b'B*',b'B',b'S') else '',width))
        elif op==b'Tm':
            text_tm=tuple(map(float,args))
        elif op==b'Tf':
            font=source['/Font'][args[0]].get_object()
            size=float(args[1])
        elif op==b'Tj':
            q=labels[n_text]
            desc=font.get('/FontDescriptor')
            check(desc and '/FontFile2' in desc.get_object() and '/ToUnicode' in font,
                  'Font not embedded or no Unicode map')
            check(('Bold' in str(font['/BaseFont']))==q['bold'] and q['fill'].lower()==fill,'PDF type weight/colour')
            # Reconstruct the actual advance using the embedded subset widths,
            # rather than relying on an installed font or simple text length.
            raw=args[0].original_bytes if hasattr(args[0],'original_bytes') else bytes(args[0])
            advance=math.fsum(float(font['/Widths'][code-font['/FirstChar']]) for code in raw)*size/1000
            transform=mult(text_tm,tm)
            left=point(0,0,transform)
            anchor={'start':0.,'middle':.5,'end':1.}[q['anchor']]
            actual=point(advance*anchor,0,transform)
            max_error=max(max_error,math.dist(actual,(q['x'],q['y'])))
            check(abs(size*transform[3]/SY-q['size'])<.002,'PDF font size')
            check(left[0]>=-.01 and point(advance,0,transform)[0]<=W+.01 and 0<left[1]<H,
                  'PDF off-page text anchor')
            n_text+=1
    check(not stack and n_text==len(labels) and n_image==len(photos),'Incomplete PDF text or photos')
    check(max_image_error<=.004 and max_error<=.004,'PDF image / type coordinate drift')
    report['pdf']=dict(mm=[round(float(v)*25.4/72,5)for v in (page.mediabox.width,page.mediabox.height)],
                       labels=n_text,embedded_images=n_image,primitives=len(shapes),
                       type_error_max_mm=round(max_error*max(MM[0]/W,MM[1]/H),6),
                       photo_error_max_mm=round(max_image_error*max(MM[0]/W,MM[1]/H),6),
                       before_each_photo=photos_before)
    return shapes


def compare_shapes(svg,pdf,report,errors):
    def match(a,b):
        return (a[:4]==b[:4] and len(a[4])==len(b[4])
                and all(math.dist(x,y)<=.004 for x,y in zip(a[4],b[4])))
    i=j=n=0
    missing,extra=[],[]
    maxerr=0.
    while i<len(svg) and j<len(pdf):
        if match(svg[i],pdf[j]):
            maxerr=max(maxerr,max(math.dist(x,y)for x,y in zip(svg[i][4],pdf[j][4])))
            n+=1
        elif any(match(svg[k],pdf[j]) for k in range(i+1,min(i+12,len(svg)))):
            missing.append(compact(svg[i]))
            i+=1
            continue
        elif any(match(svg[i],pdf[k]) for k in range(j+1,min(j+12,len(pdf)))):
            extra.append(compact(pdf[j]))
            j+=1
            continue
        else:
            missing.append(compact(svg[i]))
            extra.append(compact(pdf[j]))
        i+=1
        j+=1
    missing.extend(compact(q) for q in svg[i:])
    extra.extend(compact(q) for q in pdf[j:])
    report['vectors']=dict(equal=n,missing_in_pdf=len(missing),extra_in_pdf=len(extra),
                           missing_examples=missing[:6],extra_examples=extra[:6],
                           max_error_mm=round(maxerr*max(MM[0]/W,MM[1]/H),6))
    if missing or extra:
        errors.append(f'PDF/SVG vector mismatch: {len(missing)} missing, {len(extra)} extra')


def raster(svg):
    png=resvg_py.svg_to_bytes(svg_string=svg,font_files=FONT_PATHS,
                              skip_system_fonts=True,font_family='Microsoft YaHei',dpi=DPI)
    with Image.open(BytesIO(png)) as img:
        check(img.size==SIZE,'SVG output dimensions')
        return img.convert('RGB')


def diff(a,b):
    d=ImageChops.difference(a,b)
    avg=ImageStat.Stat(d).mean
    counts=d.convert('L').histogram()
    return dict(max_channel=max(v for _,v in d.getextrema()),mean_abs=round(sum(avg)/len(avg),6),
                pct_pixels_luma_ge16=round(100*sum(counts[16:])/(SIZE[0]*SIZE[1]),6))


def read_png(raw,base,report):
    with Image.open(base.with_suffix('.png')) as img:
        scan(img.info,'PNG metadata')
        check(img.mode=='RGB' and img.size==SIZE and img.n_frames==1,'PNG format, frame count or dimensions')
        dpi=img.info['dpi']
        check(max(abs(x-DPI) for x in dpi)<.02,'PNG DPI outside integer pixels/metre rounding')
        physical=[n*25.4/k for n,k in zip(img.size,dpi)]
        check(max(abs(k-v) for k,v in zip(physical,MM))<.1,'PNG print size')
        png=img.copy()
    # SVG lengths in mm yield a fractional ideal canvas (4966.54 × 3507.87).
    # Measure both the physical raster and a render snapped to the PNG's pixels.
    actual=diff(png,raster(raw))
    exact=raw.replace('width="841mm" height="594mm"','width="4967" height="3508"',1)
    matched=diff(png,raster(exact))
    report['png']=dict(size=SIZE,mm=[round(v,4) for v in physical],dpi=[round(x,5) for x in dpi],
                       svg_pixel_viewport=matched,svg_mm_viewport=actual)
    check(matched['max_channel']==0,'SVG on the PNG canvas is not identical to PNG')
    check(actual['mean_abs']<1.8 and actual['pct_pixels_luma_ge16']<4,
          'Physical SVG viewport raster differs beyond expected subpixel rounding')
    return png


def rebuild(group):
    result=Image.new('RGBA',SIZE)
    for q in group:
        check(q.visible and q.opacity==q.fill_opacity==255 and not q.has_mask() and not q.clipping,
              'Unexpected hidden, masked or partially transparent layer')
        scan(q.name,'PSD layer name')
        if q.is_group():
            result.alpha_composite(rebuild(q))
        else:
            x,y,r,b=q.bbox
            check(0<=x<r<=SIZE[0] and 0<=y<b<=SIZE[1],'Layer extends outside paper')
            img=q.topil()
            check(img.mode=='RGBA','PSD layer lacks an alpha channel')
            result.alpha_composite(img,dest=q.offset)
            del img
    return result


def read_psd(base,doc,groups,labels,png,report,errors):
    psd=PSDImage.open(base.with_suffix('.psd'))
    check(psd.size==SIZE and psd.depth==8 and int(psd.color_mode)==3,'Expected RGB 8-bit PSD')
    res=psd.image_resources.get_data(Resource.RESOLUTION_INFO)
    check(res.horizontal==res.vertical==DPI*65536 and res.horizontal_unit==res.vertical_unit==1,'PSD DPI mismatch')
    check([q.name for q in psd]==groups and groups[-1]=='07 Type','SVG/PSD layer order')
    check(all(q.kind=='pixel' for q in list(psd)[:-1]),'Expected editable raster art layers')
    type_group=psd[-1]
    check(type_group.is_group() and len(type_group)==len(labels)==doc['sheet']['native_type'],
          'Native type-layer count')
    maximum=0.
    rects=[]
    collisions=[]
    nearby=[]
    min_gap=math.inf
    for i,(child,q) in enumerate(zip(type_group,labels)):
        check(child.kind=='type' and child.text==q['text'],'PSD type content or order')
        engine=child.engine_dict
        check(engine['Editor']['Text'].value==child.text+'\r','PSD type engine / visible text mismatch')
        para=engine['ParagraphRun']['RunArray'][0]['ParagraphSheet']['Properties']
        style=engine['StyleRun']['RunArray'][0]['StyleSheet']['StyleSheetData']
        check(para['Justification'].value=={'start':0,'end':1,'middle':2}[q['anchor']],'PSD paragraph alignment')
        font=child.resource_dict['FontSet'][style['Font'].value]['Name'].value
        check(('Bold' in font)==q['bold'] and 'YaHei' in font,'PSD type face')
        colour=rgb([a.value for a in style['FillColor']['Values'][1:]])
        check(colour==q['fill'].lower(),'PSD type colour')
        check(abs(style['FontSize'].value*W/SIZE[0]-q['size'])<.001,'PSD type size')
        transform=child.transform
        check(tuple(transform[:4])==(1.,0.,0.,1.),'Unexpected type scale/rotation')
        x=transform[4]*W/SIZE[0]
        y=transform[5]*H/SIZE[1]
        maximum=max(maximum,math.dist((x,y),(q['x'],q['y'])))
        # Use actual visible glyph caches and their real PSD pixel bounds, not a
        # single assumed line height for CJK, Latin, symbols and superscripts.
        rect=child.bbox
        l,t,r,b=rect
        check(r>l and b>t and 0<=l and 0<=t and r<=SIZE[0] and b<=SIZE[1],'Off-page type cache')
        for j,(a,c,u,v) in enumerate(rects):
            dx=max(a-r,l-u,0)
            dy=max(c-b,t-v,0)
            gap=math.hypot(dx,dy)
            min_gap=min(min_gap,gap)
            if gap<3:
                nearby.append((j+1,i+1))
            if max(a,l)>=min(r,u) or max(c,t)>=min(v,b):
                continue
            whole=(max(a,l),max(c,t),min(r,u),min(v,b))
            def patch(k,ox,oy):
                x0,y0,x1,y1=whole
                return type_group[k].topil().getchannel('A').crop((x0-ox,y0-oy,x1-ox,y1-oy))
            overlap=ImageChops.multiply(patch(j,a,c),patch(i,l,t)).getbbox()
            if overlap:
                collisions.append((j+1,i+1))
        rects.append(rect)
    check(maximum<.002,'PSD/SVG type baseline drift')
    if collisions:
        errors.append('Overlapping type pixels at layer indices '+str(collisions[:10]))
    merged=psd.topil()
    stack=rebuild(psd)
    check(stack.getextrema()[3]==(255,255),'Transparent composite paper')
    internal=diff(merged,stack.convert('RGB'))
    del stack
    printed=diff(merged,png)
    report['psd']=dict(size=SIZE,mm=[round(n*25.4/DPI,4) for n in SIZE],dpi=DPI,
                       layer_count=len(psd),native_text=len(labels),off_page_labels=0,
                       type_error_max_mm=round(maximum*max(MM[0]/W,MM[1]/H),6),
                       overlapping_type_pairs=collisions,close_bbox_pairs_under_3px=nearby[:20],
                       min_bbox_gap_px=round(min_gap,3),merged_vs_layers=internal,merged_vs_png=printed)
    check(internal['max_channel']==0,'PSD embedded preview disagrees with decoded layer stack')
    check(printed['max_channel']<=6 and printed['mean_abs']<.2,'PSD vs PNG disagreement beyond 8-bit compositing')


def audit(folder):
    report={'base':folder.name}
    errors=[]
    try:
        doc,base=inspect_folder(folder)
        report.update(base=base.name,manifest_sha256=True,local_marker_found=False)
        raw,groups,shapes,labels,photos=read_svg(base,report)
        check(any(q['text']==doc['printed_title'] for q in labels),'Printed title differs from Study.json')
        pdf_shapes=read_pdf(base,labels,photos,report)
        compare_shapes(shapes,pdf_shapes,report,errors)
        png=read_png(raw,base,report)
        read_psd(base,doc,groups,labels,png,report,errors)
    except Exception as exc:
        message=str(exc) if type(exc) is ValueError else 'Could not read or validate sheet data'
        if LOCAL.search(message):
            message='Local file reference found'
        if 'Local ' in message or 'Absolute path' in message:
            report['local_marker_found']=True
        errors.append(f'{type(exc).__name__}: {message}')
    report.update(ok=not errors,errors=errors)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path,nargs='+',help='Folder containing Study.json')
    args=parser.parse_args()
    results=[]
    for path in args.folder:
        q=audit(path)
        print(json.dumps(q,indent=2,ensure_ascii=False),flush=True)
        results.append(q)
    if not all(q['ok']for q in results):
        sys.exit(1)


if __name__=='__main__':
    main()


