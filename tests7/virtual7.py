"""Exercise the real GDI print controller only on a verified, local Microsoft PDF device."""
from pathlib import Path
import sys,os,winreg,tempfile,time,hashlib,json,io,base64
root=Path(tempfile.mkdtemp(prefix='local-pdf-',dir=Path.cwd()))
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'app'))
from print7 import Layout
import printer7
from PIL import Image
printer7.imports()
from System.Drawing.Printing import PrintDocument
name="Microsoft Print to PDF"
def confirm_device(d):
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,'SYSTEM\\CurrentControlSet\\Control\\Print\\Printers\\'+name) as k:
        if winreg.QueryValueEx(k,'Printer Driver')[0].lower()!=name.lower() or winreg.QueryValueEx(k,'Port')[0]!='PORTPROMPT:':raise SystemExit('A local PDF device is required')
    config=d.PrinterSettings
    if not (config.IsValid and config.PrinterName==name and config.PrintToFile and Path(str(config.PrintFileName)).parent==root and not Path(str(config.PrintFileName)).exists()):raise SystemExit('File-only guard')
proof=[]
for cycle in (0,1):
 for kind in ('inp','map'):
    doc=PrintDocument()
    target=root/(kind+str(cycle)+'.pdf')
    doc.PrinterSettings.PrinterName=name
    doc.PrinterSettings.PrintToFile=True;doc.PrinterSettings.PrintFileName=str(target)
    doc.DocumentName='Flowline PDF regression'
    src=Path(__file__).resolve().parents[1]/'app/examples/Brookside.inp'
    content=src.read_text('utf8')
    arg=dict(kind=kind,header='Flowline 7 · 雨洪模型',text=content,width=480,height=320)
    if kind=='map':
        im=Image.new('RGB',(480,320),'#01826a')
        b=io.BytesIO();im.save(b,'PNG')
        arg['png']='data:image/png;base64,'+base64.b64encode(b.getvalue()).decode()
    layout=Layout(arg)
    confirm_device(doc)
    try:r=printer7.render_job(doc,layout,arg,1,layout.count,bool(cycle))
    finally:doc.Dispose()
    for i in range(40):
        if target.exists() and target.stat().st_size:break
        time.sleep(.15)
    data=target.read_bytes()
    assert r['count']==layout.count and data[:5]==b'%PDF-' and b'%%EOF' in data
    proof.append(dict(pages=r['count'],kind=kind,device=name,file=target.name,sha=hashlib.sha256(data).hexdigest()))
    print(proof[-1],flush=True)
(root/'virtual-print.json').write_text(json.dumps(proof,indent=1),'utf8')
print(root)
