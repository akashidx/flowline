"""Derive an observation plate from the selected OUT records, separate from model editing."""
from datetime import datetime,timedelta
from pathlib import Path
import csv,math,hashlib,json,os,tempfile,secrets

def observation_heading(study):
    """Round-trip descriptor shared with FieldCSV.tagged. It contains no path."""
    from urllib.parse import quote
    parts=[study['kind'],study['title'],study['code'],study['en'],study['unit'],
           'T' if study['synthetic'] else 'O','H' if study['unit_given'] else 'M']
    label='Synthetic Observed' if study['synthetic'] else 'Observed'
    return label+' ('+study['unit']+') [FL1|'+'|'.join(quote(str(v),safe='') for v in parts)+']'

def paired(model,field,step):
    if len(model)!=len(field):raise ValueError('样本数不一致 / Unequal series lengths')
    good=[];peak=None;longest=gap=0
    for i,(x,y) in enumerate(zip(model,field)):
        if x is not None and (peak is None or x>peak):peak=x
        if x is None or y is None:
            gap+=1;longest=max(longest,gap)
        else:
            good.append((i,x,y));gap=0
    n=len(good)
    if not n:raise ValueError('当前时段没有有效配对 / No pairs in the selected time range')
    mx=math.fsum(x for _,x,y in good)/n
    my=math.fsum(y for _,x,y in good)/n
    xx=math.fsum((x-mx)**2 for _,x,y in good)
    yy=math.fsum((y-my)**2 for _,x,y in good)
    xy=math.fsum((x-mx)*(y-my) for _,x,y in good)
    ss=math.fsum((x-y)**2 for _,x,y in good)
    abs_sum=math.fsum(abs(x-y) for _,x,y in good)
    xp=max(x for _,x,y in good);yp=max(y for _,x,y in good)
    xa=[i for i,x,y in good if x==xp];ya=[i for i,x,y in good if y==yp]
    if len(xa)>1:xx=0 if len(xa)==n else xx
    if len(ya)>1:yy=0 if len(ya)==n else yy
    lag=(xa[0]-ya[0])*step if n>1 and len(xa)==len(ya)==1 else None
    return dict(n=n,span=len(model),longest=longest,r=max(-1,min(1,xy/math.sqrt(xx*yy))) if xx and yy else None,
        rmse=math.sqrt(ss/n),mae=abs_sum/n,nse=1-ss/yy if yy else None,bias=mx-my,xPeak=xp,yPeak=yp,
        xAt=xa[0] if len(xa)==1 else None,yAt=ya[0] if len(ya)==1 else None,lag=lag,peakCovered=peak==xp,peakDiff=xp-yp)

def prepare(out,a):
    stale='显示内容与当前 OUT 不一致，请重新选择结果 / Result changed. Select the series again.'
    def need(test):
        if not test:raise ValueError(stale)
    need(out is not None)
    meta=out.meta
    key=a['series'];kind=key['kind'];idx=key['var'];title=key['id']
    need(kind in meta['ids'] and title in meta['ids'][kind] and type(idx) is int and 0<=idx<len(meta['vars'][kind]))
    var=meta['vars'][kind][idx]
    need(a['unit']==var['unit'] and a['step']==meta['step'] and a['start']==meta['start'] and a['total']==meta['n'])
    first=a['first'];last=a['last']
    need(type(first) is int and type(last) is int and 0<=first<=last<meta['n'])
    need(type(a['synthetic']) is bool and type(a['unit_given']) is bool)
    field=a['observed']
    need(isinstance(field,list) and len(field)==last-first+1)
    need(all(x is None or (type(x) in (float,int) and math.isfinite(x) and abs(x)<=1e35 and x!=-9999) for x in field))
    original=out.series(kind,title,idx)[first:last+1]
    shown=a['model']
    need(type(shown)is list and len(original)==len(shown)==len(field))
    need(all((x is None and y is None) or (x is not None and type(y) in (int,float) and math.isclose(x,y,rel_tol=1.e-12,abs_tol=0)) for x,y in zip(original,shown)))
    step=meta['step']
    metrics=paired(original,field,step)
    start=datetime.fromisoformat(meta['start'])+timedelta(seconds=first*step)
    return dict(schema='Flowline.observation/1',kind=kind,title=title,code=var['code'],unit=var['unit'],zh=var['zh'],en=var['en'],
        start=start.isoformat(),step=step,total=meta['n'],first=first,last=last,model=original,observed=field,
        metrics=metrics,synthetic=a['synthetic'],unit_given=a['unit_given'])

