"""Offline, bilingual WebView2 checks of original control rows 503..562.
Run ../py7/Scripts/python.exe -B -X utf8 tests7/tools71.py --preview
Imports the production component scripts and renders them in the isolated
WebView2 harness. The native boundary for files and solver uses the packaged
demo and a checked real Brookside OUT/RPT. No OS dialogs, printer or clipboard.
There is no need to run the solver again. Evidence includes exact CSV row IDs.
"""
import csv, hashlib, json, sys
from pathlib import Path
import map7_view as host
from map7_view import APP, UI, ROOT, read
sys.path.insert(0,str(APP))
from results import Out
import print7

def bind(view,profile):
    def message(sender,event):
        data=json.loads(event.WebMessageAsJson)
        try:
            args=data['args']
            if args['op']!='preview':raise ValueError('Print and Save are forbidden here')
            reply={'id':data['id'],'result':print7.dispatch(None,args)}
        except Exception as ex:reply={'id':data['id'],'error':str(ex)}
        view.CoreWebView2.PostWebMessageAsJson(json.dumps(reply))
    def init(sender,args):
        if args.IsSuccess:view.CoreWebView2.WebMessageReceived+=message
    view.CoreWebView2InitializationCompleted+=init


import tempfile
WORK=Path(tempfile.mkdtemp(dir=ROOT,prefix='toolbar-',suffix='.local'))
AUDIT=ROOT.parent/'reference'/'controls71.csv'
OUTPUT=WORK/'toolbar71.json'
HASHES={}
def fixture():
    p=sorted(ROOT.glob('map-solver-*.local/fresh'), key=lambda p:p.stat().st_mtime)[-1]
    txt=read(APP/'examples/Brookside.inp').lstrip('\ufeff')
    assert read(p/'model.inp').lstrip('\ufeff').strip()==txt.strip()
    out=Out(p/'model.out')
    report=(p/'model.rpt').read_text('latin1')
    assert out.meta['version']==51000 and '5.1.010' in report and 'ERROR ' not in report
    assert out.meta['n']==47
    for f in [p/'model.inp',p/'model.out',p/'model.rpt']:
        HASHES[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
    data={k:{id:[out.series(k,id,var) for var in range(len(out.meta['vars'][k]))]
          for id in ids} for k,ids in out.meta['ids'].items()}
    return {'blank':read(APP/'examples/blank.inp'),'meta':out.meta,'report':report,'data':data}

CHECK=r"""
window.testMap=async function(language,show){
 let count=0, current=0, clicks=0, pointers=0, caseRows={}, calls=[], inFlight='', savedText='';
 const A=(x,k='')=>{count++;if(!x||problem.length)throw Error(['#'+current,count,k,problem.join(' '),$('#f7 .f7msg')?.textContent,$('#m7status')?.textContent,$('#notices').lastElementChild?.textContent].join(' '))};
 const tick=(t=25)=>new Promise(r=>setTimeout(r,t));
 const go=n=>{current=n};
 const record=(data,kind='操作')=>{A(!caseRows[current],'repeat');caseRows[current]={kind,data}};
 const check=(n,data,kind='操作')=>{go(n);record(data,kind)};
 const state=()=>cart.access7(),K=Flow7Map.kit,svg=()=>$('#network'),to=p=>state().transform().to(p);
 const click=s=>{let b=typeof s==='string'?$(s):s;A(b&&!b.disabled&&b.getClientRects().length,'inactive '+s);b.click();clicks++};
 const change=(s,v)=>{let e=$(s);A(e&&!e.disabled,s);e.value=v;A(e.value===String(v),v);e.dispatchEvent(new Event('input',{bubbles:true}))};
 const pop=search=>{let b=$$('#pop button').find(b=>b.textContent.includes(search));A(b,'popup '+search);click(b)};
 const menu=async(tab,act,i=0)=>{click('#commands7');click('#f7 [data-menu="'+tab+'"]');click($$('#f7 .p7commands [data-act="'+act+'"]')[i]);await tick()};
 const close=async()=>{click('#f7 [data-act="close"]');await tick()};
 const pointer=(el,type,x,y,opts={})=>{
   const b=svg().getBoundingClientRect();svg().setPointerCapture=()=>{};pointers++;
   A(el,'pointer target');
   el.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,clientX:b.left+x,clientY:b.top+y,button:0,pointerId:9,...opts}))
 };
 const press=(p,end=p,el=svg())=>{pointer(el,'pointerdown',...p);if(end!==p)pointer(svg(),'pointermove',...end,{buttons:1});pointer(svg(),'pointerup',...end)};
 const hit=(key,id)=>{const o=state().base.by[key].find(n=>n.id===id);A(o&&o.center,key+id);
    const pos=to(o.center),el=$('#network [data-i="'+o.i+'"] .hot')||$('#network [data-i="'+o.i+'"]');press(pos,pos,el)};
 const load=(text=sample)=>applyData({text,name:'Brookside.inp',path:''});
 const back=async()=>{click('#undo');await tick();A(source===sample&&!undo.length&&!dirty,'exact undo')};
 const apiCalls=[],holds={}; let seq=0;
 chrome.webview.addEventListener('message',e=>{const {id,error,result}=e.data;
   if(error)holds[id].reject(Error(error));else holds[id].resolve(result); delete holds[id]});

 window.api=async(method,a={})=>{
   calls.push(method);
   switch(method){
    case 'print7':return new Promise((resolve,reject)=>{const id=++seq;holds[id]={resolve,reject};chrome.webview.postMessage({id,args:a})});
    case 'prefs7':return {};
    case 'example':A(a.index===0);return {name:'blank.inp',path:'',text:actual.blank};
    case 'open':return {text:sample,name:'Brookside.inp',path:''};
    case 'save':savedText=a.text;return {name:'Checked.inp',path:'Checked.inp'};
    case 'run':A(a.text===sample,'input');inFlight=$('#status strong').textContent.trim();await tick(60);return {meta:actual.meta,report:actual.report};
    case 'series':return actual.data[a.kind][a.id][a.var];
    case 'slice':return Object.fromEntries(Object.entries(actual.data[a.kind]).map(([id,series])=>[id,series[a.var][a.index]]));
    case 'dirty':case 'progress':case 'language':return true;
    default:apiCalls.push(method);return null;
   }
 };
 lang=language;await Flow7.init();document.documentElement.lang=lang;load();await tick();
 go(503); click('#files');pop('Ctrl+N');await tick();A(calls.includes('example')&&model.rows('JUNCTIONS').length===0);record({title:name,nodes:0},'文件接口隔离');
 go(504);click('#open');await tick();A(source===sample&&name==='Brookside.inp');record({title:name,areas:model.rows('SUBCATCHMENTS').length},'文件接口隔离');
 go(505);click('#save');await tick();A(source===savedText&&!dirty&&name==='Checked.inp');record({title:name,exactText:true},'文件接口隔离');
 go(506);await menu('File','print',1);for(let i=0;i<70&&!$('#fp7paperView svg');i++)await tick();A($('#fp7kind').value==='map'&&$('#fp7paperView').childElementCount>0,'print');record({paper:$('#fp7paper').value,kind:$('#fp7kind').value},'预览止步');click('#fp7close');await tick();
 go(508);await menu('Edit','copy');A($('#p7dest')&&$('#p7thumb'));let svgSrc=$('#p7thumb').src;
 A(svgSrc.startsWith('data:image/svg+xml')&&decodeURIComponent(svgSrc).includes('<svg'),'copy svg');
 await $('#p7thumb').decode();A($('#p7thumb').naturalWidth>0);record({width:$('#p7thumb').naturalWidth,format:$('#p7format').value},'预览止步');await close();
 go(558);A($('#browser')&&$('#tree .treebtn'));let shown=$$('#tree [data-sec]').length;click('#moreTypes');A($$('#tree [data-sec]').length>shown);let all=$$('#tree [data-sec]').length;click('#moreTypes');record({shown,all});
 go(509);change('#search','J1');click($$('#tree .item').find(b=>b.textContent.trim()==='J1'));A(state().sel?.id==='J1'&&state().view.x===287);record({object:state().sel.id,center:state().view.x});
 go(559);let total=+$('#tree [data-sec="JUNCTIONS"] small').textContent;A(total===model.rows('JUNCTIONS').length&&$$('#tree .item').length<total);record({filtered:$$('#tree .item').length,groupTotal:total});
 go(562);let old=$$('#notices .err').length;click('#delObj');await tick();A(source===sample&&!$('#dialog').open&&$$('#notices .err').length>old,'reference block');let msg=$('#notices .err:last-child').textContent;
 change('#search','');click('#fit');
 go(561);await menu('Project','create');click('#f7 [data-act="draw:JUNCTIONS"]');A(state().mode==='JUNCTIONS');press(to([363,379]));A(model.rows('JUNCTIONS').length===total+1);let jCreated=state().sel.id;
 record({route:'Project → create → draw:JUNCTIONS',newId:jCreated});
 go(562);click('#delObj');await tick();A($('#removeModelObject').textContent.includes(jCreated));click('#abort');await tick();A(model.rows('JUNCTIONS').length===total+1);await back();record({blocked:msg,cancel:jCreated,restored:true},'引用拦截及取消');
 go(524);let tools=$$('.map-tools button').map(b=>b.id);A(tools.includes('tool-select')&&tools.includes('tool-measure'));record({tools,zoom:$$('.zoompad button').length},'布局');
 go(525);click('#tool-select');hit('JUNCTIONS','J1');A(state().sel?.id==='J1');record({sel:state().sel.id});
 go(547);let modes=[$('#p7length').textContent];click('#p7length');await tick();A(cart.autoLength===true);modes.push($('#p7length').textContent);
 go(526);hit('CONDUITS','P1');await menu('Edit','map7:25');A(state().mode==='vertices');
 const line=state().sel,xy=to(line.center),n=model.rows('VERTICES').length;
 pointer($('#network [data-i="'+line.i+'"] polyline.hot'),'contextmenu',...xy,{button:2});click('#pop button');A(model.rows('VERTICES').length===n+1);
 let dot=$('#network [data-vertex="1"]'),pt=[+dot.getAttribute('cx'),+dot.getAttribute('cy')],before=+model.rows('CONDUITS')[0][3];
 press(pt,pt,dot);dot=$('#network [data-vertex="1"]');press(pt,[pt[0]+13,pt[1]+40],dot);
 let after=+model.rows('CONDUITS')[0][3];A(after>before);click('#undo');await tick();A(model.rows('VERTICES').length===n+1);await back();record({link:'P1',inserted:true,selected:true,dragLength:[before,after],twoUndo:true});
 go(547);click('#p7length');await tick();A(cart.autoLength===false);modes.push($('#p7length').textContent);click('#p7length');await tick();A(cart.autoLength===true);record({modes,dragLength:[before,after]});
 go(527);click('#tool-select');await menu('Edit','map7:26');A(K.D.tool==='poly');change('#m7group','SUBCATCHMENTS');const plot=to(state().base.by.SUBCATCHMENTS[0].center);
 for(const [dx,dy]of [[-14,-15],[17,-15],[17,16],[-14,16]])press([plot[0]+dx,plot[1]+dy]);
 click('#m7done');A(K.D.ring?.length===4&&K.D.hits.length===1,'ring');record({picked:K.D.hits.map(o=>o.id)});click('#m7apply');await tick();
 go(510);await menu('View','map7:45');change('#m7group','SUBCATCHMENTS');A(K.D.hits.length===1,'prev '+K.D.hits.length);click('#m7clear');A(K.D.hits.length===12);change('#m7column','4');change('#m7test','gt');change('#m7value','55');let ids=K.D.hits.map(o=>o.id);
 A(ids.length&&ids.length<12&&ids.join()===model.rows('SUBCATCHMENTS').filter(r=>+r[4]>55).map(r=>r[0]).join(),'impervious >55');record({filter:'impervious >55',ids});click('#m7cancel');await tick();
 go(511);await menu('View','map7:46');const mini=$('#m7overview svg'),mr=mini.getBoundingClientRect(),cx=state().view.x;mini.setPointerCapture=()=>{};
 mini.dispatchEvent(new PointerEvent('pointerdown',{clientX:mr.x+20,clientY:mr.y+33,bubbles:true}));A(state().view.x!==cx);let x2=state().view.x;click('#m7overview button');A(!$('#m7overview'));record({overviewPan:[cx,x2],closed:true});click('#fit');
 go(522);click('#tool-select');press([35,105]);await menu('Tools','map7:88');click('#m7classic');A(!$('#network .pick text')&&+$('#network circle.hot').getAttribute('r')===3,'preset');click('#m7cancel');await tick();A($('#network .pick text'));record({preset:'classic',reverted:true});
 go(528);await menu('View','map7:41');let x1=state().view.x;press([200,180],[250,210]);A(x1!==state().view.x&&source===sample);record({pan:[x1,state().view.x]});click('#tool-select');
 go(529);const z=()=>$('#p7zoom').textContent;click('#zoomIn');A(z()==='130%'&&cart.zoomPercent7()===130);let zin=z();record(zin);
 go(530);click('#zoomOut');A(cart.zoomPercent7()===100);let zout=z();
 const initialPan={...state().view},error=v=>Math.max(...['x','y','zoom'].map(k=>Math.abs(state().view[k]-v[k])));
 let padDrift=0;for(let k=0;k<30;k++){click('#zoomIn');A(z()==='130%');click('#zoomOut');A(z()==='100%');padDrift=Math.max(padDrift,error(initialPan))}
 A(padDrift<1e-9,'pad zoom drift '+padDrift);record({label:zout,cycles:30,maxDrift:padDrift});
 go(531);click('#fit');A(state().view.x===cx&&z()==='100%');record({fit:z(),x:cx});
 go(555);const full={...state().view},wheel=d=>{const b=svg().getBoundingClientRect();svg().dispatchEvent(new WheelEvent('wheel',{clientX:b.left+270,clientY:b.top+290,bubbles:true,cancelable:true,deltaY:d}));pointers++};
 let wheelDrift=0;for(let k=0;k<30;k++){wheel(-120);A(z()==='122%');wheel(120);A(z()==='100%');wheelDrift=Math.max(wheelDrift,error(full))}
 A(wheelDrift<1e-9,'wheel zoom drift '+wheelDrift);wheel(-120);let wheeled=z();A(wheeled==='122%');click('#p7zoom');A(z()==='100%');record({plus:zin,minus:zout,wheel:wheeled,click:z(),wheelCycles:30,maxDrift:wheelDrift});
 go(557);let coords=[];for(let p of [[345,210],[455,498]]){pointer(svg(),'pointermove',...to(p));let label=$('#position').textContent;A(label.replace(/\s+/g,' ')==='X '+p[0]+' Y '+p[1],label);coords.push(label)}record(coords);

 go(532);
 const trace=[];
 for(const [unit,flow,area] of [['Meters','LPS','600 m² (0.06 ha)'],['Feet','CFS','600 ft² (0.013774 ac)'],['Meters','CFS','6458.35 ft²'],['Feet','CMS','55.74 m²'],['Degrees','LPS',null]]){
   load(sample.replace(/Units Meters/i,'Units '+unit).replace(/FLOW_UNITS\s+LPS/,'FLOW_UNITS '+flow));await tick();
   click('#tool-measure');for(let p of [[250,200],[280,200],[280,220],[250,220]])press(to(p));let label=$('#tip').textContent;
   A(label.startsWith('80 ')&&(area?label.includes(area):!label.includes('²')),label);
   press(to([250,200]));A($('#tip').textContent.startsWith('100 ')&&(!area||$('#tip').textContent.includes(area)),'explicit closure');trace.push(label);
 }
 load();await tick();click('#tool-measure');for(let p of [[250,200],[280,220],[280,200],[250,220]])press(to(p));const invalid=$('#tip').textContent;
 A(invalid.includes(tr('自交','Crossed'))&&!invalid.includes('²')&&source===sample,invalid);record({lengthArea:trace,crossed:invalid});click('#tool-select');
 go(533);click('#moreDraw');let more=$$('#pop button').map(b=>b.textContent.trim());A(more.length===5);record({main:tools.filter(s=>s.startsWith('tool-')).length,more,labels:'#layers → #m7tablabel'},'布局');click('#pop button');click('#tool-select');
 const extras=['DIVIDERS','PUMPS','ORIFICES','WEIRS','OUTLETS'],keys=['RAINGAGES','SUBCATCHMENTS','JUNCTIONS','OUTFALLS','DIVIDERS','STORAGE','CONDUITS','PUMPS','ORIFICES','WEIRS','OUTLETS','LABELS'];
 for(const [i,key]of keys.entries()){
  go(534+i);const initial=model.rows(key).length;let selector='#tool-'+key;
  if(key==='LABELS'){
    click('#layers');click('#pop button');click('#m7tablabel');change('#m7noteText',tr('北庭','North yard'));click('#m7pin');press(to([354,380]));click('#m7writeNote');await tick();selector='#layers → #m7tablabel → #m7pin → #m7writeNote'
  }else{
    if(extras.includes(key)){click('#moreDraw');selector='#pop button[data-i="'+extras.indexOf(key)+'"]'}
    click(selector);A(state().mode===key,key);
    if(key==='SUBCATCHMENTS'){
       for(let p of [[320,381],[360,381],[360,401],[320,401]])press(to(p));click('#closePoly')
    }else if(linkSecs.includes(key)){
       hit('JUNCTIONS','J1');press(to([350,430]));hit('JUNCTIONS','J2')
    }else press(to([354,380]));
  }
  const row=model.rows(key).at(-1),id=row?.[0];
  A(model.rows(key).length===initial+1,key+' new row '+JSON.stringify(row));
  const fields=part=>model.rows(part).filter(r=>r[0]===id);
  let detail={selector,id,section:key,count:initial+1,sourceRestored:true};
  if(key==='SUBCATCHMENTS'){
    A(row[1]==='RG1'&&state().base.nodes.has(row[2])&&Math.abs(+row[3]-.08)<.00001,'sub '+JSON.stringify(row));
    A(fields('POLYGONS').length===4&&fields('INFILTRATION').length===1&&fields('SUBAREAS').length===1);Object.assign(detail,{area_ha:+row[3],gage:row[1],outlet:row[2],points:4})
  }else if(linkSecs.includes(key)){
    let v=fields('VERTICES');A(row[1]==='J1'&&row[2]==='J2'&&v.length===1&&+v[0][1]===350&&+v[0][2]===430,'link '+JSON.stringify(v));
    if(key==='CONDUITS')A(Math.abs(+row[3]-Math.hypot(63,66)-Math.hypot(105,68))<.00001,'length');
    let xs=fields('XSECTIONS');A(xs.length===Number(['CONDUITS','ORIFICES','WEIRS'].includes(key)),'xsection');
    Object.assign(detail,{from:row[1],to:row[2],bend:v[0].slice(1),shape:xs[0]?.[1]||null})
  }else{
    let xy=key==='LABELS'?row.slice(0,2):fields(key==='RAINGAGES'?'SYMBOLS':'COORDINATES')[0]?.slice(1);
    A(xy&&+xy[0]===354&&+xy[1]===380,JSON.stringify(xy));detail.xy=xy;
    if(key==='LABELS'){A(row[2].includes(tr('北庭','North yard'))&&$('#network [data-note7]'));detail.text=row[2];delete detail.id}
  }
  if(key!=='LABELS'){A(state().base.by[key].some(o=>o.id===id&&o.center),'map geometry');A(+$('#tree [data-sec="'+key+'"] small').textContent===initial+1,'tree count')}
  await back();A(model.rows(key).length===initial);record(detail);
 }
 go(549);let offset=+model.rows('CONDUITS')[0][5];click('#p7offset');pop('ELEVATION');await tick();click('#p7commit');await tick();let elevation=+model.rows('CONDUITS')[0][5];A(Math.abs(elevation-18.8-offset)<1e-6&&Object.fromEntries(model.rows('OPTIONS')).LINK_OFFSETS==='ELEVATION','offset '+elevation);
 click('#p7offset');pop('DEPTH');await tick();click('#p7commit');await tick();A(+model.rows('CONDUITS')[0][5]===offset);record({offset,elevation,restored:true});
 go(551);let applied=[];for(let u of ['CMS','CFS','GPM','MGD','MLD','LPS']){
    click('#p7flow');pop(u);await tick();click('#p7commit');await tick();A(Object.fromEntries(model.rows('OPTIONS')).FLOW_UNITS===u&&$('#p7flow').textContent.includes(u));applied.push(u)
 }record({applied});load();await tick();
 go(553);const init=$('#status strong').textContent.trim();click('#status strong');A($('#f7').dataset.page==='status7');await close();
 go(513);click('#run');await tick(185);A(meta?.n===47&&!running&&inFlight.includes(tr('计算中','Computing')),'results '+inFlight+' '+meta?.n+' '+running);record({periods:meta.n,step:meta.step,index:cart.index+1},'实算结果回放');
 go(553);let ready=$('#status strong').textContent.trim();A(ready!==init);click('#status strong');A($('#f7').dataset.page==='status7'&&$('#f7 .f7pane').textContent.length>50);await close();
 go(515);await menu('Report','tab:report');await tick(70);A(page==='results'&&$('#workspace').textContent.includes('5.1.010'),'status report');record({solver:'5.1.010',textLength:$('#workspace').textContent.length});
 const exitPlots=async()=>{click('[data-p7="exit"]');await tick(75)};
 for(let [n,kind]of [[516,'profile'],[517,'line'],[518,'object']]){
   go(n);await menu('Report','plots:'+kind);await tick(100);
   let panel=$('.fp7panel[data-type="'+kind+'"]');A(panel,'plot '+kind);
   if(kind==='object'){let rows=panel.querySelectorAll('tbody tr').length;A(rows===47,'rows '+rows);record({type:kind,rows})}
   else{let fig=panel.querySelector('.rs-chart svg');A(fig&&!/NaN|Infinity/.test(fig.outerHTML),'SVG');record({type:kind,vectors:fig.querySelectorAll('path,circle,line').length})}
   await exitPlots()
 }
 go(519);await menu('Report','tab:scatter');await tick(80);const dots=$$('#workspace .rs-chart circle').length;A(dots>0,'scatter');record({dots});
 go(520);await menu('Report','analytics:events');await tick(100);let data=$('#fa7content');A(data&&data.textContent.length>50,'statistics '+$('#fa7alert')?.textContent);const reportText=data.textContent.length;click('#flow7analytics [data-view="table"]');await tick(60);let tableRows=$$('#fa7table tbody tr').length;A(tableRows>0,'stats event table');record({reportText,tableRows});click('#fa7close');await tick();
 go(523);await menu('Window','plots:tile');await tick(100);const boxes=()=>$$('.fp7panel').map(el=>{let r=el.getBoundingClientRect();return [r.left,r.top,r.width,r.height]});
 const tiled=boxes();A(tiled.length===2);click('[data-p7="cascade"]');await tick(70);const cascade=boxes();A(JSON.stringify(cascade)!==JSON.stringify(tiled));click('[data-p7="tile"]');await tick(70);A(JSON.stringify(boxes())===JSON.stringify(tiled));record({tiled,cascade});await exitPlots();
 click('#nav-map');await tick();go(553);click('#tool-JUNCTIONS');press(to([354,380]));await tick();let changed=$('#status strong').textContent.trim();A(!meta&&changed===init);await back();record({init,inFlight,ready,changed,clickReport:true});
 check(560,{controls:$$('#browser button:not(.treebtn)').map(b=>b.id),linked:['#delObj','Project → create']},'布局');
 for(const id of [507,512,514,521,546,548,550,552,554,556])check(id,{separator:true,standardSeparators:$$('#tools .line').length,statusItems:$$('#status > *').length},'原布局分隔符');
 A(Object.keys(caseRows).length===60,'missing row');
 A(!apiCalls.length,'unexpected API '+apiCalls);A(!problem.length);
 window.results7={lang,rows:caseRows,count,clicks,pointers,width:innerWidth,height:innerHeight,calls:[...new Set(calls)]}
}
"""
def page():
    html=host.make_page().split('<script>'+host.CHECK)[0]
    page_scripts=['catalog7','workspace7','mapstudio7','print7','observations','figures7','results','plots7','analytics7']
    extra=['window.HelpDesk7={browse(){}};window.actual='+json.dumps(fixture(),ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';']
    extra.extend(read(UI/(f+'.js')) for f in page_scripts)
    text=html+''.join('<script>'+s+'</script>' for s in [*extra,CHECK])+'</body></html>'
    print('Page bytes',len(text.encode('utf8')),flush=True)
    return text

def main():
    cases=[('zh',1450,890,'tools'),('en',1330,830,'tools')]
    thread=host.Thread(host.ThreadStart(lambda:host.run(prefix='tools71-',cases=cases,source_factory=page,bind=bind)))
    thread.SetApartmentState(host.ApartmentState.STA);thread.Start();thread.Join(95000)
    data=host.results
    if len(data)!=2 or any('error' in d for d in data):
        for d in data:print(json.dumps({k:v for k,v in d.items() if k!='rows'},ensure_ascii=False))
        sys.exit(1)
    source=list(csv.reader(AUDIT.read_text('utf-8-sig').splitlines()))
    records=[]
    for row in source:
        if not row[0].isdigit() or not 503<=int(row[0])<=562:continue
        cases2=[s['rows'][row[0]] for s in data]
        assert cases2[0]['kind']==cases2[1]['kind']
        records.append(dict(row=int(row[0]),control=row[5],hint=row[8],kind=cases2[0]['kind'],zh=cases2[0]['data'],en=cases2[1]['data']))
    assert [r['row'] for r in records]==list(range(503,563))
    evidence={'schema':'Flowline.toolbar/1','scope':'离线隐藏 WebView2 中英双语组件实测。控件通过 DOM 点击和合成指针事件驱动，文件对话框和模拟边界从 Brookside 实例回放，不实发打印或剪贴板，不删除对象。布局行不声称与原始工具栏位置一致。','input':HASHES,
       'cases':[{k:v for k,v in d.items() if k!='rows'}for d in data],'rows':records}
    OUTPUT.write_text(json.dumps(evidence,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
    print(evidence['cases'],len(records),OUTPUT.name)
if __name__=='__main__':main()
