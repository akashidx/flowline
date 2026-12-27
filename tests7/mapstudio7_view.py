"""Hidden component checks, no remote app control. --solve uses verified project CLI for the result slice."""
from pathlib import Path
import json,sys,tempfile
import map7_view as host
from map7_view import UI,ROOT,APP,read
sys.path.insert(0,str(APP))
from results import Out
from channel7_probe import probe

def fixture():
    if '--solve' in sys.argv:
        path=Path(tempfile.mkdtemp(prefix='map-solver-',suffix='.local',dir=ROOT))
        rpt=probe(path,'fresh',read(APP/'examples/Brookside.inp'))
        assert '5.1.010' in rpt and 'ERROR ' not in rpt
        print('Live CLI:',path.name)
        f=path/'fresh'
    else:
        f=sorted(ROOT.glob('map-solver-*.local/fresh'), key=lambda p:p.stat().st_mtime)[-1]
    out=Out(f/'model.out')
    assert out.meta['version']==51000 and '5.1.010' in (f/'model.rpt').read_text('latin1')
    data={f'{k}/{n}/{i}':out.slice(n,k,i) for k in ('sub','node','link') for n in (0,1) for i in range(len(out.meta['vars'][k]))}
    return 'window.actual='+json.dumps(dict(meta=out.meta,series=data,report=(f/'model.rpt').read_text('latin1')))+';'

