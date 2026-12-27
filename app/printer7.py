"""Windows printer output for Print7, shared paper layout. No silent print path."""
import base64
from io import BytesIO
from print7 import require,image_data

def imports():
    import clr
    for mod in ['System.Drawing','System.Windows.Forms']:clr.AddReference(mod)

def picture(layout,a):
    if not layout.image:return None,None
    from System import Convert
    from System.IO import MemoryStream
    from System.Drawing import Image
    src=image_data(a.get('png'),*layout.pixels)
    buf=BytesIO();src._image.save(buf,'PNG')
    stream=MemoryStream(Convert.FromBase64String(base64.b64encode(buf.getvalue()).decode('ascii')))
    return stream,Image.FromStream(stream)

def draw(g,layout,n,image=None):
    from System.Drawing import GraphicsUnit,Pen,Font,Brushes,ColorTranslator,SolidBrush,StringFormat,FontStyle,RectangleF,PointF
    from System.Drawing.Drawing2D import InterpolationMode
    from System.Drawing.Text import TextRenderingHint
    page=layout.page(n)
    state=g.Save()
    g.PageUnit=GraphicsUnit.Point
    g.InterpolationMode=InterpolationMode.HighQualityBicubic
    g.TextRenderingHint=TextRenderingHint.AntiAliasGridFit
    pen=Pen(ColorTranslator.FromHtml('#a8bbbd'),.55)
    fonts={};colors={}
    fmt=StringFormat.GenericTypographic
    try:
        if page['head']:g.DrawLine(pen,PointF(layout.left,layout.top-6),PointF(layout.right,layout.top-6))
        if page['foot']:g.DrawLine(pen,PointF(layout.left,layout.bottom+6),PointF(layout.right,layout.bottom+6))
        if layout.frame:g.DrawRectangle(pen,*map(float,layout.zone))
        if image is not None:g.DrawImage(image,RectangleF(*layout.image))
        for x,y,s,pt,font,ink,width in page['lines']:
            if (font,pt) not in fonts:
                fonts[font,pt]=Font('Consolas' if font=='mono' else 'Microsoft YaHei',float(pt),FontStyle.Regular,GraphicsUnit.Point)
            if ink not in colors:colors[ink]=SolidBrush(ColorTranslator.FromHtml(ink))
            f=fonts[font,pt];bounds=g.MeasureString(s,f,PointF(0.,0.),fmt)
            ascent=f.Size*f.FontFamily.GetCellAscent(f.Style)/f.FontFamily.GetEmHeight(f.Style)
            row=g.Save()
            g.TranslateTransform(float(x),float(y-ascent))
            g.ScaleTransform(float(min(1,width/max(bounds.Width,.01))),1.)
            g.DrawString(s,f,colors[ink],PointF(0.,0.),fmt)
            g.Restore(row)
    finally:
        g.Restore(state);fmt.Dispose();pen.Dispose()
        for x in list(colors.values())+list(fonts.values()):x.Dispose()

def installed():
    imports()
    from System.Drawing.Printing import PrinterSettings
    return [str(n) for n in PrinterSettings.InstalledPrinters]

def set_device(doc,name):
    # Accept a name from the installed drivers only. No connection to an
    # arbitrary network path and no permanent change to Windows defaults.
    if name is None or name=='':return
    require(isinstance(name,str) and name in installed(),
            '设备已不可用，请刷新列表 / Device unavailable. Refresh the list.')
    doc.PrinterSettings.PrinterName=name
    require(doc.PrinterSettings.IsValid,'设备不可用 / Printer unavailable')

def capabilities(name):
    from print7 import PAPERS
    imports()
    from System.Drawing.Printing import PrintDocument
    require(isinstance(name,str) and bool(name))
    doc=PrintDocument()
    try:
        set_device(doc,name)
        sizes=[(p.Width,p.Height) for p in doc.PrinterSettings.PaperSizes]
        return dict(papers=[k for k,(w,h) in PAPERS.items()
            if any(abs(x-w*100/25.4)<3 and abs(y-h*100/25.4)<3 for x,y in sizes)],
            duplex=bool(doc.PrinterSettings.CanDuplex))
    finally:doc.Dispose()

