"""No native file dialogs. Use newly generated local test pixels only."""
from pathlib import Path
from io import BytesIO
import sys,base64,json,zipfile,tempfile,hashlib
from PIL import Image,PngImagePlugin
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'app'))
from map_io7 import archive,unpack,dispatch,placement,PREFIX

def guard(action):
    try:action()
    except (ValueError,zipfile.BadZipFile,KeyError,OverflowError,TypeError):return
    raise AssertionError('accepted invalid file')
def main():
    home=Path(tempfile.mkdtemp(dir=HERE,prefix='mapio-',suffix='.local'))
    img=Image.new('RGBA',(30,20),(225,28,173,182))
    img.putpixel((0,0),(90,225,87,190))
    meta=PngImagePlugin.PngInfo()
    meta.add_text('Comment','private_source_fixture')
    buf=BytesIO()
    img.save(buf,'PNG',pnginfo=meta)
    src=PREFIX+base64.b64encode(buf.getvalue()).decode('ascii')
    payload=dict(src=src,alpha=.72,world=[30,2,-1,-20,3,2],bounds=[2,-18,33,4],unit='METERS',watermark=True)
    result=unpack(archive(payload))
    assert all(result[k]==v for k,v in payload.items() if k!='src')
    clean=base64.b64decode(result['src'].split(',')[1])
    assert b'private_source_fixture' not in clean and Image.open(BytesIO(clean)).tobytes()==img.tobytes()
    guard(lambda:archive({**payload,'alpha':float('nan')}))
    guard(lambda:archive({**payload,'unit':'MODEL'}))
    guard(lambda:archive({**payload,'world':[1,2,3,6,7,8]}))
    guard(lambda:archive({**payload,'bounds':[0,0,2,1]}))
    guard(lambda:archive({**payload,'src':'data:image/svg+xml;base64,aaaa'}))
    guard(lambda:archive({**payload,'src':PREFIX+'abc!'}))
    for target in ['modified','extra','broken']:
        out=BytesIO()
        with zipfile.ZipFile(BytesIO(archive(payload))) as original,zipfile.ZipFile(out,'w') as z:
            meta=json.loads(original.read('Map.json'))
            if target=='modified':meta['sha256']='0'*64
            if target=='broken':meta['px']=1
            if target=='extra':z.writestr('../note.txt','no')
            z.writestr('Map.json',json.dumps(meta))
            z.writestr('Backdrop.png',original.read('Backdrop.png'))
        guard(lambda:unpack(out.getvalue()))
    class Proxy:
        _model=home/'Demo.inp'
        _window=None
        def _ask(self,*args):return home/'Demo.flmap'
        def create_file_dialog(self,*a,**kw):return [str(home/'Demo.png')]
    app=Proxy();app._window=app
    (home/'Demo.png').write_bytes(buf.getvalue())
    res=dispatch(app,{'op':'image'})
    assert res['relative'] and res['token']=='Demo.png'
    saved=dispatch(app,{'op':'save','map':payload})
    assert hashlib.sha256((home/saved['name']).read_bytes()).hexdigest()==saved['sha256']
    guard(lambda:dispatch(app,{'op':'save','map':payload}))
    loaded=dispatch(app,{'op':'open'})
    assert loaded==result
    print('PASS PNG, affine bounds, metadata stripping, sibling file, digest, refusal to overwrite, invalid alpha/unit/world/bounds/encoding/archive, save/open',home.name)
if __name__=='__main__':main()
