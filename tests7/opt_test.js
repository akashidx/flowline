/* Node built-ins only. --engine runs the pinned 5.1.010 CLI in a fresh local directory. */
'use strict'
const assert=require('node:assert/strict'), fs=require('node:fs'),path=require('node:path')
const cli=path.resolve(__dirname,'../app/engine/swmm5.exe')
const dir=path.resolve(__dirname,'../app/examples')
const sha=bytes=>require('node:crypto').createHash('sha256').update(bytes).digest('hex')
const app=name=>fs.readFileSync(path.join(dir,name),'utf8')
global.window=global
require('../app/ui/inp.js')
require('../app/ui/audit.js')
require('../app/ui/opt7.js')
const {create,keys,seconds,parseDate,duration,dayParts}=Flow7Options
const basic=app('Brookside.inp')
let checks=0
const same=(a,b)=>{assert.deepStrictEqual(a,b);checks++}
const no=(fn)=>{assert.throws(fn);checks++}
const model=changes=>{const x=create(basic);for(const [k,v] of Object.entries(changes))x.set(k,v);return x}
const files=fs.readdirSync(dir).filter(n=>n.endsWith('.inp'))
for(const n of files){
 const inp=app(n),book=create(inp)
 same(book.analyze().delta,[])
 same(book.write(),inp)
}
same(keys.length,42)
const {duration:T,wet,dry,saved,routing,active,dynamic,us}=create(basic).analyze()
same([T,wet,dry,saved,routing,active,dynamic,us],[14400,60,300,300,5,true,true,false])
const plain=create('')
same([plain.get('INERTIAL_DAMPING'),plain.get('REPORT_STEP'),plain.get('ROUTING_STEP'),plain.get('FLOW_UNITS'),plain.get('NORMAL_FLOW_LIMITED')],['FULL','00:15:00','300','CFS','BOTH'])
same(seconds('1.25'),4500)
same(seconds('1.25',true),1.25)
same(seconds('25:14:02'),90842)
same(dayParts('48:30'),['2','00:30:00'])
same(duration('1','00:19:57'),'24:19:57')
same(duration('1','24:19:57'),null)
same(duration('1','00:60:00'),null)
same(duration('0','0:0:0'),null)
same(Number.isNaN(parseDate('02/29',true)),true)
same(Number.isNaN(parseDate('04/31/2000')),true)
same(Number.isNaN(parseDate('02/29/2100')),true)
same(parseDate('feb-29-2024'),Date.UTC(2024,1,29)/1000)
same(parseDate('03/01/2024')-parseDate('02/29/2024'),86400)
same(model({END_DATE:'07/17/2024',END_TIME:'00:00:00'}).analyze().duration,57600)
same(model({START_TIME:'11:00'}).analyze().span,3600)
same(model({REPORT_START_TIME:'09:00'}).analyze().span,10800)
same(model({REPORT_START_DATE:null,REPORT_START_TIME:null}).analyze().span,14400)
same(model({FLOW_UNITS:'CFS',LINK_OFFSETS:'ELEVATION',INFILTRATION:'GREEN_AMPT'}).analyze().risks.map(x=>x.key),['FLOW_UNITS','LINK_OFFSETS','INFILTRATION'])
same(model({INFILTRATION:'MODIFIED_HORTON'}).analyze().risks.length,0)
same(model({IGNORE_ROUTING:'YES'}).analyze().active,false)
same(model({FLOW_ROUTING:'KINWAVE'}).analyze().warnings.some(x=>x.msg.includes('P8')),true)
same(model({DRY_STEP:'0:00:03'}).analyze().warnings.some(x=>x.key==='DRY_STEP'),true)
for(const row of [
 ['START_DATE','02/29/1900'],['SWEEP_START','02/29'],['REPORT_START_DATE',null],['START_TIME','12:00'],
 ['REPORT_START_TIME','12:00'],['REPORT_STEP','0:00:04'],['DRY_STEP','01:60:30'],
 ['FLOW_ROUTING','MUSKINGUM'],['THREADS','1.5'],['THREADS','2147483648'],['MAX_TRIALS','-1'],
 ['VARIABLE_STEP','2.0001'],['VARIABLE_STEP',''],['MIN_SLOPE','100'],['MIN_SURFAREA','-1'],
 ['ROUTING_STEP','0'],['LENGTHENING_STEP','-.001'],['DRY_DAYS','nan'],['DRY_DAYS','1e309'],
 ['IGNORE_QUALITY','true'],['HEAD_TOLERANCE','2;comment'],['MIN_SLOPE','-0.001'],['RULE_STEP','00:01:00']
])no(()=>model({[row[0]]:row[1]}).write())
const raw='\uFEFF[Options] ; Head\r\n  Flow_Units \tLPS\t ;公制\r\n  ALLOW_PONDING  YES ; preserve note\r\nOTHERS x ; extra\r\n[Report]\r\n Controls   NO  ; C\r\n[CONDUITS]\r\n; tail'
const book=create(raw)
book.set('FLOW_UNITS','CMS')
book.set('CONTROLS','YES')
book.reset('ALLOW_PONDING')
same(book.write(),raw.replace('LPS','CMS').replace('NO','YES').replace('ALLOW_PONDING  YES ',''))
same(book.analyze().warnings.some(x=>x.msg.includes('OTHERS')),true)
book.restore('GENERAL')
same(book.write(),raw)
const mixed=create('[options]\n; a\r\n[options]\r\n; b')
mixed.set('THREADS','2')
mixed.set('INPUT','YES')
same(mixed.write(),'[options]\n; a\r\n[options]\r\n; b\nTHREADS  2\n\n[REPORT]\nINPUT  YES\n')
const duplicates=create('[OPTIONS]\nFLOW_UNITS MGd\nFlow_Units CFS\nDRY_STEP\n[EVENTS]\n; unknown\n')
same(duplicates.blocked.has('FLOW_UNITS'),true)
no(()=>duplicates.set('FLOW_UNITS','LPS'))
no(()=>duplicates.reset('DRY_STEP'))
duplicates.set('THREADS','1')
same(duplicates.write().includes('DRY_STEP\nTHREADS  1\n[EVENTS]'),true)
const old='[OPTIONS]\nTEMPDIR "C:\\Demo folder"\nFLOW_ROUTING none\nIGNORE_ROUTING NO\n'
same(create(old).analyze().active,true)
same(create(old).write(),old)
same(create(old.replace('IGNORE_ROUTING NO','')).analyze().active,false)
const paths='[FILES]\r\n  USE\tHOTSTART    "data\\初始 条件.hsf" ; initial\r\n save   RUNOFF   hills.dat\t; second\r\n'
const relink=create(paths)
relink.addFile('HOTSTART','SAVE','末态.hsf')
same(relink.write(),paths+'SAVE  HOTSTART  "末态.hsf"\r\n')
relink.files[1].path='新文件.dat'
same(relink.write().includes(' save   RUNOFF   "新文件.dat"\t; second\r\n'),true)
relink.files.splice(0,1)
same(relink.write().includes('\r\n  ; initial\r\n'),true)
relink.restore('FILES')
same(relink.write(),paths)
same(create('[FILE]\nUSE RUNOFF "x;y.dat"').files[0].path,'x;y.dat')
const directives=(input,...rows)=>{let b=create(input);rows.forEach(r=>b.addFile(...r));return b.write()}
for(const rr of [
 ['HOTSTART','USE','2.hsf'],['HOTSTART','SAVE','初始 条件.hsf'],['OUTFLOWS','USE','bad.dat'],
 ['RUNOFF','USE','saved.dat'],['RDII','SAVE','HILLS.DAT'],['RAINFALL','SAVE','dir\\new.dat'],
 ['HOTSTART','SAVE','A.exe'],['HOTSTART','SAVE','CON.hsf'],['HOTSTART','SAVE','x;y.hsf'],
 ['INFLOWS','SAVE','a.dat'],['OUTFLOWS','SAVE','a"b.dat'],['INFLOWS','USE',''],['INFLOWS','USE','天'.repeat(86)+'.txt']
])no(()=>directives(paths,rr))
no(()=>directives('[LID_USAGE]\nS1 R1 1 2 .3 0 30 0 "x.txt"',['OUTFLOWS','SAVE','X.txt']))
no(()=>directives('[FILES]\nUSE UNKNOWN unknown.file',['HOTSTART','SAVE','test.hsf']))
no(()=>directives('[FILES] unknown text\n',['HOTSTART','SAVE','test.hsf']))
const eligible=directives('',...['RDII','INFLOWS','RAINFALL','RUNOFF','HOTSTART'].map(x=>[x,'USE',x+'.dat']),['HOTSTART','SAVE','final.hsf'],['OUTFLOWS','SAVE','output.dat'])
same(create(eligible).files.length,7)
same(create(eligible).analyze().warnings.length>0,true)
same(create(eligible).write(),eligible)