def submit(app,layout,a):
    imports()
    import System
    from System.Drawing.Printing import PrintDocument,StandardPrintController,Margins
    from System.Windows.Forms import PrintDialog,DialogResult
    from System.Windows.Forms import PrintControllerWithStatusDialog
    first,last=a.get('first',1),a.get('last',layout.count)
    require(type(first) is int and type(last) is int and 1<=first<=last<=layout.count)
    outcome=[None];errors=[];en=app._lang=='en'
    form=app._window.native
    def action():
        doc=dialog=stream=image=None
        try:
            doc=PrintDocument();set_device(doc,a.get('device'));doc.DocumentName='Flowline - '+layout.kind.upper()
            p=doc.DefaultPageSettings
            p.Margins=Margins(0,0,0,0);p.Landscape=layout.w>layout.h
            dialog=PrintDialog();dialog.Document=doc;dialog.UseEXDialog=True;dialog.AllowPrintToFile=False
            dialog.AllowSomePages=False;dialog.AllowSelection=False
            if dialog.ShowDialog(form)!=DialogResult.OK:return
            outcome[0]=render_job(doc,layout,a,first,last,en)
        except Exception as ex:errors.append(str(ex))
        finally:
            for item in [image,stream,dialog,doc]:
                if item is not None:item.Dispose()
    form.Invoke(System.Action(action))
    if errors:raise RuntimeError(errors[0])
    return outcome[0]

def render_job(doc,layout,a,first,last,en):
    # The interactive caller has already obtained an explicit PrintDialog choice.
    from System.Drawing.Printing import StandardPrintController,Margins
    from System.Windows.Forms import PrintControllerWithStatusDialog
    errors=[];stream=image=None;outcome=[None]
    p=doc.DefaultPageSettings
    try:
        require(doc.PrinterSettings.IsValid,'未选择可用打印机 / No printer selected')
        found=False
        for paper in doc.PrinterSettings.PaperSizes:
            if abs(paper.Width-min(layout.w,layout.h)*100/72)<3 and abs(paper.Height-max(layout.w,layout.h)*100/72)<3:
                p.PaperSize=paper;found=True;break
        require(found,'此打印机不支持预览纸型，请重新选择纸张 / Paper unavailable on printer')
        p.Landscape=layout.w>layout.h;p.Margins=Margins(0,0,0,0)
        # Do not scale silently. Respect the driver's hard margins or stop.
        r=p.PrintableArea
        actual=[r.Left,r.Top,layout.w*100/72-r.Right,layout.h*100/72-r.Bottom]
        require(all(m*100/72+1>=w for m,w in zip(layout.margins,actual)),
                '页边距小于打印机可打印边界，请增大 / Increase margins to fit printer limits')
        stream,image=picture(layout,a)
        state=[first,None]
        def output(sender,e):
            try:
                e.Graphics.TranslateTransform(-float(e.PageSettings.HardMarginX),-float(e.PageSettings.HardMarginY))
                draw(e.Graphics,layout,state[0],image);state[0]+=1
                e.HasMorePages=state[0]<=last
            except Exception as ex:
                e.Cancel=True;errors.append(str(ex))
        def end(sender,e):state[1]=e
        doc.PrintPage+=output;doc.EndPrint+=end
        doc.PrintController=PrintControllerWithStatusDialog(StandardPrintController(),'Printing · Flowline' if en else '正在打印 · Flowline')
        doc.Print()
        if state[1] is not None and not state[1].Cancel and state[0]>last:outcome[0]=dict(count=last-first+1)
        if errors:raise RuntimeError(errors[0])
        return outcome[0]
    finally:
        if image:image.Dispose()
        if stream:stream.Dispose()
