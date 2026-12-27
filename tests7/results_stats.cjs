/* node tests7/results_stats.cjs  [optional JSON from results_view.py --samples] */
'use strict';
const assert=require('node:assert/strict');
require('../app/ui/observations.js');
const J=require('../app/ui/analytics7.js');
const sys=[{unit:'mm/h',code:1},{unit:'L/s',code:4}];
const source='[OPTIONS]\nSTART_DATE 12/31/2023\nSTART_TIME 23:50:00\n';
const m={start:'2023-12-31T23:55:00',step:300,n:12,flow:'LPS',ids:{sys:['System'],sub:['S1','S2']},
  vars:{sys,sub:[...sys,{unit:'mg/L',code:8},{unit:'μg/L',code:9}],link:[{unit:'L/s',code:0}]}};
const c={begin:0,end:11,epoch:Date.parse(m.start+'Z'),step:m.step,period:'event',threshold:0,minVolume:0,gap:0,absolute:false};
const d=J.measures(m,'sys',1),q=[1,0,2,0,0,1,0,0,0,1,0,3];
const make=(cfg={},a=q)=>J.events(a,null,d,{...c,...cfg});
const close=(a,b)=>assert(Math.abs(a-b)<=Math.max(1e-12,Math.abs(b)*1e-11),a+' != '+b);
assert.equal(make().list.length,5);
assert.equal(make({gap:300/3600}).list.length,5);
assert.equal(make({gap:301/3600}).list.length,3);
assert.equal(make({gap:6}).list.length,1);
assert.equal(make({gap:6},[1,0,2,null,0,1,0,0,0,1,0,3]).list.length,2);
assert.equal(make({threshold:3}).list.length,0);
assert.equal(make({threshold:null}).list[0].n,12);
assert.equal(make({minVolume:.3}).list.length,2);
const only=make({gap:6}).list[0];
close(only.span,1);close(only.active,5/12);close(only.total,2.4);close(only.sum,1.6);assert.equal(only.at,11);
for(const period of ['day','month','year'])assert.deepEqual(make({period}).list.map(x=>x.n),[1,4]);
const intervals=J.rank(make().list,'interval',c,0);
assert.equal(intervals.stats.n,4);
close(intervals.ordered[0].interval,1/3);
assert.equal(intervals.ordered[0].years,null);
const annual=J.rank(make().list,'peak',{...c,end:400000},0);
assert.equal(annual.recurrence,true);
assert.deepEqual(annual.ordered.map(x=>x.rank),[1,2,3,3,3]);
assert.deepEqual(annual.ordered.map(x=>x.exceed),[20,40,100,100,100]);
assert.equal(J.rank(make().list,'peak',{...c,end:400000},1).recurrence,false);
assert.equal(J.summary([]).mean,null);
assert.equal(J.summary([1]).sd,null);
assert.equal(J.summary([1,1,1]).skew,null);
close(J.summary([1,2,3]).sd,1);
close(J.summary([1,2,3]).skew,0);
close(J.summary([1,1,2]).skew,Math.sqrt(3));
assert.deepEqual(J.bins([0,1,1,1.5,2],2).map(x=>x.count),[1,4]);
assert.deepEqual(J.bins([7,7],9),[{lo:7,hi:7,count:2}]);
const us={'ft³/s':['CFS',1],'gal/min':['GPM',.13368055555555555/60],
  MGD:['MGD',.13368055555555555*1e6/86400],'m³/s':['CMS',1],'L/s':['LPS',.001],MLD:['MLD',1000/86400]};
