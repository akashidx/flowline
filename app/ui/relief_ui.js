'use strict'
window.RimView=(()=>{
 const lower='#226692',higher='#b84a26',same='#5c706e',ink='#163e43',green='#076e5c'
 const txt=(x,y,s,c=ink,size=15,align='middle')=>`<text x="${x}" y="${y}" font-size="${size}" fill="${c}" text-anchor="${align}">${s}</text>`
 const dot=(x,y,r,col)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${col}" stroke="white" stroke-width="2"/>`
 const path=(p,c,w=2,attr='')=>`<polyline points="${p.join(' ')}" fill="none" stroke="${c}" stroke-width="${w}" ${attr}/>`
 const fmt=(value,d=3)=>Math.abs(value)<.5*10**-d?(0).toFixed(d):value.toFixed(d)
 const color=i=>i<0?lower:i>0?higher:same
 function contours(m,xy,t){
   if(!m)return ''
   const render=u=>u.map(xy).join(' ')
   const bands=m.patches.map(([i,q])=>`<polygon fill="${m.colors[i]}" points="${render(q)}" stroke="${m.colors[i]}" stroke-width=".55"/>`).join('')
   const lines=m.contours.map(p=>`<polyline points="${render(p.xy)}" stroke="#47685d" stroke-width="${Math.round(p.z/m.interval_m)%2?.8:1.5}" fill="none" opacity=".83"><title>${+p.z.toPrecision(8)} m</title></polyline>`).join('')
   const key=m.colors.length?m.colors.map((col,i)=>`<rect x="${510+170*i/m.colors.length}" y="329" width="${.45+170/m.colors.length}" height="7" fill="${col}"/>`).join(''):''
   return [bands+lines,`<g pointer-events="none"><rect x="500" y="294" width="190" height="69" rx="6" fill="#fffffa" opacity=".96"/>
      ${txt(595,317,m.flat?t('平坦地面','Flat ground'):t('等高距 ','Interval ')+m.interval_m+' m',ink,16)}
      ${key}${txt(510,355,fmt(m.min_z,2)+' m',ink,15,'start')}${txt(680,355,fmt(m.max_z,2)+' m',ink,15,'end')}</g>`]
 }
 function show(pop,t,c,e,line){
   const az=line.points[0][1],pts=e.points,L=e.length_m,first=pts[0]
   let value=0
   const xy=p=>[+(160+(p[2]-xc)*k).toFixed(4),+(129-(p[3]-yc)*k).toFixed(4)]
   const xx=pts.map(s=>s[2]),yy=pts.map(s=>s[3])
   const xc=(Math.max(...xx)+Math.min(...xx))/2,yc=(Math.max(...yy)+Math.min(...yy))/2
   const k=Math.min(224/(Math.max(...xx)-Math.min(...xx)),181/(Math.max(...yy)-Math.min(...yy)))
   const top=Math.max(az,e.max_z),bot=Math.min(az,e.min_z),span=Math.max(top-bot,.025)
   const px=d=>72+450*d/L,py=z=>116-137*(z-(top+bot)/2)/span
   let features='',profile=''
   for(let i=0;i<pts.length-1;i++){
      const a=pts[i],b=pts[i+1],col=color(e.signs[i])
      features+=path([xy(a),xy(b)],col,6,'stroke-linecap="round"')
      profile+=path([[px(a[0]),py(a[1])],[px(b[0]),py(b[1])]],col,3.5,'stroke-linecap="round"')
   }
   const [bx,by]=xy(first),tx=bx>160?bx+25:bx-25,ty=by<129?by-21:by+21
   const sw=(n,s,col)=>`<div><i style="background:${col}"></i>${s}<b style="color:${col}">${fmt(n,2)} m</b></div>`
   const pick=(i,name)=>`<button type="button" data-rim="${i}">${name}</button>`
   const body=`<div class="rg-title"><b>${esc(c.zone)}　·　${t('第 ','Part ')}${c.part}${t(' 块','')}</b><span>${t('探查点 A 的高程','Ground elevation at A')}　${fmt(az)} m</span>
      <span>${t('水平周长','Plan perimeter')}　${fmt(L,2)} m</span></div>
    <div class="rg-plots"><div><b>${t('沿花园边走一圈','Follow the garden rim')}</b>
      <svg viewBox="0 0 320 253" id="rgPlan" role="img" aria-label="${t('花园边缘平面','Garden footprint')}">
       <polygon points="${pts.map(xy).join(' ')}" fill="#dceada"/>
       ${features}${path([[bx,by],[tx,ty]],green)}${dot(bx,by,5,green)}${dot(tx,ty,12,green)}${txt(tx,ty+5,'B','white')}
       ${txt(296,27,'+Y')}${path([[296,39],[296,68]],ink)}${path([[289,48],[296,39],[303,48]],ink)}
       <g id="rgDot"></g></svg></div>
      <div><b>${t('从 B 顺时针展开 · 纵横比例不同','Clockwise from B · independent scales')}</b>
      <svg viewBox="0 0 548 245" role="img" id="rgChart" aria-label="${t('边缘原地面高程与距 B 的水平长度','Ground elevation and distance along the rim from B')}">
       ${[-.5,0,.5].map(f=>{const z=(top+bot)/2+span*f,y=py(z);return path([[65,y],[528,y]],'#bcd2c8',1)+txt(59,y+5,fmt(z),ink,14,'end')}).join('')}
       ${path([[68,py(az)],[526,py(az)]],ink,1.4,'stroke-dasharray="5 4"')}${txt(538,py(az)+5,'A')}
       ${profile}
       ${[0,.25,.5,.75,1].map(f=>txt(px(f*L),219,f===0||f===1?'B':fmt(f*L,2)+' m',ink,15)).join('')}
       ${txt(28,18,'Z / m',ink,14)}<g id="rgTick"></g>
      </svg></div></div>
    <div class="rg-legend">${sw(e.lower_m,t('低于 A','Below A'),lower)}${sw(e.higher_m,t('高于 A','Above A'),higher)}${sw(e.equal_m,t('与 A 等高','Level with A'),same)}</div>
    <div class="rg-actions">${pick(0,t('起点 B','Start B'))}<input id="rgDistance" type="range" min="0" max="10000" value="0" aria-label="${t('沿花园边的水平距离','Plan distance along rim')}">${pick(1,t('最低处','Lowest'))}${pick(2,t('最高处','Highest'))}</div>
    <div id="rgRead" role="status"></div>
    <p class="ia-callout">${t('拖动滑块或点图。颜色按原地面与 A 的高差分段，长度沿边缘在平面上量取。低边也可能隔着路缘或高点，不能据此决定水流方向和接入比例。','Drag the slider or click a plot. Colours compare existing ground to A. Lengths follow the rim in plan. Even a lower edge may be behind a kerb or crest. Check drainage routes and connections separately.')}</p>`
   const sub=pop(t('原地面 · 花园边缘','Ground · garden rim'),body)
   sub.classList.add('rg-detail')
   sub.querySelector('header button').insertAdjacentHTML('beforebegin',`<button type="button" data-intake="groundGuide" class="rg-link">${t('读图 F1','Guide F1')}</button>`)
   const q=id=>sub.querySelector('#rg'+id)
   function set(distance){
      value=Math.min(L,Math.max(0,distance))
      const i=Math.max(1,pts.findIndex(v=>v[0]>=value))
      const p=pts[i-1],u=pts[i],f=(value-p[0])/(u[0]-p[0])
      const at=u.map((v,j)=>p[j]+f*(v-p[j]))
      const [x,y]=xy(at),gx=px(value),gy=py(at[1]),dif=at[1]-az
      q('Dot').innerHTML=dot(x,y,9,'#172e35')+dot(x,y,4,'#f7d044')
      q('Tick').innerHTML=path([[gx,32],[gx,201]],ink,1.6)+dot(gx,gy,7,ink)
      q('Distance').value=Math.round(value/L*10000)
      q('Distance').setAttribute('aria-valuetext',fmt(value,2)+' m')
      const item=(label,r)=>`<div>${label}<b>${r}</b></div>`
      q('Read').innerHTML=item(t('距 B','From B'),fmt(value,2)+' m')+item(t('边缘高程','Ground'),fmt(at[1])+' m')+item(t('高程减 A','Elevation − A'),(dif>=1e-7?'+':'')+(Math.abs(dif)<1e-7?'0.000':Math.abs(dif)<.0005?dif.toPrecision(2):fmt(dif))+' m')+item('X / Y · m',fmt(at[2])+' / '+fmt(at[3]))
   }
   q('Distance').oninput=event=>set(event.target.valueAsNumber*L/10000)
   for(const b of sub.querySelectorAll('[data-rim]'))b.onclick=()=>{
      const choice=+b.dataset.rim,z=choice===1?e.min_z:e.max_z
      set(choice?pts.find(p=>p[1]===z)[0]:0)
   }
   const hit=(id,act)=>q(id).onclick=event=>{
      const p=new DOMPoint(event.clientX,event.clientY).matrixTransform(q(id).getScreenCTM().inverse())
      act(p.x,p.y)
   }
   hit('Chart',x=>set(L*(x-72)/450))
   hit('Plan',(x,y)=>{
       let closest=Infinity,at=0
       for(let i=0;i<pts.length-1;i++){
          const [a,b]=xy(pts[i]),[c,d]=xy(pts[i+1]),r=c-a,u=d-b
          const f=Math.min(1,Math.max(0,((x-a)*r+(y-b)*u)/(r*r+u*u||1)))
          const dist=Math.hypot(x-a-r*f,y-b-u*f)
          if(dist<closest){closest=dist;at=pts[i][0]+(pts[i+1][0]-pts[i][0])*f}
       }
       set(at)
   })
   set(0)
   return sub
 }
 return {show,contours}
})()

