/* Offline integration. Node built-ins only. Run: node tests7/map7.cjs
   No engine, browser, or native app. A small DOM stub exercises real app code.
   This is a behavioural test, not an assertion about pixel layout in WebView2. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const root=path.resolve(__dirname,'../app'),read=name=>fs.readFileSync(path.join(root,name),'utf8');
const unesc=s=>s.replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&quot;','"').replaceAll('&#39;',"'").replaceAll('&amp;','&');
class Element{
  constructor(tag){
   this.tagName=tag;this.children=[];this.dataset={};this.attrs={};this.style={};this.classes=new Set();this.id='';this.clientWidth=760;this.clientHeight=584;this.scrollTop=0;this.events={};this.txt='';
   this.classList={contains:x=>this.classes.has(x),add:x=>this.classes.add(x),remove:x=>this.classes.delete(x),toggle:(x,f)=>f?this.classes.add(x):this.classes.delete(x)};
  }
  get nextSibling(){return this.parentNode?.children[this.parentNode.children.indexOf(this)+1]||null}
  get nextElementSibling(){return this.nextSibling}
  get isConnected(){return this===document||Boolean(this.parentNode?.isConnected)}
  get parentElement(){return this.parentNode}
  get value(){return this.v??(this.tagName==='select'?(this.children.find(x=>x.selected)||this.children[0])?.value:'')??''}
  set value(v){this.v=String(v)}
  get selectedOptions(){return this.children.filter(x=>x.value===this.value)}
  get textContent(){return this.txt+this.children.map(c=>c.textContent).join('')}
  set textContent(s){this.replaceChildren();this.txt=String(s)}
  insertBefore(node,before){node.remove();node.parentNode=this;this.children.splice(before?this.children.indexOf(before):this.children.length,0,node)}
  append(node){this.insertBefore(node,null)}
  remove(){if(this.parentNode){this.parentNode.children.splice(this.parentNode.children.indexOf(this),1);this.parentNode=null}}
  replaceChildren(){for(const c of this.children)c.parentNode=null;this.children=[];this.txt=''}
  setAttribute(k,v){
    this.attrs[k]=String(v);
    if(k==='class')this.classes=new Set(v.split(/\s+/));
    if(['hidden','disabled','selected','checked','open'].includes(k))this[k]=true;
    if(['id','value','type'].includes(k))this[k]=String(v);
    if(k.startsWith('data-'))this.dataset[k.slice(5)]=String(v)
  }
  getAttribute(k){return this.attrs[k]}
  removeAttribute(k){delete this.attrs[k]}
  set innerHTML(s){this.replaceChildren();this.insertAdjacentHTML('beforeend',s)}
  insertAdjacentHTML(position,html){
    const stack=[this];
    for(const part of String(html).match(/<[^>]+>|[^<]+/g)||[]){
      if(part.startsWith('</')){stack.pop();continue}
      const self=stack.at(-1);
      if(!part.startsWith('<')){self.txt+=unesc(part);continue}
      const tag=part.match(/^<([\w:-]+)/)?.[1];if(!tag)continue;
      const node=new Element(tag);
      for(const m of part.slice(1+tag.length).matchAll(/([\w:-]+)(?:="([^"]*)")?/g))node.setAttribute(m[1],unesc(m[2]??''));
      self.append(node);if(!/\/>$/.test(part)&&!['input','br','hr','img'].includes(tag))stack.push(node)
    }
  }
  matches(sel){
    if(sel.includes(','))return sel.split(',').some(v=>this.matches(v));
    const tag=sel.match(/^[\w-]+/)?.[0];if(tag&&tag!==this.tagName)return false;
    const id=sel.match(/#([\w-]+)/)?.[1];if(id&&id!==this.id)return false;
    const cls=sel.match(/\.([\w-]+)/)?.[1];if(cls&&!this.classes.has(cls))return false;
    const attr=sel.match(/\[([\w-]+)\]/)?.[1];if(attr&&!this[attr]&&this.attrs[attr]===undefined)return false;
    return true
  }
  closest(s){return this.matches(s)?this:this.parentNode?.closest(s)}
  querySelectorAll(sel){
    if(sel.startsWith(':scope > '))return this.children.filter(c=>c.matches(sel.slice(9)));
    const [a,...rest]=sel.split(' '),all=[];
    const traverse=o=>{for(const c of o.children){if(c.matches(a)){if(rest.length)all.push(...c.querySelectorAll(rest.join(' ')));else all.push(c)}traverse(c)}};
    traverse(this);return all
  }
  querySelector(sel){return this.querySelectorAll(sel)[0]||null}
  getElementById(id){return this.querySelector('#'+id)}
  addEventListener(type,fn,opts){(this.events[type]||=[]).push({fn,signal:opts?.signal})}
  dispatch(type,props={}){for(const e of this.events[type]||[])if(!e.signal?.aborted)e.fn({target:this,preventDefault(){},stopImmediatePropagation(){},...props})}
  getBoundingClientRect(){return {width:this.clientWidth,height:this.clientHeight,left:0,top:0}}
  setPointerCapture(){}
  focus(){document.activeElement=this}
  showModal(){this.open=true}
  close(){this.open=false}
  click(){assert.ok(!this.disabled,this.id+' disabled');return this.onclick?.({target:this,currentTarget:this})}
}
const document=new Element('document');
document.innerHTML='<main id="mapRoot"></main><dialog id="dialog"></dialog><div id="notices"></div>';
const $=s=>document.querySelector(s),$$=s=>document.querySelectorAll(s),ui=id=>{const el=$('#m7'+id);assert.ok(el,'Missing control '+id);return el};
const click=id=>ui(id).click(),change=(id,v)=>{const e=ui(id);assert.ok(!e.disabled,id+' disabled');if(e.type==='checkbox')e.checked=v;else e.value=v;assert.ok(e.oninput,id+' has no handler');e.oninput({target:e})};
const requests=[],messages=[];
const sandbox={
 document,console,AbortController,clearInterval,setInterval,Map,Set,Date,$,$$,page:'map',file:'',name:'Brookside.inp',running:false,meta:null,lang:'zh',runData:null,
 ResizeObserver:class{observe(){}disconnect(){}},Image:class{naturalWidth=20;naturalHeight=12;async decode(){}},
 api:async(method,args)=>{requests.push([method,args]);return method==='slice'?{S1:1,S2:2,S3:null,S4:44}:method==='background'?'data:image/png;base64,QUJD':'ok'},
 toast:(m,err)=>messages.push([m,err]),history:[],ready:false,
 edit:(text,rerender)=>{assert.ok(rerender);sandbox.history.push(sandbox.source);sandbox.source=text;sandbox.model=sandbox.Inp.parse(text);sandbox.meta=null;sandbox.cartRef.clearResults();sandbox.cartRef.mount($('#mapRoot'))},
 tr:(zh,en)=>sandbox.lang==='zh'?zh:en,nm:s=>sandbox.Inp.name(s,sandbox.lang),
 at:(id,fn)=>{const el=$('#'+id);if(el)el.onclick=fn},
 btn:(id,ic,label)=>'<button id="'+id+'">'+(label||'')+'</button>',
 num:(v,d=2)=>Number.isFinite(+v)?String(+Number(v).toFixed(d)):'–',
 esc:v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
};
sandbox.window=sandbox;
const ctx=vm.createContext(sandbox);
for(const name of ['icons','inp','map','cartography7']){
 let code=read('ui/'+name+'.js');
 if(name==='cartography7')code=code.replace('window.Flow7Map={','window.core={simple,area,lineLength,world,box,validBox,changes,applyChanges,measure,editable,validParameter,breaks,within,inside,units,compare,props,regionNote,get:()=>D};window.Flow7Map={');
 vm.runInContext(code,ctx,{filename:name+'.js'})
}
vm.runInContext('window.cartRef=cart',ctx);
const c=sandbox.cartRef,u=sandbox.core,studio=sandbox.Flow7Map,src=read('examples/Brookside.inp');
function mount(s=src){sandbox.source=s;sandbox.model=sandbox.Inp.parse(s);sandbox.meta=null;c.reset();c.mount($('#mapRoot'))}
const wait=()=>new Promise(r=>setImmediate(r)),eq=(a,b)=>assert.ok(Math.abs(a-b)<1e-7,a+' ≠ '+b);
function open(){studio.open();assert.ok($('#dialog').open,JSON.stringify(messages));assert.ok($('#m7host #network'))}
function close(){click('cancel');assert.ok(!$('#dialog').open);assert.ok($('#mapView #network'))}
function norm(v){return JSON.parse(JSON.stringify(v))}
function geom(){
 const ring=[[1e8,2e8],[1e8+25,2e8],[1e8+25,2e8+20],[1e8,2e8+20]];
 eq(u.area(ring),500);eq(u.lineLength(ring,true),90);assert.ok(u.simple(ring));
 assert.ok(!u.simple([[0,0],[1,1],[3,0],[1,3],[2,-2]]));assert.ok(!u.simple([[0,0],[1,0],[0,0]]));
 const square=[[0,0],[8,0],[8,9],[0,9]],cross={pts:[[-10,4],[9,4]],t:'link',center:[-.5,4]};
 assert.ok(u.within(cross,square,'intersect'));assert.ok(!u.within(cross,square,'center'));
 assert.ok(u.inside([8,4],square));assert.ok(!u.inside([9,4],square));
 const bg=u.world('2\n0\n0\n-2\n101\n499',30,20);
 assert.deepEqual(norm(bg.bounds),[100,460,160,500]);
 assert.deepEqual(norm(u.world('0 1 1 0 1 2',3,4).bounds),[.5,1.5,4.5,4.5]);
 for(const b of ['0 0 0 0 0 0','1 0 0 1 2','1 2 3 6 5 2','1 2 3 4 NaN 6'])assert.throws(()=>u.world(b,3,4));
 for(const b of ['1,2,2,3,4','1,2,3','0,1,2,3,a'])assert.throws(()=>u.breaks(b));
 assert.ok(!u.compare(null,'eq','0'));assert.ok(u.compare('Aa','is','aa'));
 assert.deepEqual(norm(u.editable.PUMPS),[5,6]);assert.ok(!u.validParameter('CONDUITS',3,0));assert.ok(!u.validParameter('SUBCATCHMENTS',4,101));
}
function parameters(){
 const s='[OPTIONS]\nFLOW_UNITS CFS\n[MAP]\nUnits Meters\n[SUBCATCHMENTS]\nX  G A 1 24 40 6 0 ; keep\n[POLYGONS]\nX 0 0\nX 10 0\nX 10 10\nX 0 10\n[JUNCTIONS]\nA 0\nB 0\n[COORDINATES]\nA 1 2\nB 5 6\n[VERTICES]\nP 1 6\n[CONDUITS]\nP A B 9 .013 0 0\n';
 mount(s);
 function calc(group){
   const base=c.access7().base,m=sandbox.model;
   return u.changes(m,base,base.by[group],group,3,'geometry','')
 }
 const a=calc('SUBCATCHMENTS');eq(+a.patch.get('X').value,100/.3048**2/43560);
 eq(+calc('CONDUITS').patch.get('P').value,8/.3048);
 const modified=sandbox.Inp.parse(s);assert.equal(u.applyChanges(modified,a),1);
 assert.ok(modified.text().includes(' 24 40 6 0 ; keep'));
 assert.ok(modified.text().includes('[CONDUITS]\nP A B 9 .013 0 0'));
 assert.throws(()=>u.applyChanges(modified,a));
 mount(s.replace('Units Meters','Units Degrees'));assert.throws(()=>calc('CONDUITS'));
 mount(s.replace('P 1 6','P 1 *'));assert.throws(()=>calc('CONDUITS'));
 mount(s.replace('\nA 1 2\n','\nA 1 2\nA 1 2\n'));assert.throws(()=>calc('CONDUITS'));
 mount(s.replace('X 10 10','X 10 ?'));assert.throws(()=>calc('SUBCATCHMENTS'));
 mount(s.replace('X  G A','X G A 1 20 10 5 0\nX  G A'));assert.throws(()=>calc('SUBCATCHMENTS'))
 mount(read('examples/RainGarden.inp'));
 const b=c.access7().base;
 assert.throws(()=>u.changes(sandbox.model,b,b.by.SUBCATCHMENTS,'SUBCATCHMENTS',3,'set','0.01'),/LID/)
}
async function interact(language){
 sandbox.lang=language;
 mount(src+'\n[TAGS]\nSUBCATCH S2 north\nSUBCATCH S6 north\n');
 const state=sandbox.source,base=c.access7().base,imp=id=>sandbox.model.rows('SUBCATCHMENTS').find(o=>o[0]===id)[4];
 open();
 assert.equal(u.get().hits.length,12);
 assert.ok($('.m7 header').textContent.includes(language==='zh'?'地图工作台':'Map studio'));
 change('tags','north');assert.equal(u.get().hits.length,2);
 change('column','4');change('test','gt');change('value','60');assert.deepEqual(norm(u.get().hits.map(o=>o.id)),['S6']);
 change('op','add');change('arg','40');click('preview');assert.equal(u.get().patch,null);assert.equal(sandbox.source,state);
 change('arg','-8');click('preview');assert.equal(+u.get().patch.patch.get('S6').value,70);
 change('arg','-10');assert.ok(ui('commit').disabled);
 click('preview');click('commit');assert.ok(!$('#dialog').open);assert.equal(imp('S6'),'68');assert.equal(imp('S2'),'58');assert.equal(sandbox.history.at(-1),state);
 mount(state);
 open();
 change('group','CONDUITS');change('column','node');change('test','is');change('value','J1');
 assert.deepEqual(norm(u.get().hits.map(o=>o.id)),['P1']);
 change('field','3');change('op','geometry');click('preview');
 eq(+u.get().patch.patch.get('P1').value,Math.hypot(168,2));close();assert.equal(sandbox.source,state);
 open();
 const svg=$('#network'),p=c.access7().transform().to;
 const fire=(type,x,y)=>{const [clientX,clientY]=p([x,y]);svg.dispatch(type,{button:0,pointerId:1,clientX,clientY})};
 click('rect');fire('pointerdown',280,490);fire('pointermove',294,499);fire('pointerup',294,499);
 change('group','JUNCTIONS');assert.deepEqual(norm(u.get().hits.map(o=>o.id)),['J1']);
 eq(u.area(u.get().ring),126);
 click('clear');click('poly');
 for(const [x,y] of [[270,480],[310,480],[310,510],[270,510]]){fire('pointerdown',x,y);fire('pointerup',x,y)}
 click('done');eq(u.area(u.get().ring),1200);assert.deepEqual(norm(u.get().hits.map(o=>o.id)),['J1']);
 click('csv');await wait();assert.ok(requests.at(-1)[1].text.includes('"J1"'));
 click('tabstyle');change('fill','cross');change('cuts','5,10,30,30,90');assert.ok(u.get().issue);click('apply');assert.ok($('#dialog').open);
 change('cuts','5,10,30,50,90');change('radius',9);change('cmap',1);
 assert.ok($('#network defs'));assert.equal($('#network circle.hot').getAttribute('r'),'9');
 click('apply');assert.equal($('#network circle.hot').getAttribute('r'),'9');
 open();click('tabstyle');change('radius',3);close();assert.equal($('#network circle.hot').getAttribute('r'),'9');
 open();click('tabimage');click('load');await wait();
 assert.ok(c.access7().bg?.px);ui('world').value='2 0 0 -2 101 499';click('align');assert.deepEqual(norm(c.access7().bg.world),[40,0,0,-24,100,500]);
 assert.ok($('#network image').getAttribute('transform').startsWith('matrix('));
 click('apply');assert.equal(sandbox.source,state);
 open();click('tabimage');click('drop');assert.ok(!c.access7().bg);close();assert.ok(c.access7().bg);
 open();click('tabextent');change('b0',1050);click('writeBox');assert.ok($('#dialog').open);
 change('b0',-4);ui('units').value='Feet';click('writeBox');assert.ok(!$('#dialog').open);
 assert.equal(u.units(sandbox.model).unit,'FEET');
 assert.deepEqual(norm(sandbox.model.rows('CONDUITS')),norm(sandbox.Inp.parse(state).rows('CONDUITS')));
 open();click('tablabel');change('noteText','note;unsafe');change('lx','3');change('ly','45');click('writeNote');assert.ok($('#dialog').open);
 change('noteText','S6 inlet');click('writeNote');assert.ok(!$('#dialog').open);
 assert.deepEqual(norm(sandbox.model.rows('LABELS').at(-1).slice(0,3)),['3','45','"S6 inlet"']);
 open();click('tablabel');change('notesList','0');change('noteText','S6 label');click('writeNote');assert.equal(sandbox.model.rows('LABELS').length,1);
 mount(state);assert.ok(!c.access7().bg);assert.ok(!$('#network defs'));
 open();
 sandbox.source+=';changed\n';change('arg',1);click('preview');click('commit');assert.ok($('#dialog').open);assert.ok(ui('status').classList.contains('bad'));close();
 mount(state);
 sandbox.meta={n:2,step:300,start:'2024-07-16T08:05:00',vars:{sub:[{zh:'模拟',en:'Test',unit:'L/s'}]},ids:{sub:['S1','S2','S3','S4']}};
 c.index=1;open();change('column','v0');await wait();
 change('test','gt');change('value','10');await wait();assert.deepEqual(norm(u.get().hits.map(o=>o.id)),['S4']);
 assert.deepEqual(norm(requests.at(-1)[1]),{kind:'sub',index:1,var:0});assert.ok(ui('result').textContent.includes('08:10:00'));
 change('value','1');change('column','0');await wait();assert.equal(u.get().hits.length,12);close();
 mount(read('examples/blank.inp'));open();click('tabextent');close()
}
(async()=>{
 geom();parameters();
 for(const l of ['zh','en'])await interact(l);
 assert.ok(!messages.some(m=>m[1]),JSON.stringify(messages));
 console.log('PASS map7: real INP, map hooks, region and adjacency, preview and write, invalid input, layers, world file, labels, extent, simulated saved slice, CSV, stale state and both languages.')
})().catch(e=>{console.error(e);console.error('status:',document.querySelector('#m7status')?.textContent,messages);process.exitCode=1});
