"""Regression for #188. No printer setup, global input, desktop scanning, or shell.
Only the local Microsoft Print to PDF queue, PrintToFile to a new isolated path,
and the cancelling button of this process's .NET printing progress window.
"""
from pathlib import Path
import ctypes, json, os, sys, tempfile, time, winreg

here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'app'))
from print7 import Layout
import printer7
printer7.imports()
from System import Action
from System.Drawing.Printing import PrintDocument
from System.Windows.Forms import Application, Button, PrintControllerWithStatusDialog

DEVICE='Microsoft Print to PDF'
PID=os.getpid()
pid_api=ctypes.WinDLL('user32',use_last_error=True).GetWindowThreadProcessId
pid_api.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_ulong)]
pid_api.restype=ctypes.c_ulong

def require(value,msg):
    if not value:raise RuntimeError(msg)

def check_target(doc,target,root):
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SYSTEM\CurrentControlSet\Control\Print\Printers'+'\\'+DEVICE) as k:
        require(winreg.QueryValueEx(k,'Printer Driver')[0].lower()==DEVICE.lower(),'Not a local PDF driver')
        require(winreg.QueryValueEx(k,'Port')[0]=='PORTPROMPT:','Unexpected PDF device port')
    ps=doc.PrinterSettings
    require(ps.IsValid and ps.PrinterName==DEVICE and ps.PrintToFile,'File-only device required')
    require(Path(str(ps.PrintFileName))==target and target.parent==root and
            not os.path.lexists(target) and target.suffix=='.pdf','Use a fresh PDF destination')

def owned(control):
    if control.IsDisposed or not control.IsHandleCreated:return False
    pid=ctypes.c_ulong()
    return bool(pid_api(control.Handle.ToInt64(),ctypes.byref(pid)) and pid.value==PID)

def descendants(c):
    for part in c.Controls:
        yield part
        yield from descendants(part)

def exercise(root,en,last=4):
    target=root/(('en' if en else 'zh')+str(last)+'.pdf')
    title='Printing · Flowline' if en else '正在打印 · Flowline'
    raw=(here.parent/'app/examples/Brookside.inp').read_text('utf8')
    arg={'kind':'inp','text':raw,'header':'Flowline · local PDF #188'}
    layout=Layout(arg)
    require(layout.count>=last,'Input has too few pages')
    doc=PrintDocument()
    doc.PrinterSettings.PrinterName=DEVICE
    doc.PrinterSettings.PrintToFile=True
    doc.PrinterSettings.PrintFileName=str(target)
    doc.DocumentName='Flowline cancellation '+str(PID)+' '+('EN' if en else 'ZH')
    trace={'language':'en' if en else 'zh','title':title,'pages':layout.count,
           'file':target.name,'device':DEVICE,'pid':PID,'drawn':[],'end':[]}
    finish=[];pages=[]
    trace['requested']=last
    def ended(sender,args):
        trace['end'].append(bool(args.Cancel));finish.append(args)
    def paged(sender,args):pages.append(args)
    doc.PrintPage+=paged
    doc.EndPrint+=ended
    original=printer7.draw
    def delayed(graphics,book,page,image=None):
        # Keep real page drawing and print controller. Pause just before page 1
        # is sent, so the separate WinForms progress thread can process Cancel.
        trace['drawn'].append(page)
        original(graphics,book,page,image)
        if page!=1:return
        require(isinstance(doc.PrintController,PrintControllerWithStatusDialog),'Unexpected controller')
        deadline=time.monotonic()+5
        queued=False
        def stop():
            nonlocal queued
            try:
                if form.IsDisposed or not form.Visible or not owned(form):
                    queued=False;return
                require(form.Text==title,'Different status title')
                controls=list(descendants(form))
                buttons=[c for c in controls if isinstance(c,Button)]
                require(len(buttons)==1,'Expected one button in the status window')
                b=buttons[0];text=str(b.Text).replace('&','').strip()
                require(text.casefold() in ('cancel','取消','取消(c)','取消（c）'),'Not a cancel button')
                require(b.Enabled and b.Visible and b.FindForm()==form and owned(b),'Cancel control not local')
                require(form.Text==title and owned(form),'Ownership changed')
                trace['controller']=str(form.GetType().FullName)
                trace['button']=str(b.Text)
                trace['owned_form_button']=True
                b.PerformClick()
                trace['clicked']=True
            except Exception as ex:trace['guard_error']=str(ex)
        callback=Action(stop)
        while time.monotonic()<deadline:
            if trace.get('guard_error'):raise RuntimeError(trace['guard_error'])
            if trace.get('clicked'):return
            if not queued:
                # Application.OpenForms is scoped to this managed process.
                for form in list(Application.OpenForms):
                    cls=str(form.GetType().FullName)
                    if not cls.startswith('System.Windows.Forms.PrintControllerWithStatusDialog+'):continue
                    if not form.IsHandleCreated or form.IsDisposed:continue
                    queued=True
                    form.BeginInvoke(callback)
                    break
            time.sleep(.03)
        raise RuntimeError('No local cancellable print dialog')
    try:
        check_target(doc,target,root)
        printer7.draw=delayed
        value=printer7.render_job(doc,layout,arg,1,last,en)
    finally:
        printer7.draw=original
        doc.Dispose()
    trace['end_after_print']=[bool(x.Cancel) for x in finish]
    trace['page_after_print']=[bool(x.Cancel) for x in pages]
    trace['empty_result']=value is None
    trace['file_created']=target.exists()
    trace['file_bytes']=target.stat().st_size if target.exists() else 0
    trace['pass']=bool(trace.get('clicked') and value is None and trace['drawn']==[1] and not trace['file_bytes']
                       and (True in trace['page_after_print'] or True in trace['end_after_print']))
    return trace

def main():
    root=Path(tempfile.mkdtemp(prefix='cancel-pdf-',suffix='.local',dir=here))
    print(root.name,flush=True)
    data=[exercise(root,en,last) for en in (False,True) for last in (4,1)]
    with (root/'cancel-proof.json').open('x',encoding='utf8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False)
    for r in data:
        print(r['language'],r['requested'],r['button'],'drawn',r['drawn'],'cancel_event',r['end'],
              'after',r['end_after_print'],r['page_after_print'],'null',r['empty_result'],'bytes',r['file_bytes'])
    require(all(r['pass'] for r in data),'Cancellation was not recognized in at least one job')

if __name__=='__main__':main()
