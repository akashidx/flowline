"""Run on Windows with Spatial.emf exported by SWMM 5.1 via File > Export."""
from pathlib import Path
import ctypes as c,struct,tempfile,sys,base64,io,json
from functools import reduce
from operator import xor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from map_io7 import selected_image, archive, unpack, Image
def run(emf):
    g=c.windll.gdi32
    h=c.c_void_p
    g.GetEnhMetaFileW.restype=h
    g.CreateCompatibleDC.restype=h
    handle=h(g.GetEnhMetaFileW(str(emf)))
    dc=h(g.CreateCompatibleDC(0))
    assert handle and dc
    folder=Path(tempfile.mkdtemp(prefix="meta51-",dir=Path.cwd()))
    try:
        size=g.GetWinMetaFileBits(handle,0,None,8,dc)
        assert size>0
        data=c.create_string_buffer(size)
        assert g.GetWinMetaFileBits(handle,size,data,8,dc)==size
        header=struct.pack('<IHhhhhHI',0x9AC6CDD7,0,0,0,757,598,96,0)
        header+=struct.pack('<H',reduce(xor,struct.unpack('<10H',header)))
        wmf=folder/'地图.wmf'
        wmf.write_bytes(header+data.raw)
    finally:
        g.DeleteEnhMetaFile(handle)
        g.DeleteDC(dc)
    results=[]
    for path in (emf,wmf):
        pic=selected_image(path)
        model=dict(**pic,bounds=[-100,100,557,698],alpha=.35,unit='FEET',watermark=True,world=[657,0,0,-598,-100,698])
        assert unpack(archive(model))==model
        raw=base64.b64decode(pic['src'].split(',')[1])
        img=Image.open(io.BytesIO(raw))
        ink=img.getbbox()
        assert ink and ink[2]-ink[0]>100 and ink[3]-ink[1]>100
        results.append([path.name,img.size,ink,len(raw)])
        (folder/(path.suffix[1:]+'.png')).write_bytes(raw)
    bad=folder/'invalid.emf'
    bad.write_bytes(emf.read_bytes()[:120])
    try:selected_image(bad)
    except ValueError:pass
    else:raise AssertionError('Truncated EMF accepted')
    (folder/'roundtrip.json').write_text(json.dumps(results,ensure_ascii=False),'utf8')
    print(folder,results)
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
