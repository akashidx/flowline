"""Exercise the Group Editor in a hidden offline component, not a user browser.
Run from flowline7 with ../py7/Scripts/python.exe -B -X utf8 tests7/mapgroup7_view.py --preview --solve
Original captures and project samples are read only. Only --solve invokes the SHA-pinned 5.1.010 CLI.
"""
import json, sys, tempfile
import map7_view as host
from mapstudio7_view import CHECK as common
from channel7_probe import probe

CHECK=common.split(' lang=language;load();')[0]+r"""
 lang=language;
 const S='SUBCATCHMENTS',I='INFILTRATION',J='JUNCTIONS',C='CONDUITS',X='XSECTIONS',T='STORAGE';
 const basic=sample.replace('[RAINGAGES]','[RAINGAGES]\nRG2   INTENSITY  0:10  1.0  TIMESERIES  Storm')
  .replace('J1  18.8  3  0  0  0','J1  18.8  3  0  0  0 ; retain example comment')
  .replace('[JUNCTIONS]','[STORAGE]\nJ1  18.8  3  0  FUNCTIONAL 0 0 32 0 0.5\n[CURVES]\nSTORE1 STORAGE 0 30\nSTORE1 3 36\n[JUNCTIONS]')
  .replace('J1  18.8  3  0  0  0 ; retain example comment','; retain example comment')+sampleLabel+'SUBCATCH S2 ACTIVE\nNODE J1 ACTIVE\nNODE J2 ACTIVE\n';
 const value=(s,n,i)=>model.rows(s)[n][i],row0=(s,i)=>value(s,0,i);
 const next=(n,h,again=false)=>{
   A(!K.D&&$('dialog.m7again[open]'), 'confirmation');
   A($m('againTitle').textContent.includes(n+' / '+h),'changed count '+n+'/'+h);
   click(again?'continue':'finish');A(!!K.D===again,'continue')
 };
 const ok=(n,h,again=false)=>{click('bpreview');A(!$m('bapply').disabled,'preview allowed');click('bapply');next(n,h,again)};
 const bad=()=>{const prev=source;click('bpreview');A($m('bapply').disabled&&$m('status').classList.contains('bad')&&prev===source,'invalid preview')};
 const active=()=>{change('blimit',true);A(K.D.hits.length===0);change('btag','ACTIVE')};
 const c=(field,value,op='set')=>{change('bfield',field);change('bop',op);change('barg',value)};
 const ring=()=>{
   const plot=state().transform().to(state().base.by[S][0].center);
   for(const [dx,dy]of [[-14,-15],[17,-15],[17,16],[-14,16]])pressing(svg(),[plot[0]+dx,plot[1]+dy]);
   return plot
 };
 load(basic);await step();nav(26);ring();
 $('#dialog').dispatchEvent(new Event('cancel',{cancelable:true}));A(K.D.tool==='pan'&&!K.D.sketch&&!K.D.ring,'esc');
 click('poly');ring();$('#dialog').dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true,cancelable:true}));
 A(K.D.ring?.length===4&&K.D.hits.length===1,'enter region');click('clear');
 click('poly');const plot=ring();pointer(svg(),'contextmenu',...plot,{button:2});
 A(K.D.ring?.length===4&&K.D.hits.length===1,'right-click region');click('batchopen');layout();
 A($m('bfamily').value===S&&K.D.hits.length===1);c(S+'4',110);bad();c(S+'4',37);ok(1,1,true);
 A(row0(S,4)==='37'&&K.D.ring?.length===4&&K.D.hits.length===1);c(S+'4',4,'add');ok(1,1);
 A(row0(S,4)==='41');await historyStep(true);A(row0(S,4)==='37');await historyStep(true);A(source===basic);
 nav(27);close('apply');nav(31);
 A($m('bfamily').options.length===5&&[...$m('bfamily').options].every(i=>!i.disabled));
 c(S+'1','RG2');A($m('bop').options.length===1);ok(12,12,true);
 A(model.rows(S).every(r=>r[1]==='RG2'));active();A(K.D.hits.length===2);
 c(S+'4',25);ok(1,2,true);A(row0(S,4)==='25'&&value(S,1,4)==='25');
 change('bfamily',I);layout();A(K.D.hits.length===2&&$m('blimit').checked);
 c(I+'1',3);bad();c(I+'1',1.5,'mul');click('bpreview');change('btag','missing');A($m('bapply').disabled);bad();
 change('btag','active');ok(2,2,true);A(row0(I,1)==='105'&&value(I,2,1)==='70');
 change('bfield',I);A($m('bop').options.length===1);[94,5,3.5,4,0].forEach((x,i)=>change('bg'+i,x));
 ok(2,2,true);A(row0(I,1)==='94'&&value(I,1,3)==='3.5');
 change('bfamily',J);A(K.D.hits.length===1);c(J+'3',12);bad();c(J+'3',.2);ok(1,1,true);
 change('bfamily',T);change('bfield',T);change('bshape','TABULAR');change('bcurve','STORE1');ok(1,1,true);
 A(model.rows(T)[0].slice(4).join(' ')==='TABULAR STORE1 0 0.5','shift tabular tail');c(T+'9',.4);ok(1,1,true);
 change('bfield','seep');[30,4,1.5].forEach((x,i)=>change('bg'+i,x));bad();change('bg2',.24);ok(1,1,true);
 change('bfield',T);[0,0,33].forEach((x,i)=>change('bg'+i,x));ok(1,1,true);
 A(model.rows(T)[0].slice(4).join(' ')==='FUNCTIONAL 0 0 33 0 0.4 30 4 0.24','shift functional tail');
 change('bfamily',C);c(C+'5',-.3);bad();c(C+'4',1.1,'mul');ok(1,1,true);
 A(Math.abs(+row0(C,4)-.0143)<1e-9);c('LOSSES1',.05);ok(1,1,true);
 A(row0('LOSSES',1)==='0.05');change('bfield',X);change('bshape','RECT_CLOSED');change('bg0',.75);change('bg1',0);bad();change('bg1',.85);ok(1,1,true);
 A(model.rows(X)[0].join(' ')==='P1 RECT_CLOSED 0.75 0.85 0 0 1');
 c('tag','Pipe 01');ok(1,1,true);A(K.D.hits.length===0);change('btag','pipe 01');A(K.D.hits.length===1,'quoted tag');
 c('tag','fresh;port');bad();A(source.includes('; retain example comment'));
 click('batchclose');close('apply');const edited=source;
 for(const [method,soil] of [['GREEN_AMPT',[28,8,.3]],['CURVE_NUMBER',[72,0,3]]]){
   const project=basic.replace('INFILTRATION         HORTON','INFILTRATION         '+method).replace(/\[INFILTRATION\][^[]+/,s=>s.replace(/^S\d+ .+$/gm,r=>r.split(/\s+/)[0]+' '+soil.join(' ')));
   load(project);await step();nav(159);change('bfamily',I);active();
   change('bfield',I);change('bg0',method==='GREEN_AMPT'?26:75);change('bg1',method==='GREEN_AMPT'?7:2);
   if(method==='GREEN_AMPT'){change('bg2',1.1);bad();change('bg2',.27)}
   ok(2,2);A(row0(I,3)===(method==='GREEN_AMPT'?'0.27':'2'));if(method==='CURVE_NUMBER')A(row0(I,2)==='0');
 }
 load(basic);await step();nav(159);change('bfamily',I);active();c(I+'1',1.2,'mul');click('bpreview');
 $m('barg').value='2';const before=source;click('bapply');A(before===source&&$m('status').classList.contains('bad'),'unsignalled edit');
 c(I+'1',1.2,'mul');click('bpreview');layout();
 if(show==='shape'){change('bfamily',C);change('bfield',X);change('bshape','TRAPEZOIDAL');[.8,1,2,2].forEach((v,i)=>change('bg'+i,v));click('bpreview');layout()}
 if(show==='again')click('bapply');
 if(show==='again'||show==='soil')await new Promise(r=>setTimeout(r,3450));
 await step();A(!problem.length);
 window.results7={lang,count,show,ids:[...done],edited:language==='zh'&&show==='soil'?edited:''}
}
"""
def page():
    return host.make_page().split('<script>'+host.CHECK)[0]+'<script>'+host.read(host.UI/'mapstudio7.js')+'</script><script>'+CHECK+'</script></body></html>'
if __name__=='__main__':
    cases=[('zh',1390,860,'soil'),('en',1050,740,'shape'),('zh',1180,780,'again')]
    n=len(cases)
    thread=host.Thread(host.ThreadStart(lambda:host.run(prefix='map-group-',cases=cases,source_factory=page)))
    thread.SetApartmentState(host.ApartmentState.STA);thread.Start();thread.Join(95000)
    for r in host.results:
        text=r.pop('edited',None)
        if text and '--solve' in sys.argv:
            out=host.Path(tempfile.mkdtemp(prefix='map-group-solve-',suffix='.local',dir=host.ROOT))
            report=probe(out,'edited',text)
            errors=[s.strip() for s in report.splitlines() if 'ERROR ' in s]
            if errors or '5.1.010' not in report:r['error']=errors[:4] or ['version']
            r['solver']=out.name
    print(json.dumps(host.results,ensure_ascii=True))
    if len(host.results)!=n or any('error' in r for r in host.results):sys.exit(1)
