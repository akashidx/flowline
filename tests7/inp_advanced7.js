/* node tests7/inp_advanced7.js [--engine]. No add-on downloads, writes only if --engine. */
'use strict'
const fs=require('node:fs'),path=require('node:path'),a=require('node:assert/strict')
const app=path.resolve(__dirname,'../app')
global.window=global
require(path.join(app,'ui/inp.js'))
require(path.join(app,'ui/advanced7.js'))
let count=0
function ok(value,desc){a.ok(value,desc);count++}
function eq(value,expected){a.deepEqual(value,expected);count++}
function bad(fn,re){a.throws(fn,re);count++}
function db(text){return Flow7Advanced.create(text,true)}
function put(text,section,mutate,index=-1){
 const view=db(text),draft=view.draft(section,index)
 mutate(draft,view)
 return view.proposed(draft).apply()
}
function del(text,s,i){const view=db(text);return view.proposed(view.draft(s,i),true).apply()}
const original=fs.readFileSync(path.join(app,'examples/WaterQuality.inp'),'utf8')
const gw='\n[AQUIFERS]\nAQ1 0.5 0.1 0.3 10 10 12 0.35 3 0.15 10 14 0.25\n[GROUNDWATER]\nS1 AQ1 J3 23 0.01 1 0 1 0 0 *\n'
let text=original+gw
const dates=['02/29/2024','02/29/2023']
text=put(text,'TREATMENT',x=>x.expr='1-EXP(-0.0001*DT)')
text=put(text,'GWF',x=>x.expr='0.001*(HGW-HSW)')
text=put(text,'GWF',x=>{x.target='DEEP';x.expr='0.0001*KS'})
text=put(text,'CONTROLS',(x,b)=>{
 x.id='J1_watch'
 x.when[0].value='0.15'
 x.when.push({join:'OR',lhs:{type:'SIMULATION',attr:'CLOCKTIME'},op:'<',value:'08:12:00',rhs:null})
 x.when.push({join:'AND',lhs:{type:'NODE',id:'J1',attr:'HEAD'},op:'>',rhs:{type:'NODE',id:'J2',attr:'HEAD'}})
 x.yes[0].args=['CLOSED']
 x.no.push(b.newAct());x.priority='2.5'
})
text=put(text,'HYDROGRAPHS',(x,b)=>{
 x.responses[0].args=['0.02','0.3','2','0.1','0.03','0.02']
 x.responses.push({...b.response(),period:'JUL',args:['0.01','0.2','1','','','']})
 x.responses.push({...b.response(),speed:'MEDIUM',args:['0.05','0.25','1','','','']})
})
text=put(text,'RDII',x=>x.area='0.05')
text=put(text,'ADJUSTMENTS',x=>{x.type='RAINFALL';x.values.fill('1');x.values[6]='1.1'})
text=put(text,'REPORT',x=>{x.scope='SOME';x.items=['J1','J3','J4']},db(text).table.REPORT.findIndex(r=>r.tag==='NODES'))
text=put(text,'REPORT',x=>x.scope='YES',db(text).table.REPORT.findIndex(r=>r.tag==='CONTROLS'))
bad(()=>put(text,'REPORT',x=>x.type='NODESTATS'))
const verify=db(text)
bad(()=>del(text,'AQUIFERS',0),/reference/)
bad(()=>del(text,'GROUNDWATER',0),/GWF/)
bad(()=>put(text,'AQUIFERS',x=>x.values[1]='0.15',0))
bad(()=>put(text,'AQUIFERS',x=>x.values[11]='24',0))
bad(()=>put(text,'GROUNDWATER',x=>x.values[3]='10',0))
eq(put(text,'AQUIFERS',x=>x.values[0]='Drift',0),text.replaceAll('AQ1','Drift'))
ok(put(text,'GROUNDWATER',x=>x.values[10]='',0).includes(' 0 *'))
bad(()=>put(text.replace('S1 LATERAL','S1 LAT'),'GWF',x=>x.expr='0'))
for(const k in verify.table)for(const v of verify.table[k]){
 const obj=verify.draft(k,v.index)
 ok(!obj.locked,k)
 eq(verify.proposed(obj).apply(),text)
}
for(const expr of ['SQRT(','9abc','2**3','3 +','1/0','0/0','-0.5','0.3;X','R_TSS','OTHER','0.5 * -1','DEPTH^DEPTH','MIN(0.5,1)','0.5\nx','1.001','1e999','1 .5']){
 bad(()=>put(text,'TREATMENT',x=>x.expr=expr,0))
}
bad(()=>put(text,'GWF',x=>x.expr='0.5*Q',1))
bad(()=>put(text,'GWF',x=>x.id='S10',1))
bad(()=>put(text,'GWF',x=>x.target='DEEP',0))
const src=text+'\n[POLLUTANTS]\nZINC MG/L 0 0 0 0\n'
const chained=put(src,'TREATMENT',x=>{x.target='ZINC';x.expr='R_TSS * 0.1'})
bad(()=>del(chained,'TREATMENT',0),/referenced/i)
bad(()=>put(chained,'TREATMENT',x=>x.expr='R_ZINC',0),/cycl/i)
bad(()=>put(text,'HYDROGRAPHS',x=>{x.responses[1].args[0]='1'},0),/JUL/)
bad(()=>put(text,'HYDROGRAPHS',x=>{x.responses[0].args[5]='1.0'},0))
bad(()=>put(text,'HYDROGRAPHS',x=>{x.responses.reverse()},0))
bad(()=>del(text,'HYDROGRAPHS',0),/RDII/)
const renamed=put(text,'HYDROGRAPHS',x=>x.id='renamed',0)
eq(Inp.parse(renamed).rows('RDII'),[['J1','renamed','0.05']])
const reduced=del(del(renamed,'RDII',0),'HYDROGRAPHS',0)
eq(db(reduced).table.HYDROGRAPHS.length,0)
bad(()=>put(text,'RDII',x=>x.area='-1',0))
bad(()=>put(text,'RDII',x=>x.group='NO',0))
bad(()=>put(text,'CONTROLS',x=>x.when[0].lhs.id='JX',0))
bad(()=>put(text,'CONTROLS',x=>x.id='D ; X',0))
bad(()=>put(text,'CONTROLS',x=>x.when[1].value='24:30',0))
bad(()=>put(text,'CONTROLS',x=>x.when[0].op='==',0))
bad(()=>put(text,'CONTROLS',x=>x.yes[0].args=['OFF'],0))
bad(()=>put(text,'CONTROLS',x=>x.yes[0].id='X',0))
bad(()=>put(text,'ADJUSTMENTS',x=>x.values[2]='-1',0))
bad(()=>put(text,'ADJUSTMENTS',x=>x.values.pop(),0))
const checks='[JUNCTIONS]\r\n'+Array.from({length:80},(_,i)=>'J'+i+' 10').join('\r\n')
let checked=put(checks,'REPORT',(x,b)=>{x.type='NODES';x.scope='SOME';x.items=b.ids('NODE')})
eq(Inp.parse(checked).rows('REPORT').length,3)
eq(put(checked,'REPORT',()=>{},0),checked)
bad(()=>put(checked,'REPORT',x=>x.items.push('j2'),0))
const raw='[REPORT]\r\n INPUT Yes   ; keep\r\n[UNRELATED]\r\n original "semi;colon" \r\n[CONTROLS]\r\n   RULE  x ;注释\r\n; line\r\n If  Simulation   TIME  >  2:00   ; T\r\n THEN CONDUIT P1 STATUS = OPEN ; A\r\n[CONDUITS]\r\n P1 J1 J2 90 0.01 0 0\r\n[TITLE]\r\n untouched'
const patched=put(raw,'CONTROLS',x=>x.when[0].value='1:15',0)
eq(patched,raw.replace('2:00','1:15'))
ok(patched.startsWith(raw.split('   RULE')[0])&&patched.endsWith('untouched'))
ok(!patched.replaceAll('\r\n','').includes('\n'))
const comments=del(raw,'CONTROLS',0)
for(const c of [';注释','; line','; T','; A'])ok(comments.includes(c))
ok(db('[HYDROGRAPHS]\nH G\nH ALL 0.1 2 3 4 5 6 7 8 9').draft('HYDROGRAPHS',0).locked)
ok(db('[CONTROLS]\nRULE bad\nUNKNOWN per').draft('CONTROLS',0).locked)
eq(db('[OPTIONS]\nFLOW_UNITS CFS').unit.area,'ac')
eq(db('[OPTIONS]\nFLOW_UNITS MLD').unit.length,'m')
const setup=original+'\n[PUMPS]\nM1 J1 J2 Lift OFF 0 0\n[CURVES]\nLift PUMP3 0 2\nLift 5 0\nGate CONTROL 0 0\nGate 2 1\n[TIMESERIES]\nThrottle 0:00 0.1\nThrottle 04:00 0.2\n'
const complex=put(setup,'CONTROLS',(d,v)=>{
 d.id='Pump'
 d.when=[{lhs:{type:'SIMULATION',attr:'DATE'},op:'>',value:dates[0]},{join:'AND',lhs:{type:'PUMP',attr:'TIMECLOSED',id:'M1'},op:'>=',value:'0:01'}]
 d.yes=[{type:'PUMP',attr:'SETTING',id:'M1',method:'PID',args:['1','1','0']}]
 d.no=[{type:'PUMP',attr:'STATUS',id:'M1',method:'VALUE',args:['OFF']}]
})
bad(()=>put(complex,'CONTROLS',d=>d.when[0].value=dates[1],0))
const pump=put(complex,'CONTROLS',d=>Object.assign(d.yes[0],{method:'CURVE',args:['Gate']}),0)
const second=put(pump,'CONTROLS',d=>Object.assign(d.yes[0],{method:'TIMESERIES',args:['Throttle']}),0)
eq(put(pump,'CONTROLS',()=>{},0),pump)
eq(put(second,'CONTROLS',()=>{},0),second)
eq(put(complex,'CONTROLS',()=>{},0),complex)
// Typed inflows, time multipliers and grouped water-quality records.
let water=original
for(const [type,n] of Object.entries({DAILY:7,MONTHLY:12,HOURLY:24,WEEKEND:24})){
 water=put(water,'PATTERNS',d=>{d.id=type+'_1';d.type=type;d.values=Array.from({length:n},(_,j)=>j===0?'0.8':j===1?'1.2':'1')})
 const index=db(water).table.PATTERNS.length-1
 eq(db(water).draft('PATTERNS',index).values.length,n)
 eq(put(water,'PATTERNS',()=>{},index),water)
}
water=put(water,'INFLOWS',d=>{d.id='J2';d.values[2]='8';d.pattern='DAILY_1'})
ok(water.includes('J2 FLOW "" FLOW 1 1 8 DAILY_1'))
water=put(water,'POLLUTANTS',d=>{d.values[0]='Zn';d.values[1]='UG/L';d.values[9]='1.5';d.values[7]='TSS';d.values[8]='0.003'})
water=put(water,'INFLOWS',d=>{d.id='J2';d.target='Zn';d.type='MASS';d.values=['0.005','1','100']})
water=put(water,'DWF',d=>{d.id='J4';d.average='4';d.values=['DAILY_1','MONTHLY_1','WEEKEND_1','HOURLY_1']})
water=put(water,'DWF',d=>{d.id='J4';d.target='TSS';d.average='35';d.values=['','','WEEKEND_1','']})
water=put(water,'LANDUSES',d=>{d.values=['Park','14','0.4','2']})
water=put(water,'COVERAGES',d=>{d.pairs[0].amount='85';d.pairs.push({id:'Park',amount:'15'})},0)
water=put(water,'LOADINGS',d=>{d.id='S1';d.pairs=[{id:'TSS',amount:'0.6'},{id:'Zn',amount:'0.04'}]})
water=put(water,'BUILDUP',d=>{d.id='Park';d.target='TSS';d.values=['2','0.2','1','AREA']})
water=put(water,'WASHOFF',d=>{d.id='Park';d.target='TSS';d.type='EXP';d.values=['0.5','1.1','20','25']})
water=put(water,'BUILDUP',d=>{d.id='Urban';d.target='Zn';d.type='SAT';d.values=['0.2','0','3','AREA']})
water=put(water,'WASHOFF',d=>{d.id='Urban';d.target='Zn';d.type='RC';d.values=['0.001','1.05','5','0']})
for(const s of ['POLLUTANTS','LANDUSES','COVERAGES','LOADINGS','DWF','INFLOWS','BUILDUP','WASHOFF']){
 const items=db(water).table[s]
 for(const item of items.slice(0,2))eq(put(water,s,()=>{},item.index),water)
}
for(const s of ['POLLUTANTS','LANDUSES','PATTERNS'])bad(()=>del(water,s,0),/referenced/)
bad(()=>put(water,'PATTERNS',d=>d.values[0]='-1',1))
bad(()=>put(water,'PATTERNS',d=>d.id='other',0),/referenced/)
bad(()=>put(water,'INFLOWS',d=>d.values[0]='0',1),/positive/)
bad(()=>put(water,'INFLOWS',d=>d.series='no_series',0),/reference/)
bad(()=>put(water,'DWF',d=>d.values[3]='MONTHLY_1',0),/override/)
bad(()=>put(water,'COVERAGES',d=>d.pairs[0].amount='99',0),/exceeds/)
bad(()=>put(water,'LOADINGS',d=>d.pairs[0].amount='-1',0))
bad(()=>put(water,'LOADINGS',d=>d.pairs[0].id='zn',0),/Duplicate/)
bad(()=>put(water,'BUILDUP',d=>d.values[2]='12',0))
bad(()=>put(water,'WASHOFF',d=>d.values[3]='101',1))
bad(()=>put(water,'POLLUTANTS',d=>d.values[7]='Zn',0),/Circular/)
bad(()=>put(water,'POLLUTANTS',d=>d.values[1]='UG/L',0),/referenced/)
bad(()=>put(water,'LANDUSES',d=>d.values[2]='55',0))
const paired=water.replace(/S1 Urban 85\s+S1 Park 15/,'S1  Urban 85   Park 15 ; group')
ok(put(paired,'COVERAGES',d=>d.pairs[1].amount='14',0).includes('S1  Urban 85   Park 14 ; group'))
bad(()=>put(water,'INFLOWS',d=>d.series='Storm',0),/rain gage/)
bad(()=>put(second,'CONTROLS',d=>d.yes[0].args[0]='Storm',0),/rain gage/)
const flowOnly=original+'\n[TIMESERIES]\nInputQ 0:00 0\nInputQ 2:00 2\n[INFLOWS]\nJ2 FLOW InputQ\n'
eq(put(flowOnly,'INFLOWS',()=>{},0),flowOnly)
const hourly=original+'\n[PATTERNS]\nPat HOURLY 1.1 0.9 ; leading\nPat 0.85 1.15 ; trailing\n'
eq(put(hourly,'PATTERNS',()=>{},0),hourly)
ok(put(hourly,'PATTERNS',d=>d.values[23]='0.5',0).includes('0.85 1.15 ; trailing'))
const quality=put(water+'\n[TIMESERIES]\nSolid 0:00 0.01\nSolid 2:00 0.02\n','BUILDUP',d=>{d.type='EXT';d.values=['5','1','Solid','AREA']},0)
let weather=water+'\n[TIMESERIES]\nCold 0:00 -1.5\nCold 2:00 0.8\nCold 4:00 1.5\n'
const atm=(type,values,mode='')=>{weather=put(weather,'TEMPERATURE',x=>Object.assign(x,{type,values,mode}))}
atm('TIMESERIES',['Cold'])
atm('WINDSPEED',Array(12).fill('4.5'),'MONTHLY')
atm('SNOWMELT',['0','0.5','0.6','30','50','0'])
atm('ADC',Array.from({length:10},(_,i)=>String(i/10)),'IMPERV')
atm('ADC',Array(10).fill('1'),'PERV')
weather=put(weather,'EVAPORATION',x=>Object.assign(x,{type:'MONTHLY',values:Array(12).fill('1.5')}),0)
weather=put(weather,'EVAPORATION',x=>Object.assign(x,{type:'RECOVERY',values:['MONTHLY_1']}))
weather=put(weather,'EVAPORATION',x=>Object.assign(x,{type:'DRY_ONLY',values:['YES']}))
weather=put(weather,'SNOWPACKS',x=>{
 x.id='North'
 for(const [i,r] of x.snow.entries())r.values=['0.1','0.5','0','0.25','5','1',i?'30':'0.2']
 x.snow.push({type:'REMOVAL',values:['10','0.2','0.1','0.2','0.1','0','']})
})
weather=weather.replace(/^(S1\s+RG1[^\r\n]*)/m,'$1 North')
ok(weather.includes('North REMOVAL 10 0.2 0.1 0.2 0.1 0'))
for(const s of ['TEMPERATURE','SNOWPACKS','EVAPORATION']){
 for(const q of db(weather).table[s])eq(put(weather,s,()=>{},q.index),weather)
}
bad(()=>put(weather,'TEMPERATURE',d=>d.values[4]='90',2))
bad(()=>put(weather,'TEMPERATURE',d=>d.values[1]='1.01',3))
bad(()=>put(weather,'TEMPERATURE',d=>d.mode='PERV',3))
bad(()=>put(weather,'EVAPORATION',d=>d.values[0]='DAILY_1',1))
bad(()=>put(weather,'EVAPORATION',d=>Object.assign(d,{type:'TEMPERATURE',values:[]}),0))
bad(()=>put(weather,'SNOWPACKS',d=>d.snow[0].values[5]='2',0))
bad(()=>put(weather,'SNOWPACKS',d=>d.snow[3].values[1]='0.8',0))
bad(()=>put(weather,'SNOWPACKS',d=>d.snow[3].values[5]='0.1',0))
bad(()=>del(weather,'SNOWPACKS',0))
const localFile=put(original,'TEMPERATURE',d=>Object.assign(d,{type:'FILE',values:['Data Folder/气象.dat','02/29/2024']}))
ok(localFile.includes('FILE "Data Folder/气象.dat" 02/29/2024'))
const evapFile=put(localFile,'EVAPORATION',d=>Object.assign(d,{type:'FILE',values:Array(12).fill('1')}),0)
bad(()=>del(evapFile,'TEMPERATURE',0))
bad(()=>put(localFile,'TEMPERATURE',d=>d.values[1]='02/29/2023',0))
bad(()=>put(localFile,'TEMPERATURE',d=>d.values[0]='other;bad',0))
// The project's two eight-type examples exercise both SWMM unit systems.
const lidRuns={}
for(const [name,id] of [['LID-Metric','metric'],['LID-US','us']]){
 const fixture=fs.readFileSync(path.join(app,'examples/'+name+'.inp'),'utf8')
 const book=db(fixture)
 eq(book.table.LID_CONTROLS.map(q=>book.draft('LID_CONTROLS',q.index).type),['RG','BC','GR','IT','PP','RB','VS','RD'])
 let updated=fixture
 for(const section of ['LID_CONTROLS','LID_USAGE']){
  for(let i=0;i<8;i++)eq(put(fixture,section,()=>{},i),fixture)
 }
 for(let i=0;i<8;i++){
  updated=put(updated,'LID_CONTROLS',x=>{x.id='Design'+(i+1);x.layers[0].values[0]=String(+x.layers[0].values[0]*1.1)},i)
  updated=put(updated,'LID_USAGE',x=>{x.values[2]='2';x.values[6]='13';x.values[5]='5'},i)
 }
 const target=db(updated)
 for(let i=0;i<8;i++)eq(target.draft('LID_USAGE',i).values[1],'Design'+(i+1))
 const u=target.draft('LID_USAGE',0)
 ok(target.lidArea(u).area>target.lidArea(u).own)
 bad(()=>del(updated,'LID_CONTROLS',1),/linked/)
 bad(()=>put(updated,'LID_CONTROLS',d=>d.layers[1].values[2]='0.03',0),/wilting/)
 bad(()=>put(updated,'LID_CONTROLS',d=>d.layers[3].values[2]='5000',1),/offset/)
 bad(()=>put(updated,'LID_CONTROLS',d=>d.layers[0].values[1]='1',2),/Vegetation/)
 bad(()=>put(updated,'LID_CONTROLS',d=>d.layers[1].values[2]='1',4),/impervious/)
 bad(()=>put(updated,'LID_CONTROLS',d=>d.layers[0].values[2]='0',6),/swale/)
 bad(()=>put(updated,'LID_USAGE',d=>d.values[2]='1.5',0),/integer/)
 bad(()=>put(updated,'LID_USAGE',d=>d.values[3]='500000',0),/area/)
 bad(()=>put(updated,'LID_USAGE',d=>{d.values[0]='S1';d.values[6]='90'},1),/capture/)
 bad(()=>put(updated,'LID_USAGE',d=>d.values[4]='0',6),/Swales/)
 bad(()=>put(updated,'LID_USAGE',d=>d.values[9]='S2',1),/destination/)
 ok(put(updated,'LID_USAGE',d=>d.values[9]='Out',1).includes('5 13 0 * Out'))
 ok(put(updated,'LID_USAGE',d=>d.values[8]='Files/X data.txt',1).includes('"Files/X data.txt"'))
 updated=put(updated,'LID_USAGE',d=>{d.values[8]='lid_'+id+'.txt';d.values[9]='Out'},1)
 bad(()=>put(updated,'LID_USAGE',d=>d.values[8]='LID_'+id+'.txt',3),/Duplicate/)
 lidRuns[id]=updated
}
let multiLid=fs.readFileSync(path.join(app,'examples/RainGarden.inp'),'utf8')
multiLid=multiLid.replace('S2 Garden 6','S2  Garden  6').replace('8 0 50 0','8 0 50 0 ; linked')
const joined=put(multiLid,'LID_CONTROLS',d=>d.id='Meadow',0)
ok(joined.includes('S2  Meadow  6')&&joined.includes('S6 Meadow 8')&&joined.includes('; linked'))
const later=joined.replace('Meadow SOIL','Meadow REMOVALS TSS 50\nMeadow SOIL')
ok(db(later).draft('LID_CONTROLS',0).locked)
bad(()=>put(later,'LID_USAGE',()=>{},0),/linked/)
const patch=put(original,'LID_CONTROLS',d=>{d.id='Garden';d.layers[0].values=['150','0.1','0.1','1','0'];d.layers[1].values=['450','0.45','0.24','0.1','10','10','60']})
const garden=put(patch,'LID_USAGE',d=>{d.values=['S1','Garden','2','110','10','5','50','0','','']})
ok(garden.includes('S1 Garden 2 110 10 5 50 0'))
console.log('PASS',count,'checks')
if(process.argv.includes('--engine')){
 const cli=path.join(app,'engine/swmm5.exe')
 const digest=require('node:crypto').createHash('sha256').update(fs.readFileSync(cli)).digest('hex')
 eq(digest,'217e16a3f8aab809ed188a7fe9e65361d3277540c5496fdaf1ce6caa36790530')
 const root=path.join(__dirname,'inp-run-'+require('node:crypto').randomUUID()+'.local')
 fs.mkdirSync(root)
 console.log('Test data',path.basename(root))
 for(const [id,data]of Object.entries({advanced:text,pid:complex,curve:pump,series:second,water,quality,weather,...lidRuns,garden})){
  fs.writeFileSync(path.join(root,id+'.inp'),data,{flag:'wx'})
  const r=require('node:child_process').spawnSync(cli,[id+'.inp',id+'.rpt',id+'.out'],{cwd:root,windowsHide:true,timeout:30000,env:{...process.env,TMP:root,TEMP:root}})
  const rpt=fs.readFileSync(path.join(root,id+'.rpt'),'utf8')
  const errors=rpt.match(/^.*ERROR \d+.*$/gmi)||[]
  console.log(id,'status',r.status,'errors',errors,'warnings',rpt.match(/^.*WARNING \d+.*$/gmi)||[])
  eq(errors,[])
  eq(r.status,0)
  ok(fs.statSync(path.join(root,id+'.out')).size>100)
  if(id==='advanced')ok(rpt.includes('Control Actions Taken'),'control report')
  if(id==='metric'||id==='us'){
   ok(rpt.includes('LID Performance Summary'))
   for(let i=1;i<=8;i++)ok(rpt.includes('Design'+i))
   ok(fs.statSync(path.join(root,'lid_'+id+'.txt')).size>200)
  }
 }
}
