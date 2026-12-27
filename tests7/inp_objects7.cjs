'use strict'
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto')
global.window=global;global.lang='en'
for(const f of ['inp','opt7','channel7','arch7','editor7'])require('../app/ui/'+f+'.js')
const read=n=>fs.readFileSync(path.resolve(__dirname,'../app',n),'utf8')
const basic=read('examples/Brookside.inp').replace('INPUT NO','INPUT YES').replace('END_TIME             12:00:00','END_TIME             08:10:00')
const shape='\n[CURVES]\nPShape SHAPE 0 0.3 0.2 0.7\nPShape 0.8 0.75 1 0.3\n'
const tran='\n[TRANSECTS]\nNC .045 .045 .03\nX1 XS1 7 2 6 0 0 1 1 0 0\nGR 3 0 2 2 0 3 0 5 2 6 3 8 4 9\n'
const ex=basic+shape+tran
const {create,header,shapes,types,importPairs}=Flow7Editor
let tests=0
const eq=(a,b)=>{assert.deepEqual(a,b);tests++},reject=f=>{assert.throws(f);tests++}
const engine=process.argv.includes('--engine')
const cli=path.resolve(__dirname,'../app/engine/swmm5.exe')
const wd=path.resolve(__dirname,'objects-'+crypto.randomUUID()+'.local')
if(engine){
 eq(crypto.createHash('sha256').update(fs.readFileSync(cli)).digest('hex'),'217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530')
 fs.mkdirSync(wd)
 console.log(path.basename(wd))
}
let runs=0
function run(n,txt){
 if(!engine)return ''
 const f=path.join(wd,n)
 fs.writeFileSync(f+'.inp',txt,{flag:'wx'})
 const r=require('node:child_process').spawnSync(cli,[n+'.inp',n+'.rpt',n+'.out'],{cwd:wd,env:{...process.env,TMP:wd,TEMP:wd},windowsHide:true,timeout:15000})
 const rpt=fs.readFileSync(f+'.rpt','latin1')
 const errors=rpt.match(/ERROR \d+.*/g)
 assert(!r.error&&r.status===0&&!errors&&rpt.includes('5.1.010')&&rpt.includes('Analysis ended'),n+' '+errors?.slice(0,2));runs++
 return rpt
}
eq(shapes.length,25);eq(types.length,10)
for(const flow of ['LPS','CFS']){
 const text=ex.replace('FLOW_UNITS           LPS','FLOW_UNITS           '+flow),b=create(text,flow==='CFS')
 const x=b.draft('XSECTIONS','P1')
 eq(b.write(x),text)
 for(const name of shapes){
  const draft={...x,...b.sectionValues(name)}
  const g=b.preview(draft).g
  eq(!!g.points.length,true)
  const input=b.write(draft)
  eq(create(input).draft('XSECTIONS','P1').shape,name)
  run(flow+'_'+name,input)
 }
 for(const family of ['HORIZ_ELLIPSE','VERT_ELLIPSE','ARCH']){
  let input=text
  const sizes=b.sizes(family)
  eq(sizes.length,family==='ARCH'?102:23)
  const codes=family==='ARCH'?[1,33,89,102]:sizes.map(v=>v[0])
  for(let k=0;k<codes.length;k+=11){
   const list=codes.slice(k,k+11)
   list.forEach((code,i)=>{
    const db=create(input),old=db.draft('XSECTIONS','P'+(i+1))
    input=db.write({...old,...b.sectionValues(family),standard:true,code:String(code)})
   })
   const rpt=run(flow+'_'+family+'_std'+k,input)
   list.forEach((code,i)=>{
    const id='P'+(i+1),d=create(input).draft('XSECTIONS',id)
    eq(d.code,String(code))
    if(!engine)return
    const match=rpt.match(new RegExp('^\\s*'+id+'\\s+\\S+\\s+([\\d.]+)\\s+[\\d.]+\\s+[\\d.]+\\s+([\\d.]+)','m'))
    assert(match,id)
    eq(Math.abs(+match[1]-sizes[code-1][1])<.0051&&Math.abs(+match[2]-sizes[code-1][2])<.0051,true)
   })
  }
 }
 for(const [kind,params] of [['POWER',['1','1','0']],['TRAPEZOIDAL',['1','0','0','0']],['CUSTOM',['2','none']],['FILLED_CIRCULAR',['1','1']],['RECT_OPEN',['1','2','3']],['RECT_ROUND',['1','3','1']],['IRREGULAR',['unknown']],['DNE',[]]])reject(()=>b.write({...x,p:params,shape:kind}))
 reject(()=>b.write({...x,barrels:'128'}));reject(()=>b.write({...x,culvert:'58'}))
 reject(()=>b.write({...x,shape:'ARCH',code:'103',standard:true}))
 const extras='\n[ORIFICES]\nOri J1 J2 SIDE 0 .6 NO 0\n[WEIRS]\nWV J1 J2 V-NOTCH 0 2 NO 0 0\n[WEIRS]\nWR J1 J2 ROADWAY 0 2 NO 0 0 1 3 GRAVEL\n'
 const opts=create(text+extras)
 eq(opts.sections('WV').allowed,['TRIANGULAR']);eq(opts.sections('WR').allowed,['RECT_OPEN']);eq(opts.sections('Ori').allowed,['CIRCULAR','RECT_CLOSED'])
 reject(()=>opts.write({...opts.draft('XSECTIONS','WV'),shape:'CIRCULAR'}))
}
for(const method of ['HORTON','MODIFIED_HORTON','GREEN_AMPT','MODIFIED_GREEN_AMPT','CURVE_NUMBER']){
 const tree=Inp.parse(basic.replace('INFILTRATION         HORTON','INFILTRATION         '+method))
 const args=method.includes('HORTON')?['40','3','3.5','6','0']:method.includes('GREEN')?['70','3','.25']:['72','0','7']
 const each=tree.rows('INFILTRATION')
 each.forEach(r=>r.splice(1,r.length-1,...args));tree.setRows('INFILTRATION',each)
 const b=create(tree.text()),d=b.draft('INFILTRATION','S1')
 eq(d.args,args);d.args[0]='80';run(method,b.write(d))
 d.args[0]='-1';reject(()=>b.write(d))
}
let text=basic
for(const type of types){
 const b=create(text,true),d=b.draft('CURVES','')
 d.type=type;d.id='T_'+type;d.points=[['0','0.25'],['0.5','0.7'],['1','0.3']];d.notes='Round trip '+type+'\nLine two'
 text=b.write(d)
 const next=create(text).draft('CURVES',d.id)
 eq([next.points,next.notes,next.type],[d.points,d.notes,type])
 d.points[1][0]='0';reject(()=>b.write(d))
}
const b=create(text),d=b.draft('TIMESERIES','Storm')
eq(d.points[1],['07/16/2024','08:10','9']);d.notes='First storm';d.points[1][2]='8.5'
const next=b.write(d);run('points',next)
eq(create(next).draft('TIMESERIES','Storm').notes,'First storm')
d.points[0][0]='';reject(()=>b.write(d))
d.external=true;d.path='气象 文件.dat'
eq(create(b.write(d)).draft('TIMESERIES','Storm').path,d.path)
d.path='a";bad';reject(()=>b.write(d))
eq(importPairs('PUMP4\n0 3\n1\t4').type,'PUMP4')
const referenced=create(ex.replace('P1  CIRCULAR  0.75  0','P1  CUSTOM  0.75  PShape'))
const contour=referenced.draft('CURVES','PShape')
reject(()=>referenced.write({...contour,type:'PUMP4'}))
eq(referenced.write({...contour,type:'PUMP4',id:'NewShape',original:''}).includes('PShape SHAPE'),true)
eq(importPairs('time,value\n0,5\n.5,3',true).points[0],['','0','5'])
reject(()=>importPairs('1 2 3 4'))
const c=create('\ufeff[TITLE]\r\n;; Caption\r\n; keep\r\nTitle\r\n\r\n[OPTIONS]\r\nFLOW_UNITS LPS')
const notes=c.draft('TITLE');eq(notes.notes,'Title');notes.use=true;notes.notes='First\nSecond'
const withHeader=c.write(notes);eq(header(withHeader),'First');eq(withHeader.includes('; keep\r\n'),true)
notes.notes='[FILES]\nUSE HOTSTART file.hsf';reject(()=>c.write(notes))
const reportTitle=create(basic).write({section:'TITLE',use:true,notes:'Flowline\nLab example'})
eq(header(reportTitle),'Flowline');run('title',reportTitle)
console.log({tests,runs})