function live(){
 const {spawnSync}=require('node:child_process')
 same(sha(fs.readFileSync(cli)),'217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530')
 const local=path.join(__dirname,'opt-check-'+require('node:crypto').randomUUID()+'.local')
 fs.mkdirSync(local)
 const file=n=>path.join(local,n),logs={}
 function trial(id,source,code=''){
  const input=id+'.inp',out=id+'.out',report=id+'.rpt'
  fs.writeFileSync(file(input),source,{flag:'wx'})
  const run=spawnSync(cli,[input,report,out],{cwd:local,windowsHide:true,timeout:30000,env:{...process.env,TMP:local,TEMP:local}})
  if(run.error)throw run.error
  const rpt=fs.readFileSync(file(report),'latin1')
  assert.match(rpt,/5\.1\.010|5\.1\s+\(Build 5\.1\.010\)/)
  if(code){assert.match(rpt,new RegExp('ERROR\\s+'+code+'\\b'));logs[id]={error:code};return}
  assert.doesNotMatch(rpt,/\bERROR\s+\d+/)
  same(run.status,0)
  const result=fs.readFileSync(file(out))
  const summary={sha:sha(result).slice(0,12),periods:result.readInt32LE(result.length-12)}
  logs[id]=summary
  return summary
 }
 const control=trial('baseline',basic)
 same(trial('full',model({INERTIAL_DAMPING:'FULL'}).write()),control)
 for(const k of ['PARTIAL','NONE'])assert.notDeepStrictEqual(trial(k.toLowerCase(),model({INERTIAL_DAMPING:k}).write()),control)
 const all=create(basic)
 for(const k of keys)all.set(k,all.get(k))
 same(trial('explicit',all.write()),control)
 same(trial('follow',model({REPORT_START_DATE:null,REPORT_START_TIME:null}).write()),control)
 same(trial('old',model({SLOPE_WEIGHTING:'NO',COMPATIBILITY:'5'}).write()),control)
 trial('routing',model({INPUT:'YES',CONTROLS:'YES',REPORT_STEP:'00:01:00',ROUTING_STEP:'1.25',SKIP_STEADY_STATE:'YES'}).write())
 trial('reject_adverse',model({FLOW_ROUTING:'KINWAVE'}).write(),115)
 trial('files',directives(basic,['HOTSTART','SAVE','end.hsf'],['OUTFLOWS','SAVE','flow.dat'],['RUNOFF','SAVE','runoff.dat']))
 for(const n of ['end.hsf','flow.dat','runoff.dat'])same(fs.statSync(file(n)).size>24,true)
 trial('reuse',directives(basic,['HOTSTART','USE','end.hsf'],['HOTSTART','SAVE','last.hsf'],['RUNOFF','USE','runoff.dat']))
 same(fs.readFileSync(file('last.hsf')).subarray(0,12).toString(),'SWMM5-HOTSTA')
 for(const [id,line] of Object.entries({rule:'RULE_STEP 00:01:00',method:'SURCHARGE_METHOD EXTRAN',events:'EVENTS YES',date:'SWEEP_START 02/29'}))
  trial('reject_'+id,basic.replace('[OPTIONS]','[OPTIONS]\n'+line),id==='date'?213:205)
 trial('reject_section',basic+'\n[EVENTS]\n07/16/2024 08:00 07/16/2024 12:00\n',205)
 console.log(path.basename(local),JSON.stringify(logs))
}
if(process.argv.includes('--engine'))live()
console.log('opt7',files.length,'examples',checks,'checks')
