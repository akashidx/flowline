"""Local layout, PDF, size limit, page range and cancellation checks. No printer calls.
All PDF bytes are kept in memory, except one isolated export under tests7/print-check-*.local.
"""
import base64,hashlib,math,re,sys,tempfile,unittest
from io import BytesIO
from pathlib import Path
HERE=Path(__file__).resolve().parent
APP=HERE.parent/'app'
sys.path.insert(0,str(APP))
import print7 as p
from PIL import Image

def graphic():
    f=BytesIO()
    art=Image.new('RGBA',(80,60),(12,132,126,150))
    art.save(f,'PNG')
    return dict(kind='map',width=80,height=60,png='data:image/png;base64,'+base64.b64encode(f.getvalue()).decode('ascii'),frame=True)

def pages(pdf):
    assert pdf.startswith(b'%PDF-') and pdf.strip().endswith(b'%%EOF')
    return len(re.findall(rb'/Type\s*/Page\b',pdf))

class Check(unittest.TestCase):
    def test_formats(self):
        for paper,(w,h)in p.PAPERS.items():
            for landscape in (False,True):
                a=dict(graphic(),paper=paper,landscape=landscape,header='地图视图',footer='Flowline',scale=85)
                layout=p.Layout(a)
                self.assertAlmostEqual(layout.w/p.MM,h if landscape else w)
                self.assertAlmostEqual(layout.h/p.MM,w if landscape else h)
                pg=layout.page(1)
                x,y,iw,ih=pg['image'];l,t,r,b=pg['margins']
                self.assertAlmostEqual(iw/ih,4/3)
                self.assertTrue(x>l and y>t and x+iw<layout.w-r and y+ih<layout.h-b)
                pdf=layout.pdf(a)
                self.assertEqual(pages(pdf),1)
                self.assertIn(b'/Subtype /Image',pdf)
                media=re.search(rb'/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)',pdf)
                self.assertAlmostEqual(float(media[1]),pg['width'],places=2)
                self.assertAlmostEqual(float(media[2]),pg['height'],places=2)

    def test_paginated_report(self):
        src=HERE.parent/'offline-manual/docs/Yard-Check/050-design.rpt'
        raw=(src.read_text('latin1') if src.is_file() else 'ABC 123\n'*200)
        layout=p.Layout(dict(kind='rpt',text=raw,header='运行报告',footer='本地演示',frame=True))
        self.assertGreater(layout.count,1)
        self.assertEqual(''.join(line for block in layout.blocks for line,font in block),''.join(raw.expandtabs(8).splitlines()))
        self.assertEqual(pages(layout.pdf({})),layout.count)
        self.assertEqual(pages(layout.pdf({'first':2,'last':2})),1)
        self.assertTrue(any(v[2]==f'2 / {layout.count}' for v in layout.page(2)['lines']))
        with self.assertRaises(ValueError):layout.pdf({'first':3,'last':2})

    def test_text_fit(self):
        text='[TITLE]\n地表径流\t水量平衡\n'+'SWMM'*120+'\n\f中文'*45
        l=p.Layout(dict(kind='inp',text=text,auto=True,header='长文字',footer='PDF',size=12))
        self.assertTrue(l.wraps and l.size==6 and l.count>1)
        body=''.join(line for block in l.blocks for line,font in block)
        self.assertEqual(body,''.join(text.expandtabs(8).splitlines()))
        for n in range(1,l.count+1):
            for x,y,txt,size,font,color,width in l.page(n)['lines']:
                self.assertTrue(x>=l.left-.001 and x+width<=l.right+.001 and 0<y<l.h)
        self.assertEqual(pages(l.pdf({})),l.count)

    def test_no_collisions(self):
        for num in p.PAPERS:
            for pos in ('tl','tc','tr','bl','bc','br','none'):
                for a in 'lcr':
                    args=dict(kind='inp',paper=num,text='abc\n',headerAlign=a,footerAlign=a,header='项目复核',footer='Local PDF test',numbers=pos)
                    layout=p.Layout(args)
                    rows=layout.page(1)['lines']
                    self.assertEqual(len(rows),3 if pos=='none'else 4)
                    for i,line in enumerate(rows):
                        x,y,_,_,_,_,w=line
                        self.assertTrue(x>=layout.left-.01 and x+w<=layout.right+.01)
                        for x2,y2,_,_,_,_,w2 in rows[i+1:]:
                            if abs(y-y2)<1:self.assertTrue(x+w<=x2 or x2+w2<=x)
    def test_reject(self):
        basic=dict(kind='rpt',text='ok')
        for change in [dict(text=''),dict(text='x'*32769),dict(text='a\f'*1001),dict(text='\x00'),dict(margins=[80]*4),dict(margins=[-1]*4),dict(numbers='XX'),dict(size=float('nan')),dict(paper='B6'),dict(header='a\nb'),dict(kind='svg')]:
            with self.subTest(fields=list(change)):
                with self.assertRaises(ValueError):p.Layout({**basic,**change})
        for change in [dict(width=10),dict(png='file:///unused'),dict(png='data:image/png;base64,PQ=='),dict(width=9000000,height=9000000)]:
            with self.assertRaises(ValueError):
                data={**graphic(),**change};p.Layout(data).pdf(data)

    def test_save(self):
        class Destination:
            _printing=False
            def _ask(self,ext,label,filename):
                assert filename=='Flowline-INP.pdf' and ext=='pdf'
                return self.file
        app=Destination()
        request=dict(kind='inp',text=(APP/'examples/Brookside.inp').read_text('utf8'),op='preview',page=999)
        result=p.dispatch(app,request)
        self.assertEqual(result['page'],result['total'])
        request['op']='save';app.file=None
        self.assertIsNone(p.dispatch(app,request))
        self.assertFalse(app._printing)
        folder=Path(tempfile.mkdtemp(prefix='print-check-',suffix='.local',dir=HERE))
        app.file=folder/'test.pdf'
        info=p.dispatch(app,request)
        data=app.file.read_bytes()
        self.assertEqual(pages(data),result['total'])
        self.assertEqual(info['sha256'],hashlib.sha256(data).hexdigest())
        with self.assertRaises(ValueError):p.dispatch(app,request)
        self.assertFalse(app._printing)
        self.assertEqual(app.file.read_bytes(),data)
        app._printing=True
        with self.assertRaises(RuntimeError):p.dispatch(app,request)
        self.assertTrue(app._printing)

if __name__=='__main__':unittest.main()
