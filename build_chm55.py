"""Self-contained lessons for the on-disk 0.1 degree data product."""
from pathlib import Path
import sys,hashlib,json,tempfile,csv,io
w=Path(__file__).resolve().parent
sys.path.insert(0,str(w/'app'))
import main,atlas,chm_view,chm_reader,rainboard
from sheet import pdf_book
from native_psd import save_editable_psd
def build():
    out=Path(tempfile.mkdtemp(dir=w,prefix='lesson55-'))
    print(out,flush=True)
    app=main.Studio()
    src=(w/'app/examples/Brookside.inp').read_text('utf-8-sig')
    q=dict(lat=30.25,lon=120.25)
    annual=app._call('chmView',q)
    assert annual['id']=='CHM-122-482' and annual['pair']['shared']==364
    record=dict(schema='Flowline.chm-example/1',source=chm_reader.DOI,credits=chm_reader.CREDIT,license=chm_reader.LICENSE,
        database_sha256=chm_reader.DB_SHA256,source_sha256=chm_reader.SOURCE_SHA256,active_cells=annual['active_cells'],
        defined='Labelled days end at 20:00 UTC+08:00. POWER is only summed over complete 24-hour windows.',
        lessons=[])
    for m,label,amount,nd in [(0,'Year',1519.604,365),(7,'July',408.777,31)]:
        k=annual['id']
        text=app._call('metProject',dict(kind='chm',id=k,month=m,provenance=q,text=src))['text']
        table=app._call('chmCSV',dict(**q,id=k,month=m))
        (out/(label+'.csv')).write_bytes(table.encode('utf-8-sig'))
        (out/(label+'.inp')).write_bytes(text.encode('utf8'))
        assert hashlib.sha256(main.ENGINE.read_bytes()).hexdigest()==main.HASH
        sr=app._run(text)
        a=atlas.Atlas(text,app._out,sr['report'],dict(lang='zh',title='杭州 · 逐日水量初筛'))
        assert a.water['Total Precipitation']==amount and len(a.daily)==nd
        assert chm_view.source_status(text,a.daily) is True
        start=annual['series']['dates'].index('2025-07-12')
        idx=11 if m else start
        r=a.daily[:]
        r[idx]=(r[idx][0],r[idx][1]+.01)
        assert chm_view.source_status(text,r) is False
        board=a.page(rainboard.ID)
        assert '与库中日值一致' in board.svg()
        pdf_book(out/(label+'.pdf'),[board])
        (out/(label+'.svg')).write_text(board.svg(),'utf8')
        with board.pixels(150) as image:image.save(out/(label+'.png'),dpi=(150,150))
        count=save_editable_psd(out/(label+'.psd'),board,150)
        values=list(csv.DictReader(io.StringIO(table)))
        assert len(values)==nd and abs(float(values[idx]['CHM_mm'])-90.14015064641357)<1e-9
        record['lessons'].append(dict(name=label,month=m,days=nd,water=a.water,text_layers=count,periods=app._out.meta['n']))
        print(label,count,a.water,flush=True)
    record['files']={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in out.iterdir()}
    (out/'Lessons.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf8')
    (w/'last-chm55.txt').write_text(str(out),'utf8')
if __name__=='__main__':build()
