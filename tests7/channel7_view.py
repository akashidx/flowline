"""Verify the application component in its own hidden offline WebView2 control."""
from pathlib import Path
import map7_view as harness
from map7_view import UI,read
CHECK=r"""
window.testMap=async function(language,show){
 let count=0;
 const get=k=>document.getElementById('ch7'+k), tick=()=>new Promise(r=>setTimeout(r,50));
 const assert=(v,label)=>{if(!v||problem.length)throw Error([label,get('msg')?.textContent,problem.join(' ')].join(' '));count++};
 const click=k=>{assert(get(k)&&!get(k).disabled,k);get(k).click()};
 const change=(k,v)=>{let el=get(k);el.value=v;el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))};
 const layout=()=>{for(const sel of ['#dialog.ch7','.ch7main','.ch7right','.ch7chart','.ch7survey','#ch7settings','#ch7stats','#dialog.ch7 header','#dialog.ch7 footer']){
  let el=$(sel);assert(el.clientWidth>0&&el.scrollWidth<=el.clientWidth+2,sel+' '+el.clientWidth+'/'+el.scrollWidth)
 }};
 const open=()=>assert(Flow7Channel.open()&&get('graph').querySelector('svg'),'open');
 window.api=async()=>null;
 lang=language;applyData({text:sample,name:'Brookside.inp',path:''});await tick();
 open();layout();
 assert(get('body').rows.length===10,'template');change('id','test bad');assert(get('save').disabled,'invalid id');change('id','River7');
 change('left','0');change('right','9');change('width','2');change('nm','0.031');change('depth',1000);
 change('bind','P1');assert(get('save').disabled&&!get('confirmWrap').hidden,'confirm required');click('confirm');
 get('body').rows[1].querySelector('input').focus();click('add');assert(get('body').rows.length===11,'insert');click('remove');
 click('paste');assert(get('save').disabled,'paste edits');
 change('raw','0 3\n2 2\n3 0\n5 0\n6 2\n8 3\n9 4');click('adopt');
 assert(get('body').rows.length===7,'table');assert(get('stats').textContent.includes('41'),'cross section area');
 click('see');assert(get('records').textContent.includes('GR  3  0  2  2')&&get('records').textContent.includes('IRREGULAR'),'GR order');click('see');
 click('save');assert(!$('#dialog').open&&undo.length===1,'commit');
 let saved1=source;
 assert(model.rows('XSECTIONS').find(r=>r[0]==='P1')[2]==='River7'&&model.rows('TRANSECTS').length===4,'binding');
 open();change('id','Channel');change('desc','Review');click('save');assert(model.rows('XSECTIONS')[0][2]==='Channel','rename');await historyStep(true);assert(source===saved1,'undo');
 open();assert(get('id').value==='River7'&&get('refs').textContent.includes('P1'),'reopened');
 change('profile','-1');change('id','River7');assert(get('save').disabled,'identity');change('id','XS2');
 click('paste');change('profile','0');assert(!get('see').hidden,'restore tools');
 click('cancel');assert(source===saved1,'cancel');
 await historyStep(true);assert(source===sample,'undo to sample');open();
 change('bind','P1');get('body').rows[3].querySelector('input').focus();
 if(show==='records')click('see');
 await tick();layout();assert(!problem.length,'events');
 window.results7={count,lang,width:innerWidth,height:innerHeight,show}
}
"""
def page():
    text=harness.make_page().split('<script>'+harness.CHECK)[0]
    if '#dialog.ch7' not in text:
        text=text.replace('</style>',read(UI/'channel7.css')+'</style>')
    return text+'<script>'+read(UI/'channel7.js')+'</script><script>'+CHECK+'</script></body></html>'

if __name__=='__main__':
    harness.test(3,prefix='channel-view-',cases=[('zh',1360,810,'survey'),('en',980,660,'survey'),('zh',1080,720,'records')],source_factory=page)