for(const [unit,[flow,f]] of Object.entries(us)){
 const v=J.measures({flow,vars:{link:[{unit,code:0}]}},'link',0);
 close(v.k,f);
 assert.equal(v.absolute,true);
 close(J.events([-2,2],null,v,{...c,end:1,absolute:true}).list[0].total,4*f*c.step);
 close(J.events([-2,2],null,v,{...c,end:1,threshold:null}).list[0].total,0);
}
for(const [unit,k] of [['in/h',1/3600],['mm/d',1/86400],['mm/h',1/3600]])close(J.measures({flow:'CFS',vars:{sub:[{unit,code:0}]}},'sub',0).k,k);
const conc=J.measures(m,'sub',2);
assert.equal(conc.mass,'g');assert.equal(conc.flowIndex,1);
const load=J.events([1,2,3],[4,0,4],conc,{...c,end:2}).list[0];
close(load.load,4.8);close(load.total,2.4);close(load.meanLoad,4.8/900);close(load.peakLoad,.012);
assert.throws(()=>J.events([1,2,3],null,conc,{...c,end:2}),/flow/);
const date=J.startOf(source);
assert.equal(date,Date.UTC(2023,11,31,23,50));
const read=(src,k=1)=>J.calibration(src,m,'sub',k,date);
const stations=read('; Synthetic\nS1\n0 0:05 2 ; comment\n0 0:06 3\n0 0:10 3\n0 0:10 3\n0 0:15 NA\n1 0:00 8\nS2\n1/1/2024 00:00 5\n');
assert.equal(stations.length,2);assert(stations[0].synthetic);
assert.deepEqual(stations[0].stats,{matched:2,rows:6,outside:1,offGrid:1,missing:1,invalid:0,duplicates:1});
assert.deepEqual(Array.from(stations[0].column),[[c.epoch,2],[Date.UTC(2024,0,1),3]]);
const exported=J.stationText(m,'sub',1,stations[0],0,11);
const reread=read(exported);
assert.equal(reread.length,1);assert(reread[0].synthetic);
assert.deepEqual([...reread[0].column],[...stations[0].column]);
assert.throws(()=>read(exported,0),/identity/);
assert.throws(()=>J.stationText(m,'sub',2,stations[0],0,11),/allPollutants/);
assert.equal(read('S2\n0 0:10 18 22',3)[0].column.get(Date.UTC(2024,0,1)),22);
assert.throws(()=>read('S1\n0 0:05 2',2),/columns/);
assert.throws(()=>read('S1\n0 0:05 2\n0 0:05 3'),/conflicts/);
assert.throws(()=>read('S5\n0 0:05 2'),/object/);
assert.throws(()=>read('S1\n0 0:05 2\nS1\n0 0:05 2'),/duplicate/);
assert.throws(()=>read('S1\n2/30/2024 00:05 2'),/date/);
assert.throws(()=>read('S1\n0 0:05 3.2e-500'),/value/);
assert.throws(()=>read('S1\n1 0:05 2'),/noMatch/);
assert.throws(()=>J.calibration('S1\n0 0:05 2',m,'sub',1,NaN),/originTime/);
const score=J.paired(q,stations[0],c);
assert.equal(score.n,2);close(score.bias,-2);close(score.rmse,Math.sqrt(5));
assert.equal(score.peakCovered,false);assert.equal(score.lag,null);
assert.equal(J.cell(' =SUM(1,1)'),'"\' =SUM(1,1)"');
assert.equal(J.cell(-2.33123456),'-2.33123456');
const params={...c,t:(z,e)=>e,settings:{grid:true,color:'#087e78',zero:true},
  values:q,stamp:i=>new Date(c.epoch+i*m.step*1000).toISOString(),title:'S1 <script>',subtitle:'5 minutes',unit:'L/s',
  xLabel:'Time',yLabel:'Value',legend:'Test',foot:'Summary',obs:new Map([[0,2],[1,3]]),buckets:J.bins(q,6),...annual,metric:'peak'};
for(const type of ['hist','freq','timeline','scatter','cal','residual']){
 const plot=J.chart({...params,type});
 assert(!/NaN|Infinity|undefined|<script>/i.test(plot.svg),type);
 assert(plot.svg.includes('&lt;script&gt;'));assert.equal(typeof plot.lookup,'function');
}
console.log('Independent event and calibration checks passed');
if(process.argv[2]){
 const docs=JSON.parse(require('fs').readFileSync(process.argv[2],'utf8'));
 const fixture=(nm,kind,id,v)=>{const e=docs[nm],m=e.meta,d=J.measures(m,kind,v),a=e.data[kind][id][v];
  const flow=d.mass?e.data[kind][id][d.flowIndex]:null;
  return J.events(a,flow,d,{...c,threshold:null,end:m.n-1,epoch:Date.parse(m.start+'Z'),step:m.step}).list[0]};
 const run=fixture('Brookside','sys','System',4), rain=fixture('Brookside','sys','System',1);
 close(run.peak,3275.8388671875);close(run.total,10091.989422297477);
 close(rain.total,621.9999866485596/12);
 close(fixture('LID-US','sys','System',4).total,48.041758759878576*300);
 const wq=fixture('WaterQuality','sub','S1',8);
 close(wq.load,wq.total*75);
 console.log('Verified OUT checks passed', {peak:run.peak,runoff:run.total,rain:rain.total,grams:wq.load});
}