window.GroundLesson=(()=>{
 const lessons=[{"xy":[382,452],"z":19.8510123390594,"rim":{"points":[[0.0,19.89377525980133,357.857624192642,420.86800914515953],[3.499929777296343,19.8510123390594,360.33244827184495,418.3931850659566],[5.897678246195884,19.8217161147752,362.0279124737835,416.69772086401804],[18.40854308962037,19.736974560237872,362.0279124737835,404.18685602059355],[24.306221335816257,19.75253933557245,357.857624192642,400.01656773945206],[33.67947947719873,19.8510123390594,348.48436605125954,400.01656773945206],[36.817086179240746,19.883975216113516,345.3467593492175,400.01656773945206],[42.71476442543663,19.95603436113965,341.176471068076,404.18685602059355],[55.22562926886111,20.040775915676978,341.176471068076,416.69772086401804],[61.12330751505699,20.025211140342396,345.3467593492175,420.86800914515953],[73.63417235848148,19.89377525980133,357.857624192642,420.86800914515953]],"signs":[1,-1,-1,-1,-1,1,1,1,1,1],"lower_m":30.179549699902392,"higher_m":43.45462265857909,"equal_m":0.0,"length_m":73.63417235848148,"min_z":19.736974560237872,"max_z":20.040775915676978,"direction":"CW from B"}},{"xy":[270,410],"z":20.743170752341566,"rim":{"points":[[0.0,19.99540932551896,341.176471068076,410.0],[6.697720864018038,20.040775915676978,341.176471068076,416.69772086401804],[12.595399110213922,20.025211140342396,345.3467593492175,420.86800914515953],[25.106263953638408,19.89377525980133,357.857624192642,420.86800914515953],[31.00394219983429,19.8217161147752,362.0279124737835,416.69772086401804],[43.51480704325878,19.736974560237872,362.0279124737835,404.18685602059355],[49.412485289454665,19.75253933557245,357.857624192642,400.01656773945206],[61.92335013287915,19.883975216113516,345.3467593492175,400.01656773945206],[67.82102837907503,19.95603436113965,341.176471068076,404.18685602059355],[73.63417235848148,19.99540932551896,341.176471068076,410.0]],"signs":[-1,-1,-1,-1,-1,-1,-1,-1,-1],"lower_m":73.63417235848148,"higher_m":0.0,"equal_m":0.0,"length_m":73.63417235848148,"min_z":19.736974560237872,"max_z":20.040775915676978,"direction":"CW from B"}},{"xy":[410,355],"z":18.899828261441556,"rim":{"points":[[0.0,19.73924150168458,361.42052822659497,403.57947177340503],[5.038707206250109,19.75253933557245,357.857624192642,400.01656773945206],[17.549572049674595,19.883975216113516,345.3467593492175,400.01656773945206],[23.447250295870475,19.95603436113965,341.176471068076,404.18685602059355],[35.95811513929496,20.040775915676978,341.176471068076,416.69772086401804],[41.85579338549084,20.025211140342396,345.3467593492175,420.86800914515953],[54.36665822891533,19.89377525980133,357.857624192642,420.86800914515953],[60.264336475111214,19.8217161147752,362.0279124737835,416.69772086401804],[72.7752013185357,19.736974560237872,362.0279124737835,404.18685602059355],[73.63417235848148,19.73924150168458,361.42052822659497,403.57947177340503]],"signs":[1,1,1,1,1,1,1,1,1],"lower_m":0.0,"higher_m":73.63417235848148,"equal_m":0.0,"length_m":73.63417235848148,"min_z":19.736974560237872,"max_z":20.040775915676978,"direction":"CW from B"}}]
 function open(english,trigger){
   if(document.querySelector('#intake68'))return
   const root=document.createElement('div'),t=(a,b)=>english?b:a
   root.id='intake68';root.className='rg-class';document.body.append(root)
   const back=()=>{root.remove();trigger.focus({preventScroll:true})}
   const help=()=>api('manual',{page,learn:'relief'})
   const choices=[t('全部较高','All higher'),t('有高有低','Both'),t('全部较低','All lower')]
   const expected=[1,2,0]
   const explain=[
     t('A 比最近边缘 B 低约 4 厘米，花园边上仍有约 30 米低于 A。换个入口复查，不能断定水会拐弯过去。','A is about 4 cm below B. About 30 m of rim is still lower than A. Check another inlet and trace the actual route.'),
     t('即使一圈都比 A 低，路上也可能有横坡、雨水口或路缘石，仍要查水去哪里。','Even if the whole rim is lower, crossfall, drains and kerbs may divert water.'),
     t('这条直线不能靠重力顺坡进水。换点复查，在决定接水比例前核对竖向和入口。','The straight approach climbs. Check another point and verify grading and the inlet before setting a share.')
   ]
   let index=0
   function pick(n){
     index=n
     const current=lessons[n]
     function pop(title,body){
        const sub=document.createElement('dialog')
        sub.className='ia-sheet'
        sub.setAttribute('aria-label',title)
        sub.innerHTML=`<header><b>${t('例题 · 溪畔社区','Example · Brookside')}　/　${title}</b><button type="button" data-exit>${t('回到课堂','Back to class')}</button></header>
         <section><div class="rg-sample">${lessons.map((item,k)=>`<button type="button" data-lesson="${k}" aria-pressed="${index===k}">A${k+1}　${item.xy.join(' , ')} m</button>`).join('')}</div>
         ${body}
         <div class="rg-quiz"><b>${t('与 A 相比，花园边缘是怎样的？','How does the rim compare to A?')}</b>
           ${choices.map((s,k)=>`<button type="button" data-answer="${k}">${s}</button>`).join('')}
           <div id="rgReason" role="status"></div>
         </div></section>`
        root.appendChild(sub)
        sub.oncancel=e=>{e.preventDefault();back()}
        sub.showModal()
        return sub
     }
     const sub=RimView.show(pop,t,{zone:'S6',part:1},current.rim,{points:[[0,current.z]]})
     sub.querySelector('[data-exit]').onclick=back
     sub.querySelector('[data-intake=groundGuide]').onclick=help
     for(const b of sub.querySelectorAll('[data-lesson]'))b.onclick=()=>{
        const k=Number(b.dataset.lesson);sub.close();sub.remove()
        pick(k)
        root.querySelector('[data-lesson][aria-pressed=true]').focus({preventScroll:true})
     }
     for(const b of sub.querySelectorAll('[data-answer]'))b.onclick=()=>{
        const ok=Number(b.dataset.answer)===expected[index]
        for(const other of sub.querySelectorAll('[data-answer]'))other.setAttribute('aria-pressed',String(other===b))
        const box=sub.querySelector('#rgReason')
        box.classList.toggle('ia-brown',!ok)
        box.textContent=(ok?t('答对了。','Correct. '):t('再对照色带。','Look at the colours again. '))+explain[index]
        box.scrollIntoView({block:'nearest'})
     }
     sub.onkeydown=e=>{
       e.stopPropagation()
       if(e.key==='F1'){e.preventDefault();help()}
     }
   }
   pick(0)
 }
 return {open}
})()
