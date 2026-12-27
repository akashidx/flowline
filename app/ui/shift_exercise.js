'use strict';
window.ShiftExercise=(()=>{
 const {items,proof,samples}={"proof":{"map":{"rings":{"S1":[[121.0,435.0],[245.0,420.0],[281.0,504.0],[252.0,620.0],[138.0,592.0],[74.0,525.0]],"S2":[[294.0,504.0],[451.0,507.0],[476.0,616.0],[381.0,645.0],[264.0,624.0]],"S3":[[462.0,497.0],[626.0,426.0],[687.0,538.0],[599.0,584.0],[490.0,613.0]],"S4":[[640.0,420.0],[807.0,303.0],[910.0,389.0],[837.0,463.0],[701.0,530.0]],"S5":[[82.0,343.0],[105.0,263.0],[228.0,204.0],[272.0,323.0],[244.0,404.0],[113.0,419.0]],"S6":[[285.0,322.0],[320.0,292.0],[416.0,343.0],[446.0,491.0],[292.0,488.0],[259.0,411.0]],"S7":[[434.0,341.0],[573.0,303.0],[619.0,412.0],[461.0,482.0]],"S8":[[587.0,298.0],[742.0,224.0],[798.0,290.0],[632.0,406.0]],"S9":[[89.0,164.0],[178.0,77.0],[264.0,96.0],[228.0,189.0],[101.0,247.0]],"S10":[[278.0,92.0],[463.0,170.0],[412.0,325.0],[320.0,276.0],[283.0,305.0],[241.0,193.0]],"S11":[[474.0,163.0],[489.0,88.0],[624.0,151.0],[571.0,287.0],[427.0,327.0]],"S12":[[639.0,148.0],[685.0,121.0],[737.0,210.0],[589.0,281.0]]},"exclusions":[]},"capacity":{"protected":["S1"]}},"items":[{"zone":"S3","index":1,"method":"deseal","area":399.99996148000025,"clearance":53.464382750930724,"xy":[[598.1451920105003,500.8630536922489],[603.1156751022729,512.3441695740696],[600.9454641722567,517.8280358986007],[589.4643482904361,522.7985189903732],[583.980481965905,520.6283080603571],[579.0099988741325,509.14719217853633],[581.1802098041486,503.66332585400534],[592.6613256859692,498.6928427622329]]},{"zone":"S6","index":1,"method":"rg","area":400.0,"clearance":65.05184400914892,"xy":[[345.3467593492175,400.01656773945206],[357.857624192642,400.01656773945206],[362.0279124737835,404.18685602059355],[362.0279124737835,416.69772086401804],[357.857624192642,420.86800914515953],[345.3467593492175,420.86800914515953],[341.176471068076,416.69772086401804],[341.176471068076,404.18685602059355]]}],"samples":[{"dx":0,"dy":0,"distance":65.05184400914892,"cause":"unchanged","allowed":false,"points":[[362.0279124737835,404.18685602059355],[425.78314163996845,391.2634987571777]],"required":1.0,"limit":"S6"},{"dx":130,"dy":-5,"distance":0.0,"cause":"other_zone","allowed":false,"points":[[475.3467593492175,395.01656773945206],[475.3467593492175,395.01656773945206]],"required":1.0,"limit":"S7"},{"dx":12,"dy":6,"distance":54.48300285044125,"cause":"ok","allowed":true,"points":[[374.0279124737835,410.18685602059355],[427.42495886501666,399.363130400749]],"required":1.0,"limit":"S6"},{"dx":7.16911765,"dy":2.75735294,"distance":58.57340380550352,"cause":"ok","allowed":true,"points":[[369.19703012378346,406.9442089605935],[426.6029475046676,395.30787435636023]],"required":1.0,"limit":"S6"},{"dx":9.16911765,"dy":1.75735294,"distance":56.41460542346172,"cause":"ok","allowed":true,"points":[[371.19703012378346,405.9442089605935],[426.48717834136295,394.73674648405716]],"required":1.0,"limit":"S6"},{"dx":6.16911765,"dy":3.75735294,"distance":59.75213421042205,"cause":"ok","allowed":true,"points":[[368.19703012378346,407.9442089605935],[426.7581834281898,396.07370491240306]],"required":1.0,"limit":"S6"}]}
 let pos=0,votes=Array(6).fill(-1)
 function page(en){
   const t=(a,b)=>en?b:a
   const menu=[t('原位','Start'),t('越界','Too far'),t('手动','In plan'),'PSD','Blender','SketchUp']
   const sample=samples[pos],busy=pos===1,verdict=votes[pos]
   const lines=[
     t('花园挡住了入口，设计师想挪开它。先点「越界」，看看最远能不能挪到隔壁。','The garden blocks the entrance. Select Too far to test the neighbouring parcel.'),
     t('这一步进入了 S7，会被拒绝。点「手动」把花园移回 S6。','The footprint enters S7. That move is blocked. Select In plan to move it back inside S6.'),
     t('满足 1 m 退距。再点 PSD，试试美术同事从原位提出的新位置。','The 1 m setback is met. Select PSD to try a different proposal from the original position.'),
     t('图层向右移 39 像素、向上移 15 像素。按这张底图的 5.44 px/m 换算。点 Blender 接着改。','The layer moved 39 pixels right and 15 up. This template uses 5.44 px/m. Continue with Blender.'),
     t('从 PSD 的位置再向右移 2 m，向下移 1 m。点 SketchUp 看最后一轮。','From the PSD position, move right 2 m and down 1 m. Select SketchUp for the last change.'),
     t('从上一步再向左移 3 m，向上移 2 m。可以点回任一步比较，读数均相对原位。','Move left 3 m and up 2 m from the last step. Revisit any step. All offsets use the original as zero.')
   ]
   const metric=(label,v)=>`<div><small>${label}</small><b>${v.toFixed(3)} m</b></div>`
   const [question,correct,why]=[
    [t('能把净距当作花园直径吗？','Is clearance the diameter of the garden?'),1,t('净距从花园边缘量到最近限制。先看限制来自哪一条边。','Clearance is measured from the footprint to its nearest constraint. Identify that edge first.')],
    [t('只要隔壁有空地，就能跨过去吗？','Can we cross the boundary if the next parcel has room?'),1,t('S7 由另一组汇水参数控制。需按真实分区重新选址、建模和模拟。','S7 has different catchment inputs. Revisit placement, drainage and simulation before switching parcels.')],
    [t('这个位置满足设定的 1 m 退距吗？','Does this position meet the 1 m setback?'),0,t('54.483 m 大于 1 m。仍需检查树木、管线和入水标高。','54.483 m exceeds 1 m. Trees, buried utilities and inlet levels still need checks.')],
    [t('向上 15 像素，场地 Y 是正值吗？','Is a 15-pixel upward move positive in site Y?'),0,t('画布向下为正，场地向上为正。15 除以 5.44 得到约 2.757 m。','Canvas Y points down and site Y points up. Divide 15 by 5.44 to obtain about 2.757 m.')],
    [t('表里 X 应该只写本次的 2 m 吗？','Should X show just the latest 2 m move?'),1,t('表中始终相对原位。7.169 加 2，累计是 9.169 m。','The readout is relative to the original. Adding 2 to 7.169 gives a total of 9.169 m.')],
    [t('SketchUp 比 Blender 的净距大，能说削峰更好吗？','Does more clearance than in Blender prove a greater peak reduction?'),1,t('只变了位置。S6 的面积和接入参数没变，三次使用同一份模拟结果。若实际接水条件变化，需要改模型再算。','Only the position changed. Area and drainage inputs stayed fixed, so all three edits share one result. If the real drainage path changes, update the model and rerun.')]
   ][pos]
   return `<section class="lc-relay">
    <div class="lc-relayTop"><b>${t('练习 · 溪畔社区 S6','Example · Brookside S6')}　400 m²</b><span>${t('实测步骤回放 · 不操作当前工程','Recorded steps · project stays unchanged')}</span></div>
    <div class="lc-relayBar">${menu.map((s,n)=>`<button data-learn="relay" data-key="${n}" aria-pressed="${pos===n}">${n+1}　${s}</button>`).join('')}</div>
    <div class="lc-relayBody"><div class="lc-fixedMap"></div><div class="lc-relaySide">
     <div class="lc-relayData">${metric('X',sample.dx)}${metric('Y',sample.dy)}${metric(t('净距','Clearance'),sample.distance)}</div>
     <p role="status" class="${busy?'lc-caution':''}">${lines[pos]}</p>
     <div class="lc-relayAsk"><strong>${question}</strong>
      <div>${[t('是','Yes'),t('否','No')].map((s,i)=>`<button data-learn="judge" data-key="${i}" aria-pressed="${i===verdict}">${s}</button>`).join('')}</div>
      <div role="status" class="${verdict>=0&&verdict!==correct?'lc-caution':''}">${verdict<0?'':(verdict!==correct?t('再想想。','Try again. '):t('答对了。','Correct. '))+why}</div></div>
    </div></div></section>`
 }
 function draw(host,en){
    const box=host.querySelector('.lc-fixedMap'),map=window.ShiftMap(box,proof,items,(a,b)=>en?b:a,{busy:()=>true})
    const v=samples[pos]
    map.select(items.find(m=>m.zone==='S6'))
    map.set(v.dx,v.dy,v);map.fit('both')
    const svg=box.querySelector('svg')
    svg.setAttribute('aria-label',(en?'S6 offset and clearance in metres':'S6 平移与净距，单位米')+' X '+v.dx.toFixed(3)+' Y '+v.dy.toFixed(3)+' / '+v.distance.toFixed(3))
 }
 function change(host,en,action,key){
    if(action==='relay')pos=key
    else votes[pos]=key
    host.querySelector('.lc-relay').outerHTML=page(en)
    draw(host,en)
    host.querySelector(`[data-learn="${action}"][data-key="${key}"]`).focus({preventScroll:true})
    if(action==='judge')host.querySelector('.lc-relayAsk').scrollIntoView({block:'nearest'})
 }
 return {page,draw,change}
})()
