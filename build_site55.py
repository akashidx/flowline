"""Build a new matched base model for the automatic alternatives example."""
from pathlib import Path
import sys,tempfile,hashlib,json
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w/'app'))
import main,atlas,exchange
def site():
    root=Path(tempfile.mkdtemp(dir=w,prefix='basemodel55-'))
    print(root,flush=True)
    source=Path((w/'last-concept.txt').read_text('utf8').strip())
    inp=(source/'00-Reference.inp').read_bytes().decode('utf8')
    app=main.Studio()
    assert hashlib.sha256(inp.encode()).hexdigest()==json.loads((source/'Choices.json').read_bytes())['source_sha256']
    assert hashlib.sha256(main.ENGINE.read_bytes()).hexdigest()==main.HASH
    sr=app._run(inp)
    book=atlas.Atlas(inp,app._out,sr['report'],dict(title='溪畔社区',lang='zh'))
    print(book.key,app._skp,app._blender,flush=True)
    info=exchange.write(book,(main.HOME/'blender/Brookside.skp',1.),root,dict(style='landscape',pixels=1800,poster=False),app._skp,app._blender,lambda v:print(v,flush=True))
    assert not info['warnings'] and info['inp']==book.key,info.get('warnings')
    assert all((root/'Design'/f).is_file() for f in ('Analysis.skp','Landscape.blend','Link.json','ModelSite.json'))
    (w/'last-base55.txt').write_text(str(root/'Design'),'utf8')
    print('OK',root)
if __name__=='__main__':site()
