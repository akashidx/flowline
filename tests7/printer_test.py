"""Draw offscreen without opening a printer, touching a system queue or installing a driver."""
import sys,json,base64
from io import BytesIO
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from PIL import Image
from print7 import Layout
import printer7
printer7.imports()
from System.Drawing import Bitmap,Graphics,Color
from System.Windows.Forms import PrintControllerWithStatusDialog
from System.Drawing.Printing import StandardPrintController
ctrl=PrintControllerWithStatusDialog(StandardPrintController(),'Test')
b=BytesIO()
Image.new('RGB',(340,150),'#01826a').save(b,'PNG')
for i,key in enumerate(('map','chart','rpt','inp')):
    a=dict(kind=key,header='雨洪分析 · Flowline',footer='复核',text='[TITLE]\n\n'+'中文  0123456789\n'*180,
           width=340,height=150,frame=True,png='data:image/png;base64,'+base64.b64encode(b.getvalue()).decode())
    lay=Layout(a);stream,im=printer7.picture(lay,a)
    bmp=Bitmap(900,1200);g=Graphics.FromImage(bmp);g.Clear(Color.White)
    for n in range(1,lay.count+1):printer7.draw(g,lay,n,im)
    assert any(bmp.GetPixel(x,y).ToArgb()!=Color.White.ToArgb() for x in range(50,720,3) for y in range(47,1080,5))
    bmp.Save(str(Path('check-'+key+'.png').resolve()),__import__('System').Drawing.Imaging.ImageFormat.Png)
    print(key,lay.count)
    g.Dispose();bmp.Dispose()
    if im:im.Dispose();stream.Dispose()