def export(folder,study,lang):
    from obs_plate import overview
    from sheet import pdf_book
    from native_psd import save_editable_psd
    dest=Path(folder).resolve(strict=True)
    if not dest.is_dir() or lang not in ('zh','en'):raise ValueError('请另选文件夹 / Choose a folder')
    page=overview(study,lang)
    with tempfile.TemporaryDirectory(prefix='FL-',dir=dest)as tmp:
        stage=Path(tmp)/'Review'
        stage.mkdir()
        (stage/'Observation.json').write_text(json.dumps(study,allow_nan=False,ensure_ascii=False,indent=2),'utf8')
        (stage/'Observation.svg').write_text(page.svg(),'utf8')
        pdf_book(stage/'Observation.pdf',[page])
        save_editable_psd(stage/'Observation.psd',page,150)
        with page.pixels(150)as image:image.save(stage/'Observation.png',dpi=(150,150))
        with (stage/'Pairs.csv').open('w',encoding='utf-8-sig',newline='')as fp:
            table=csv.writer(fp)
            table.writerow(['Time','Model ('+study['unit']+')',observation_heading(study),'Model minus observed'])
            start=datetime.fromisoformat(study['start'])
            for i,(x,y)in enumerate(zip(study['model'],study['observed'])):
                stamp=(start+timedelta(seconds=study['step']*i)).isoformat(' ')
                table.writerow([stamp,x,y,x-y if x is not None and y is not None else None])
        manifest={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(stage.iterdir())}
        (stage/'Manifest.json').write_text(json.dumps(dict(files=manifest,language=lang),indent=2),'utf8')
        path=dest/('Flowline_Observations_'+secrets.token_hex(5))
        if os.path.lexists(path):raise FileExistsError(path)
        stage.rename(path)
    return str(path)

def dispatch(app,action,a,ui):
    """Always compute from the active result set, including when approving an export."""
    source=app._out
    if action=='observedExample':
        if source is None:raise ValueError('Missing model')
        demo=Path(ui)/'S1-synthetic.csv'
        series=source.series('sub','S1',4)
        expected=(len(series)==47 and source.meta['step']==300 and source.meta['start']=='2024-07-16T08:05:00' and
            abs(series[0]-.4644520580768585)<1.e-7 and abs(series[13]-187.43028259277344)<1.e-5)
        if not expected:raise ValueError('请打开溪畔社区的 S1 径流过程 / Use the Brookside S1 runoff series')
        return demo.read_text('utf-8-sig')
    study=prepare(source,a)
    lang=a['lang']
    if lang not in ('zh','en'):raise ValueError('Language')
    raw=json.dumps(study,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':')).encode('utf8')
    sha=hashlib.sha256(raw+lang.encode('ascii')).hexdigest()
    if action=='observedPreview':
        from obs_plate import overview
        import base64
        svg=overview(study,lang).svg().encode('utf8')
        return {'src':'data:image/svg+xml;base64,'+base64.b64encode(svg).decode('ascii'),'sha':sha,'n':study['metrics']['n']}
    if action!='observedExport' or sha!=a.get('sha') or source is not app._out:raise ValueError('预览已变化 / Preview changed')
    import webview
    destination=app._window.create_file_dialog(webview.FileDialog.FOLDER)
    if not destination:return None
    if source is not app._out:raise ValueError('结果已变化 / Results changed')
    return export(destination[0],study,lang)
