/* Exercise the actual editor and line-preserving parser using Node core only. */
'use strict';
const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const app=path.resolve(__dirname,'../app'),get=f=>fs.readFileSync(path.join(app,f),'utf8');
const c={lang:'en'};c.window=c;vm.createContext(c);
vm.runInContext(get('ui/inp.js'),c);
vm.runInContext(get('ui/channel7.js').replace('window.Flow7Channel={open};',
 'window.channel={read,draft,fresh,check,geometry,records,splice,refs,rewrite,paste,depthWarnings};'),c);
const t=c.channel,normalize=x=>JSON.parse(JSON.stringify(x));
const src=get('examples/Brookside.inp').replace('INPUT NO','INPUT YES'),empty=t.read(src);
const mk=()=>Object.assign(t.fresh('River7'),{nl:'0.041',nr:'0.051',nm:'0.031',left:'2',right:'6',desc:'Measured example',
 points:t.paste('0 3\n2 2\n3 0\n5 0\n6 2\n8 3\n9 4',false)});
const d=mk(),p=t.check(d,[]),wet=t.geometry(p,4);
assert.deepEqual(normalize(t.depthWarnings(c.Inp.parse(src),['P1'],4)),['J1','J2']);
assert.deepEqual(normalize(t.depthWarnings(c.Inp.parse(src),['P1'],2.4)),[]);
assert.equal(t.check({...d,left:0,right:0},[]).left,0);
assert.equal(wet.area,20.5);assert.equal(wet.width,9);assert.equal(t.geometry(p,0).width,0);
assert.equal(t.geometry(p,1).area,2.5);assert.equal(t.geometry(p,1).width,3);
const multi=Object.assign(mk(),{points:[[0,3],[2,1],[4,3],[6,1],[8,3]]});
const pockets=t.geometry(t.check(multi,[]),1);assert.equal(pockets.wet.length,2);assert.equal(pockets.area,2);
const vertical=Object.assign(mk(),{left:0,right:8,points:[[0,2],[0,0],[8,0],[8,2]]});
assert.equal(t.geometry(t.check(vertical,[]),1).area,8);
assert.deepEqual(normalize(t.paste('3,0\n2,2\n0,3',true)),[['0','3'],['2','2'],['3','0']]);
assert.throws(()=>t.paste('3;foo\n1 5',false));
for(const bad of [{id:'two words'},{id:'X;2'},{id:'[S]'},{left:'10'}, {width:'-3'}, {points:[[0,0],[0,1],[0,0],[8,8]]},
 {points:[[1,3],[0,0],[8,3]]},{points:[[1,2],[8,2]]},{points:[[1,2],['',1],[8,2]]},{nm:0},{nl:-1},{nm:'NaN'},
 {points:Array(1500).fill([0,0])}]){
 assert.throws(()=>t.check({...d,...bad},[]))
}
assert.throws(()=>t.read('[TRANSECTS]\nNC 0 0 0.02\nX1 T 2 0 1 0 0 0 0 0\nGR 1 2 3'));
assert.throws(()=>t.rewrite(src,empty,null,d,'P1'));
assert.throws(()=>t.rewrite(src+';stale',empty,null,d,'P1',true));
const model1=t.rewrite(src,empty,null,d,'P1',true);
const a=t.read(model1),old=a.groups[0];
assert.equal(old.id,'River7');assert.equal(old.points.length,7);assert.equal(old.desc,d.desc);
assert.deepEqual(normalize(old.points),normalize(d.points));
assert.deepEqual(normalize(old.x),['X1','River7','7','2','6','0','0','1','1','0']);
assert.equal(t.rewrite(model1,a,old,t.draft(old)),model1);
assert.ok(model1.includes('[TRANSECTS]')&&model1.includes('GR  3  0  2  2  0  3'));
assert.deepEqual(normalize(t.refs(c.Inp.parse(model1),'river7')),['P1']);
assert.throws(()=>t.rewrite(model1,a,null,{...mk(),id:'RIVER7'}));
const attached=t.rewrite(model1,a,old,t.draft(old),'P2',true),b=t.read(attached);
const renamed=t.rewrite(attached,b,b.groups[0],{...t.draft(b.groups[0]),id:'Brook7'});
assert.deepEqual(normalize(t.refs(c.Inp.parse(renamed),'Brook7')),['P1','P2']);
const next=t.rewrite(model1,a,null,{...mk(),id:'Side7',width:'2',offset:'10'},'P2',true);
const two=t.read(next);assert.equal(two.groups.length,2);assert.equal(t.check(t.draft(two.groups[1]),two.groups,two.groups[1]).bottom,10);
const modified=t.rewrite(next,two,two.groups[0],{...d,desc:'Updated',width:'2',offset:'-5'});
const real=t.read(modified);assert.equal(real.groups[0].desc,'Updated');assert.deepEqual(normalize(t.draft(real.groups[1])),normalize(t.draft(two.groups[1])));
const raw=src+'\n[TRANSECTS]\n;Existing\nNC 0.041 0.051 0.031 ; Main\nX1 River7 7 2 6 0 0 1 1 0 ; section\nGR 3 0 2 2 0 3 0 5 2 6 3 8 4 9 ; Points';
const end=t.read(raw),tail=t.rewrite(raw,end,end.groups[0],d,'P1',true);
assert.ok(tail.includes('; Main')&&tail.includes('; section')&&tail.includes('; Points')&&tail.trim().endsWith('[TAGS]'));
const short=t.read(tail);
const fewer=t.rewrite(tail,short,short.groups[0],{...d,points:[[0,4],[4,0],[8,4]]});
assert.ok(fewer.includes('; Points'));assert.equal(t.read(fewer).groups[0].points.length,3);
const badCulvert=src.replace('P1  CIRCULAR  0.75  0  0  0  1','P1  CIRCULAR  0.75  0  0  0  2');
assert.throws(()=>t.rewrite(badCulvert,t.read(badCulvert),null,d,'P1',true));
const report={normal:model1,both:next,rename:renamed,change:modified,tail,vertical:t.rewrite(src,empty,null,vertical,'P1',true),
 fresh:t.rewrite(src,empty,null,t.fresh('XS1'),'P1',true),free:t.rewrite(src,empty,null,d),
 length:t.rewrite(src,empty,null,{...d,length:2},'P1',true),english:t.rewrite(src.replace('FLOW_UNITS           LPS','FLOW_UNITS           CFS'),t.read(src.replace('FLOW_UNITS           LPS','FLOW_UNITS           CFS')),null,d,'P1',true)};
if(process.argv.includes('--fixtures'))process.stdout.write(JSON.stringify(report));
else console.log('PASS channel7: GR / X1 / NC, survey ordering, area, split pools, vertical banks, links, rename, stale input, comments and EOF.');
