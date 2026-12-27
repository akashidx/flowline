"""Local component; read/write an in-memory sample only."""
import map7_view as harness
from map7_view import UI,read
CHECK=r"""
window.testMap=async function(language,show){
 let count=0;
 const get=k=>document.getElementById('ar7'+k), tick=()=>new Promise(r=>setTimeout(r,40));
 const assert=(v,label)=>{if(!v||problem.length)throw Error([label,get('message')?.textContent,problem.join(' ')].join(' '));count++};
 const click=k=>{assert(get(k)&&!get(k).disabled,k);get(k).click()};
 const change=(k,v)=>{let el=get(k);el.value=v;el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))};
 const layout=()=>{for(const sel of ['#dialog.ar7','.ar7layout','.ar7layout section','.ar7layout aside','#ar7scroll','#ar7stats','#dialog.ar7 header','#dialog.ar7 footer']){
  let el=$(sel);assert(el.clientWidth>0&&el.scrollWidth<=el.clientWidth+2,sel+' '+el.clientWidth+'/'+el.scrollWidth)
 }};
 const open=()=>assert(Flow7Arch.open()&&get('plot').querySelector('svg'),'open');
 window.api=async()=>null;
 const us=language==='en',input=us?sample.replace('FLOW_UNITS           LPS','FLOW_UNITS           CFS'):sample;
 lang=language;applyData({text:input,name:'Brookside.inp',path:''});await tick();
 open();layout();assert(get('body').rows.length===102&&get('save').disabled,'all rows');
 change('code',102);assert(get('stats').textContent.includes(us?'211.00':'19.60'),'max code');
 change('code',103);assert(get('save').disabled&&!get('plot').textContent,'invalid');
 change('code',1);change('height',2);assert(get('save').disabled&&get('body').rows.length<102,'minimum');
 click('reset');change('sort',3);assert(get('body').rows.length===102,'sort');
 change('link','P2');get('body').querySelector('[data-code="22"] button').click();click('confirm');
 assert(get('applyRow').textContent.includes('P2  ARCH  22  0  0  0  1'),'write preview');
 click('save');assert(!$('#dialog').open&&undo.length===1,'history');
 assert(model.rows('XSECTIONS')[0][1]==='CIRCULAR'&&model.rows('XSECTIONS')[1].slice(1).join(' ')==='ARCH 22 0 0 0 1','replace');
 open();assert(get('link').value==='P2'&&get('code').value==='22'&&get('save').disabled,'reopen');
 click('cancel');await historyStep(true);assert(source===input,'undo');open();change('code',14);await tick();layout();
 window.results7={count,lang,width:innerWidth,height:innerHeight,show}
}
"""
def page():
    text=harness.make_page().split('<script>'+harness.CHECK)[0]
    if '#dialog.ar7' not in text:text=text.replace('</style>',read(UI/'arch7.css')+'</style>')
    return text+'<script>'+read(UI/'arch7.js')+'</script><script>'+CHECK+'</script></body></html>'
if __name__=='__main__':
    harness.test(2,prefix='arch-view-',cases=[('zh',1360,810,'si'),('en',980,660,'us')],source_factory=page)