CHECK=r"""
window.testMap=async function(language,show){
 let count=0,expected='',done=new Set(),log=[],savedImg;
 const $m=id=>document.getElementById('m7'+id);
 const A=(x,k='')=>{if(!x||problem.length)throw Error([count,expected,k,problem.join(' '),$m('status')?.textContent,$('#notices').lastElementChild?.textContent].join(' '));count++};
 const change=(id,v)=>{const el=$m(id);A(el&&!el.disabled,id);if(el.type==='checkbox')el.checked=v;else{el.value=v;A(el.value===String(v),id+' '+v)}el.dispatchEvent(new Event('input',{bubbles:true}))};
 const click=id=>{const b=$m(id);A(b&&!b.disabled,'click '+id);b.click()};
 const step=()=>new Promise(r=>setTimeout(r,40));
 const nav=id=>{expected='route '+id;done.add(id);const r=Flow7Map.route(id);A(r!==false);return r};
 const state=()=>cart.access7(),K=Flow7Map.kit,svg=()=>$('#network');
 const layout=()=>{for(const s of ['#dialog.m7','.m7body','.m7map','#m7side','.m7tools','#dialog.m7 header','#dialog.m7 footer']){
    const x=$(s);A(x&&x.clientWidth>0&&x.scrollWidth<=x.clientWidth+3,s+' '+x?.scrollWidth+'/'+x?.clientWidth)
 }};
 const close=(action='cancel')=>{layout();click(action);A(!$('#dialog').open&&$('#mapView #network'))};
 const canvas=document.createElement('canvas');canvas.width=20;canvas.height=30;
 const img={px:20,py:30,src:canvas.toDataURL()};
 window.api=async(method,args)=>{
   log.push(method);
   if(method==='background')return img.src;
   if(method==='mapio7'){
     if(args.op==='image')return {...img,token:'Demo map.png',relative:true};
     if(args.op==='save'){savedImg=args.map;return {name:'Demo.flmap'}}
     if(args.op==='open')return {...img,...savedImg}
   }
   if(method==='slice'){
     const r=actual.series[args.kind+'/'+args.index+'/'+args.var];
     if(!r)throw Error('missing result slice');return r
   }
   return null
 };
 const sampleLabel='\n[LABELS]\n245  148  "Field One"  J1  "Arial"  11  1  0\n200  410  "Field Two"  "" "Calibri"  15  0  1\n[TAGS]\nSUBCATCH S1 ACTIVE\nLINK P1 ACTIVE\n';
 const load=(text=sample+sampleLabel)=>applyData({text,name:'Brookside.inp',path:''});
 const pointer=(el,type,x,y,opts={})=>{
   const b=svg().getBoundingClientRect();
   svg().setPointerCapture=()=>{};
   el.dispatchEvent(new PointerEvent(type,{bubbles:true,cancelable:true,clientX:b.left+x,clientY:b.top+y,button:0,pointerId:9,...opts}))
 };
 const pressing=(el,p,end=p)=>{
   pointer(el,'pointerdown',...p);if(end!==p)pointer(svg(),'pointermove',...end,{buttons:1});pointer(svg(),'pointerup',...end)
 };
 lang=language;load();await step();nav(174);
 A(state().base.items.length>30);
 nav(24);A(state().mode==='select');
 const scale=state().view.zoom;nav(42);A(state().view.zoom>scale);nav(43);A(Math.abs(state().view.zoom-scale)<1e-6);
 nav(41);const cx=state().view.x,original=source;
 pressing($('#network g.pick polygon'),[110,130],[190,151]);A(state().view.x!==cx&&source===original);
 nav(44);A(Math.abs(state().view.x-cx)<1e-6);nav(24);
 for(const [i,k] of ['gages','areas','points','links','labels','background'].entries()){
   const before=state().show[k];nav(48+i);A(before!==state().show[k]);nav(123+i);A(before===state().show[k])
 }
 nav(46);const mini=$('#m7overview svg');A(mini&&mini.querySelector('rect'));
 mini.setPointerCapture=()=>{};const mr=mini.getBoundingClientRect();
 mini.dispatchEvent(new PointerEvent('pointerdown',{clientX:mr.x+20,clientY:mr.y+33,bubbles:true}));
 A(state().view.x!==cx);nav(177);A(!$('#m7overview'));nav(44);
 const legacy=nav(36);await step();A($('#bg0')&&$('#ok'));$('#ok').click();await legacy;A(!!state().bg);
 nav(40);A(state().bg.watermark&&+$('#network image').getAttribute('opacity')<.4);
 nav(38);A(K.D.tool==='move');const old=state().bg.x;pressing(svg(),[193,135],[246,121]);A(state().bg.x!==old);close();A(state().bg.x===old);
 nav(39);click('bgFit');A(Number($m('b0').value)===state().base.bounds[0]);close('apply');
 nav(143);click('box7');click('packSave');await step();A(savedImg.unit==='METERS'&&savedImg.watermark);close();
 nav(37);A(!state().bg);
 nav(144);click('packOpen');await step();A(state().bg.watermark);click('link7');await step();A(state().bg.token==='Demo map.png');click('commitBg');A(!!K.D&&$m('status').classList.contains('bad'));
 change('consent7',true);click('commitBg');A(!K.D&&model.rows('BACKDROP')[0][1]==='"Demo map.png"');
 nav(34);change('b0',-10);click('showResize');A(!!$m('confirmResize'));click('confirmResize');A(!K.D&&+model.rows('MAP')[0][1]===-10);await historyStep(true);
 nav(172);change('units','Degrees');click('writeBox');A(!K.D&&!K.units(model).ratio);
 A(Flow7Map.route(103)===false&&!cart.autoLength,'unprojected');await historyStep(true);nav(103);A(cart.autoLength===true&&$('#p7length').textContent.endsWith(tr('开','On')),'status ON');
 const find=(s,i=0)=>state().base.by[s][i];
 state().select(find('CONDUITS'));nav(25);A(state().mode==='vertices');
 const line=state().sel,xy=state().transform().to(line.center),n=model.rows('VERTICES').length;
 const el=()=>$('#network [data-i="'+line.i+'"] polyline.hot');
 pointer(el(),'contextmenu',...xy,{button:2});A($$('#pop button').length>=3);$('#pop button').click();done.add(135);
 A(model.rows('VERTICES').length===n+1,'vertex insert');const r0=+model.rows('CONDUITS')[0][3];
 let dot=$('#network [data-vertex="1"]'),p=[+dot.getAttribute('cx'),+dot.getAttribute('cy')];
 pressing(dot,p,[p[0]+80,p[1]+64]);A(+model.rows('CONDUITS')[0][3]!==r0&&$('#p7length').textContent.endsWith(tr('开','On')),'length updated');
 dot=$('#network [data-vertex="1"]');p=[+dot.getAttribute('cx'),+dot.getAttribute('cy')];
 pressing(dot,p);nav(136);A(model.rows('VERTICES').length===n);nav(137);A(state().mode==='select');
 nav(120);const area=find('SUBCATCHMENTS'),poly=$('#network [data-i="'+area.i+'"] polygon');
 pressing(poly,state().transform().to(area.center));nav(135);A(state().sel.pts.length===area.pts.length+1);
 nav(137);nav(104);A(cart.autoLength===false&&$('#p7length').textContent.endsWith(tr('关','Off')),'status OFF');
 load();await step();nav(26);A(K.D.tool==='poly');const plot=state().transform().to(find('SUBCATCHMENTS').center);
 for(const [dx,dy]of [[-14,-15],[17,-15],[17,16],[-14,16]])pressing(svg(),[plot[0]+dx,plot[1]+dy]);
 click('done');A(K.D.ring?.length===4&&K.D.hits.length===1,'ring');close('apply');
 nav(45);A(K.D.hits.length===1);click('clear');A(K.D.hits.length===12);close('apply');
 nav(27);A(K.D.all&&K.D.highlight);close('apply');
 nav(31);A($m('edit').open);change('tags','ACTIVE');A(K.D.hits.length===1);change('field','4');change('op','set');change('arg','46');click('preview');A(!$m('commit').disabled);click('commit');A(model.rows('SUBCATCHMENTS')[0][4]==='46');
 nav(159);A($m('edit').open);change('tags','ACTIVE');change('related7','INFILTRATION');
 const beforeSoil=model.rows('INFILTRATION').map(r=>+r[1]);change('relatedArg','0');click('relatedReview');A($m('relatedApply').disabled&&$m('status').classList.contains('bad'));
 change('relatedOp','mul');change('relatedArg','1.2');click('relatedReview');A(!$m('relatedApply').disabled);click('relatedApply');
 A(!K.D&&model.rows('INFILTRATION').every((r,i)=>Math.abs(+r[1]-beforeSoil[i]*(i===0?1.2:1))<1e-8),'tagged soil');
 nav(159);change('related7','SUBAREAS');change('relatedColumn',6);change('relatedArg','PERVIOUS');click('relatedReview');A(!$m('relatedApply').disabled);
 change('tags','ACTIVE');A($m('relatedApply').disabled,'stale affiliated rows');close();
 nav(192);change('group','CONDUITS');change('column','node');change('test','is');change('value','J1');A(K.D.hits.length>0&&K.D.hits.every(o=>o.r.slice(1,3).includes('J1')));close();
 nav(32);change('delnode',true);click('reviewDel');A(!$m('confirmDel')&&$m('status').classList.contains('bad'));close();
 nav(158);change('delsub',true);change('dellink',true);change('matchsub','ACTIVE');change('matchlink','ACTIVE');
 A(K.D.hits.length===2);click('reviewDel');A($m('confirmDel'));click('confirmDel');A(!K.D&&model.rows('TAGS').length===0&&model.rows('CONDUITS').length===10&&model.rows('SUBCATCHMENTS').length===11);
 await historyStep(true);A(model.rows('TAGS').length===2);
 nav(165);change('notesList','0');click('copy7');change('notesList','1');click('paste7');click('writeNote');A(model.rows('LABELS')[1].slice(0,8).join(' ')==='200 410 "Field Two" "" "Arial" 11 YES NO',JSON.stringify(model.rows('LABELS')[1]));
 const labelPt=state().transform().to([200,410]);pressing($('#network [data-note7="1"]'),labelPt,[labelPt[0]+18,labelPt[1]+30]);A(+model.rows('LABELS')[1][0]>200&&+model.rows('LABELS')[1][1]<410);await historyStep(true);
 nav(88);click('classic');A(!$('#network .pick text')&&+$('#network circle.hot').getAttribute('r')===3);close();
 nav(134);change('arrowZoom',201);change('labelZoom',201);A(!$('#network [data-note7]')&&!$('#network .pick polyline.hot + path'));change('labelZoom',20);A($$('#network [data-note7]').length===2);change('notationClear',false);close('apply');
 nav(175);change('marker',14);change('snap',11);change('linkBorder',true);change('arrows','fancy');A($('#network .pick rect[width="28"]'));close('apply');
 load(sample);runData=actual;meta=actual.meta;navigate('map');await step();A($('#modelTime'));
 for(let i=0;i<4;i++){nav(55+i);A($$('#network [data-f7legend]').length===i+1)}
 for(let i=0;i<4;i++){nav(130+i);A($$('#network [data-f7legend]').length===3-i)}
 for(let i=0;i<3;i++){
   nav(60+i);A(K.D.kind7===['sub','node','link'][i]);change('axis7','v'+[4,0,0][i]);await step();
   click('autos7');change('ramp7',i+1);A($m('lim70').value!==''&&$m('ink70').value!=='#0000ff','cuts');close('apply')
 }
 pointer($('#network [data-f7legend=sub]'),'dblclick',16,18);A(!$('#network [data-f7legend=sub]'));nav(55);A(!!$('#network [data-f7legend=sub]'));
 nav(148);const c=$m('ink74').value;click('invert7');A($m('ink70').value===c);close('apply');
 nav(167);change('which7','link');change('lim70',100000000);A(!!K.D.issue);click('apply');A(K.D);click('reset7');A(!K.D.issue);
 change('which7','time');change('show7time',true);change('elapsed7',false);
 const clock575=()=>$('#modelTime').textContent.trim();
 A(clock575()==='2024-07-16 08:05:00','saved calendar T1 '+clock575());
 change('elapsed7',true);close('apply');
 A(!$('#modelTime').hidden&&clock575()===tr('经过 ','Elapsed ')+'0 d 00:05:00','elapsed T1 '+clock575());
 A($('#network [data-f7legend=time]').textContent.includes('00:05:00'));A($$('#network [data-f7legend]').length===4);
 const card=$('#network [data-f7legend=node]'),ox=+card.dataset.x;pressing(card,[ox+15,94],[ox+70,179]);A(+$('#network [data-f7legend=node]').dataset.x!==ox);
 $('#timeSlider').value=1;$('#timeSlider').dispatchEvent(new Event('input'));await step();A($('#network [data-f7legend=time]').textContent.includes('00:10:00'));
 A(!$('#modelTime').hidden&&clock575()===tr('经过 ','Elapsed ')+'0 d 00:10:00','elapsed T2 '+clock575());
 nav(167);change('which7','time');change('elapsed7',false);close('apply');
 A(clock575()==='2024-07-16 08:10:00'&&$('#network [data-f7legend=time]').textContent.includes(clock575()),'saved calendar T2 '+clock575());
 nav(167);change('which7','time');change('elapsed7',true);close('apply');
 A(clock575()===tr('经过 ','Elapsed ')+'0 d 00:10:00','restore elapsed T2');
 nav(60);const palette=$m('ink70').value;click('store7');A(!K.D&&source.startsWith(';@Flowline.Map7 ')&&source.split(/\r?\n/).every(l=>l.length<200),'view save');
 const saved=source;load(saved);A($$('#network [data-f7legend]').length===3,'restore');nav(60);A($m('ink70').value===palette);close();
 load(sample);A(!$('#network [data-f7legend]'),'project isolation');
 load(saved);runData=actual;meta=actual.meta;navigate('map');await step();A($$('#network [data-f7legend]').length===4);
 if(show==='legend')nav(60);if(show==='labels')nav(165);
 await step();A(!problem.length,'page errors');if(show==='map')await new Promise(r=>setTimeout(r,8000));
 window.results7={lang,show,count,view:language==='zh'&&show==='legend'?saved:'',ids:[...done].sort((a,b)=>a-b),engine:'5.1.010',out_version:actual.meta.version,slices:log.filter(k=>k==='slice').length};
}
"""
def make_page():
    page=host.make_page().split('<script>'+host.CHECK)[0]
    return page+'<script>'+read(UI/'mapstudio7.js')+'</script><script>'+data+CHECK+'</script></body></html>'

if __name__=='__main__':
    data=fixture()
    cases=[('zh',1390,860,'legend'),('en',1030,710,'map'),('zh',1150,770,'labels')]
    n=len(cases)
    def call():host.run(prefix='map-studio-',cases=cases,source_factory=make_page)
    thread=host.Thread(host.ThreadStart(call));thread.SetApartmentState(host.ApartmentState.STA)
    thread.Start();thread.Join(95000)
    for r in host.results:
        text=r.pop('view','')
        if not text:continue
        if '--solve' in sys.argv:
            out=Path(tempfile.mkdtemp(prefix='map-view-proof-',suffix='.local',dir=ROOT))
            rpt=probe(out,'saved',text);assert 'ERROR ' not in rpt
            actual=Out(out/'saved/model.out')
            original=json.loads(data[len('window.actual='):-1])
            assert original['series']=={f'{k}/{n}/{i}':actual.slice(n,k,i) for k in ('sub','node','link') for n in (0,1) for i in range(len(actual.meta['vars'][k]))}
            r['verified_inp']=out.name
    print(json.dumps(host.results,ensure_ascii=True))
    if len(host.results)!=n or any('error' in r for r in host.results):sys.exit(1)
