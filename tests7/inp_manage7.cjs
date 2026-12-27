/* No file writes by default. Optional --engine runs the pinned local 5.1.010 solver in a new test directory. */
'use strict'
const fs=require('fs'),path=require('path'),assert=require('assert/strict')
global.window=global
require('../app/ui/inp.js')
require('../app/ui/manage7.js')
const app=path.resolve(__dirname,'../app'),example=n=>fs.readFileSync(path.join(app,'examples/',n+'.inp'),'utf8')
const source=example('Brookside'),M=FlowManage7.create
let n=0
const eq=(x,y)=>{assert.deepEqual(x,y);n++},ok=x=>{assert.ok(x);n++},throws=f=>{assert.throws(f);n++}
const J='JUNCTIONS',S='SUBCATCHMENTS',P='CONDUITS',R='RAINGAGES'
const move=(t,s,id,to)=>{const db=M(t);return db.propose({...db.draft(s,id),id:to}).text}
for(const en of [false,true]){
 for(const file of ['Brookside','RainGarden','LID-US','WaterQuality']){
  const text=example(file),db=M(text,en)
  for(const it of db.items)eq(db.propose(db.draft(it.section,it.id)).text,text)
 }
 const db=M(source,en)
 eq(db.items.length,36)
 for(const [sec,id,target] of [[J,'J1','n7'],[P,'P1','link1'],[S,'S1','a1'],[R,'RG1','g7'],['OUTFALLS','Out1','exit']]){
  const next=move(source,sec,id,target)
  eq(move(next,sec,target,id),source)
 }
 const fixture=source.replaceAll('\r','').replace('J1  18.8','; First note\n; Second line\nJ1  18.8').replace('18.8  3  0  0  0','18.8  3  0  0  0  ; J1 comment').replace('NODES ALL','NODES J1 J11').replace('LINKS ALL','LINKS P3 P1').replace(/Out1  11.9  FREE  NO/,'Out1  11.9  FREE  NO  S1')+
 '\n[TAGS]\nNode J1 East\nLink P1 EW\nSubcatch S1 Lot\n[LABELS]\n1 2 "J1; not an ID" J1 "Arial" 10 0 0\n[PROFILES]\n"Walk" P3 P1\n[CONTROLS]\nRULE J1\nIF NODE J1 DEPTH > NODE J1 DEPTH\nTHEN CONDUIT P1 STATUS = OPEN\nAND PUMP P1 SETTING = CURVE J1\n[GROUNDWATER]\nS1 AQ J1 5 0 0 0 0 0 0\n[INFLOWS]\nJ1 FLOW Storm FLOW 1\n[DWF]\nJ1 FLOW 0\n[TREATMENT]\nJ1 TSS C=1\n[RDII]\nJ1 UH 10\n[HYDROGRAPHS]\nUH RG1\n[SNOWPACKS]\nPack REMOVAL 0 0 0 0 0 0 S1\n[VERTICES]\nP1 10 20\n[DIVIDERS]\nD1 0 P1 OVERFLOW\n[OTHER]\nJ1 P1 S1\n'
 const renamed=move(move(move(move(fixture,J,'J1','N3'),S,'S1','Catch7'),P,'P1','L9'),R,'RG1','SiteRain')
 for(const term of ['; J1 comment','Node N3 East','Link L9 EW','Subcatch Catch7 Lot','"J1; not an ID" N3','"Walk" P3 L9','RULE J1','IF NODE N3 DEPTH > NODE N3 DEPTH','THEN CONDUIT L9 STATUS','AND PUMP L9 SETTING = CURVE J1','Catch7 AQ N3','N3 FLOW Storm','N3 FLOW 0','N3 TSS','N3 UH','UH SiteRain','0 0 0 Catch7','L9 10 20','D1 0 L9','[OTHER]\nJ1 P1 S1','NODES N3 J11','LINKS P3 L9','11.9  FREE  NO  Catch7'])ok(renamed.includes(term))
 const sorted=M(fixture,en).order(J,'J1','down').text
 ok(sorted.indexOf('; First note')>sorted.indexOf('J2  17.4'))
 eq(M(sorted,en).order(J,'J1','up').text,fixture)
 eq(M(sorted,en).order(J,'J1','asc').text,fixture)
 eq(M(fixture,en).draft(J,'J1').note,'First note\nSecond line')
 const CRLF=fixture.replaceAll('\n','\r\n')
 eq(move(move(CRLF,P,'P1','West'),P,'West','P1'),CRLF)
 const note=M(CRLF,en),o=note.draft(J,'J1')
 const next=note.propose({...o,note:'plain\ntext',tag:'side',x:'-15',y:'16',id:'NodeA'}).text
 ok(next.includes('; plain\r\n; text\r\nNodeA  18.8'))
 ok(next.includes('Node NodeA side'))
 ok(next.includes('NodeA  -15  16'))
 const newID=note.propose({...o,tag:''}).text
 ok(!newID.includes('Node J1 East'))
 for(const val of ['J2','S1','J4;comment','*','123 4','ALL','a'.repeat(32),'汉'.repeat(11),''])throws(()=>note.propose({...o,id:val}))
 for(const pair of [{x:''},{y:'1e999'},{note:'; SWMM_SOURCE H'},{fields:['1\r\n2','0']},{tag:'Tag space'},{fields:['1','','2']}])throws(()=>note.propose({...o,...pair}))
 throws(()=>move(fixture+'\n[FILES]\nUSE HOTSTART previous.hsf',J,'J1','NW'))
 throws(()=>M(fixture+'\n[FILES]\nUSE HOTSTART previous.hsf').order(J,'J1','down'))
 for(const bad of ['1cm','0x1000','Infinity','*'])throws(()=>note.propose({...o,fields:[bad,'2']}))
 const river=example('BlenderSite')
 ok(move(river,S,'S1','CourtA').includes(';SWMM_ZONE=Courtyard'))
 throws(()=>move(fixture+'\n[STORAGE]\nJ1 0 0 0 FUNCTIONAL 0 0 1',J,'J1','NW'))
 throws(()=>move(fixture+'\n[SUBCATCHMENTS]\nJ1 RG1 J5 1 10 10 1 0',J,'J1','NW'))
 const copy=M(fixture,en),f=copy.draft(P,'P1','copy')
 const link=copy.propose({...f,id:'Alt',dx:'2',dy:'-3'}).text
 ok(link.includes('Alt  12  17'))
 ok(link.includes('Alt  CIRCULAR'))
 ok(link.includes('Link  Alt  EW'))
 ok(link.includes('CONDUIT P1 STATUS'))
 const added=copy.propose({...copy.draft(J,'J1','copy'),id:'Another'}).text
 ok(!added.includes('Another  FLOW'))
 ok(added.includes('; First note\n; Second line\nAnother'))
 for(const sec of FlowManage7.sections){
  const d=db.draft(sec);if(sec==='DIVIDERS')d.fields[1]='P1'
  ok(db.propose(d).text.includes(d.id+'  '))
 }
}
console.log('PASS',n,'object-management checks')
if(process.argv.includes('--engine')){
 const cli=path.join(app,'engine','swmm5.exe')
 eq(require('crypto').createHash('sha256').update(fs.readFileSync(cli)).digest('hex'),'217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530')
 const dir=path.join(__dirname,'inp-managed-'+require('crypto').randomUUID()+'.local');fs.mkdirSync(dir)
 const net=move(move(move(move(source,J,'J1','N3'),S,'S1','Catch7'),P,'P1','L9'),R,'RG1','SiteRain')
 const db=M(source),rain=example('RainGarden')
 const cases={renamed:net,reordered:M(net).order(P,'L9','desc').text,copyCatch:db.propose({...db.draft(S,'S1','copy'),id:'Lot9',dx:'50'}).text,copyLink:db.propose({...db.draft(P,'P1','copy'),id:'Alt9'}).text,lid:move(rain,S,'S6','Plot6'),newCatch:db.propose(db.draft(S)).text}
 for(const [id,text] of Object.entries(cases)){
  fs.writeFileSync(path.join(dir,id+'.inp'),text,'utf8')
  const r=require('child_process').spawnSync(cli,[id+'.inp',id+'.rpt',id+'.out'],{cwd:dir,windowsHide:true,timeout:15000,env:{...process.env,TEMP:dir,TMP:dir}})
  const rpt=fs.readFileSync(path.join(dir,id+'.rpt'),'utf8')
  eq(r.status,0);eq(rpt.match(/ERROR \d+.*/g),null);ok(rpt.includes('5.1.010'))
 }
 console.log('PASS',Object.keys(cases).length,'local SWMM 5.1.010 runs in',path.basename(dir))
}
