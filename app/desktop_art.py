"""Installed sheet library. Catalog indices select assets, not caller-supplied paths."""
from pathlib import Path
import io,json,base64,os
from PIL import Image
from handoff import _linked,_hash,_unique

def require(ok):
    if not ok:raise ValueError('请从完整安装目录查看示例图集 / Open the complete installation to view sample sheets')

def dispatch(home,a):
    path=home/'Works.json'
    require(path.is_file() and not _linked(path.lstat()) and path.stat().st_size<=512*1024)
    doc=json.loads(path.read_text('utf8'),object_pairs_hook=_unique)
    pages=doc['pages']
    require(doc['schema']=='Flowline.works/1' and 0<len(pages)<=100)
    if a['op']=='list':return pages
    index=a['index'];require(type(index)is int and 0<=index<len(pages))
    page=pages[index]
    key=page['src']
    if a['op']=='folder':
        number=a.get('asset')
        if number is not None:
            require(type(number) is int and 0<=number<len(page['files']))
            key=page['files'][number][1]
    require(isinstance(key,str) and not any(c in key for c in ('\\',':','..','#','?','\0')))
    rel=Path(key)
    require(rel.parts[0]in ('Atlas','Studio','Tradeoff','Hour2025','Rain2025','Exhibit'))
    f=home.parent/rel
    require(f.is_file() and f.resolve().is_relative_to(home.parent.resolve()))
    for p in (f,*f.parents):
        if p==home.parent:break
        require(not _linked(p.lstat()))
    require(_hash(f)==doc['files'][key])
    if a['op']=='folder':
        import subprocess
        subprocess.Popen(['explorer.exe','/select,',str(f.absolute())])
        return True
    require(key.endswith('.png') and a['op']=='image')
    with Image.open(f) as pic:
        require(pic.format=='PNG' and pic.width*pic.height<75000000)
        wh=pic.size
        pic.thumbnail((3320,3550),Image.Resampling.LANCZOS)
        buf=io.BytesIO();pic.convert('RGB').save(buf,'JPEG',quality=94,subsampling=0)
    return dict(src='data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode('ascii'),width=wh[0],height=wh[1])
