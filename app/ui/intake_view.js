'use strict'
window.IntakeView=(()=>{
 const nice=v=>{const b=10**Math.floor(Math.log10(v));return b*(v/b>=5?5:v/b>=2?2:1)}
 const n=(x,d=3)=>x.toFixed(d),fixed=x=>+n(x,3)
 const text=(x,y,label,size=15,c='#183f46',anchor='middle',attrs='')=>`<text x="${x}" y="${y}" fill="${c}" text-anchor="${anchor}" font-size="${size}" font-weight="600" ${attrs}>${esc(String(label))}</text>`
 const stroke=(points,c,width=2,attrs='')=>`<polyline fill="none" points="${points}" stroke="${c}" stroke-width="${width}" stroke-linejoin="round" ${attrs}/>`
 const circle=(x,y,c,r=5)=>`<circle cx="${x}" cy="${y}" r="${r}" stroke="white" stroke-width="2" fill="${c}"/>`
 function site(host,c,events,t){
   const w=710,h=365
   const [a,b,r,u]=c.ring.reduce(([a,b,r,u],[x,y])=>[Math.min(a,x),Math.min(b,y),Math.max(r,x),Math.max(u,y)],[Infinity,Infinity,-Infinity,-Infinity])
   const initial=Math.min((w-95)/(r-a),(h-45)/(u-b))
   let k=initial,cx=(a+r)/2,cy=(b+u)/2,current=null,drag=null
   const xy=([x,y])=>[fixed(w/2+k*(x-cx)),fixed(h/2-k*(y-cy))]
   const poly=(p,f,s,more='')=>`<polygon fill="${f}" stroke="${s}" stroke-width="2.2" points="${p.map(xy).map(p=>p.join(',')).join(' ')}" ${more}/>`
   const point=e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(host.querySelector('svg').getScreenCTM().inverse())
   const aim=(i,j,code,col)=>{
      const x=i>620?i-25:i+25,y=j<46?j+26:j-26
      return stroke([[i,j],[x,y]],col,1.6)+circle(x,y,col,13)+text(x,y+5,code,15,'white')+circle(i,j,col)
   }
   let relief=!!c.relief
   function draw(){
      const [base,key]=relief?RimView.contours(c.relief,xy,t):['','']
      const d=nice(105/k),s=d*k
      const [dx,dy]=xy([0,0])
      let line=''
      if(current){
        const p=xy(current.points[0].slice(2)),q=xy(current.points.at(-1).slice(2)),ink=current.kind==='uphill'?'#ad4725':'#21658e'
        line=stroke([p,q],'white',5)+stroke([p,q],ink,3,'stroke-dasharray="7 4"')+aim(...p,'A',ink)+aim(...q,'B','#064b45')
      }
      host.innerHTML=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${w} ${h}" role="img" aria-label="${t('占地与地面剖线','Footprint and ground transect')}">
      <defs><pattern id="iaG" patternUnits="userSpaceOnUse" width="${s}" height="${s}" x="${dx%s}" y="${dy%s}"><path d="M${s} 0H0V${s}" fill="none" stroke="#689286" stroke-width="1" opacity=".35"/></pattern>
      <pattern id="iaBlocked" width="8" height="8" patternTransform="rotate(35)" patternUnits="userSpaceOnUse"><rect width="8" height="8" fill="#fae6d8"/><path d="M0 0V8" stroke="#ca8157" stroke-width="2"/></pattern></defs>
      <rect width="${w}" height="${h}" fill="#f0f2eb"/>${poly(c.ring,'#d9e7dc','#5d8277')}${base}<rect width="${w}" height="${h}" fill="url(#iaG)"/>
      ${c.exclusions.map(x=>poly(x,'url(#iaBlocked)','#a26b3c')).join('')}${c.others.map(x=>poly(x,'#9cb6c3','#456875')).join('')}
      ${poly(c.garden,'#25826c','#0a594d')}${key}${line}
      <rect x="12" y="10" width="133" height="48" fill="#fffdf6" opacity=".97" rx="6"/>
      ${text(24,31,+d.toPrecision(6)+' m',16,'#183f46','start')}<path d="M24 43h${s*.5}" stroke="#183f46" stroke-width="5"/><path d="M${24+s*.5} 43h${s*.5}" stroke="#7cb0a3" stroke-width="5"/>
      ${text(672,30,'+Y')}<path d="M672 74V38m-8 10 8-10 8 10" stroke="#183f46" fill="none" stroke-width="2"/>
      </svg>`
   }
   function zoom(f,x=w/2,y=h/2){
      const z=Math.max(initial*.6,Math.min(initial*24,k*f))
      cx+=(x-w/2)*(1/k-1/z);cy-=(y-h/2)*(1/k-1/z);k=z;draw()
   }
   host.onwheel=e=>{e.preventDefault();if(events.busy()||drag)return;const p=point(e);zoom(e.deltaY>0?.82:1/.82,p.x,p.y)}
   host.onpointerdown=e=>{
     if(events.busy()||e.button!==0)return
     e.preventDefault();host.setPointerCapture(e.pointerId);drag={p:point(e),id:e.pointerId,cx,cy}
   }
   host.onpointermove=e=>{
     if(drag?.id!==e.pointerId||events.busy())return
     const p=point(e),dx=p.x-drag.p.x,dy=p.y-drag.p.y
     if(!drag.moved&&Math.hypot(dx,dy)<4)return
     drag.moved=true;cx=drag.cx-dx/k;cy=drag.cy+dy/k;draw()
   }
   host.onpointerup=e=>{
     if(drag?.id!==e.pointerId)return
     const d=drag;drag=null
     if(!events.busy()&&!d.moved&&c.terrain)events.mark([cx+(d.p.x-w/2)/k,cy-(d.p.y-h/2)/k])
   }
   host.onpointercancel=host.onlostpointercapture=()=>{drag=null}
   draw()
   return {zoom,relief(){relief=!relief;draw();return relief},reset(){cx=(a+r)/2;cy=(b+u)/2;k=initial;draw()},set(v){current=v;draw()}}
 }

 function profile(v,t){
    const l=88,r=647,top=25,bot=125,points=v.points
    let low=Infinity,hi=-Infinity
    for(const [s,z]of points){low=Math.min(low,z);hi=Math.max(hi,z)}
    if(hi-low<.004){hi+=.002;low-=.002}
    const xy=([s,z])=>[fixed(l+(r-l)*s/v.length_m),fixed(bot-(bot-top)*(z-low)/(hi-low))]
    let data=points
    if(points.length>1400){
      let idx=[0,points.length-1],step=Math.ceil(points.length/550)
      for(let i=0;i<points.length;i+=step){
        let a=i,b=i
        for(let j=i;j<Math.min(points.length,i+step);j++){
           if(points[j][1]<points[a][1])a=j
           if(points[j][1]>points[b][1])b=j
        }
        idx.push(a,b)
      }
      data=Array.from(new Set(idx)).sort((a,b)=>a-b).map(i=>points[i])
    }
    const path=data.map(xy),p=path[0],q=path.at(-1),color=v.kind==='uphill'?'#ae4521':'#286989'
    const line=path.map(p=>p.join(',')).join(' ')
    const grid=[0,.5,1].map(f=>{
       const y=top+(bot-top)*f
       return text(l-12,y+5,n(hi-(hi-low)*f),14,'#52706b','end')+stroke([[l,y],[r,y]],'#c9dad1',1.4,'stroke-dasharray="4 5"')
    }).join('')
    const x=s=>l+(r-l)*s/v.length_m
    return `<svg class="ia-profile" viewBox="0 0 710 165" role="img" aria-label="${t('纵轴为原地面标高，横轴为水平长度，单位米','Ground elevation versus horizontal distance in metres')}">
      ${grid}<polygon points="${l},${bot} ${line} ${r},${bot}" fill="#cce2d5" opacity=".86"/>
      ${v.kind==='uphill'?`<rect x="${x(v.rise_from_m)}" y="${top}" width="${x(v.rise_to_m)-x(v.rise_from_m)}" height="${bot-top}" fill="#e18e5f" opacity=".24"/>`:''}
      ${stroke(line,color,3)}${circle(...p,color)}${circle(...q,'#0b6c59')}
      ${text(l,150,'A   0 m',15)}${text(r,150,'B   '+n(v.length_m,2)+' m',15)}
      ${text((l+r)/2,150,t('原地面标高 m · 纵横比例不同','Ground levels (m) · unequal scales'),14,'#587472')}
     </svg>`
 }
 function curve(rows,k,mode,t){
    const field=mode==='site'?'peak_lps':'inflow_m3'
    const xx=r=>96+470*r.pct/rows.at(-1).pct,values=rows.map(r=>r[field])
    let lo=Math.min(...values),hi=Math.max(...values)
    const gap=Math.max((hi-lo)*.18,.001,hi*.001)
    lo=Math.max(lo-gap,0);hi+=gap
    const yy=r=>100-(r[field]-lo)*76/(hi-lo)
    const ytick=[0,.5,1].map(i=>{
       const y=100-i*76
       return stroke([[96,y],[566,y]],'#c4d6ce',1.1)+text(84,y+4,n(lo+i*(hi-lo),2),13,'#496864','end')
    }).join('')
    const xtick=[0,.25,.50,.75,1].map(i=>text(96+i*470,121,n(i*rows.at(-1).pct,2)+'%',13,'#365b5b')).join('')
    function dot(r,j){
       const ink=r.worse?'#b94d23':j===k?'#036e5c':'#346886',x=xx(r),y=yy(r)
       return (j===k?stroke([[x,y],[x,100]],ink,1.4,'stroke-dasharray="3 4"')+circle(x,y,ink,8):circle(x,y,ink,5.6))
    }
    return `<svg class="ia-curve" viewBox="0 0 630 134" role="img" aria-label="${t('接入比例与分档实算值','Inflow share and simulated readings')}">
      ${ytick}${xtick}${rows.map((r,j)=>j===k?'':dot(r,j)).join('')}${dot(rows[k],k)}</svg>`
 }
 return {site,profile,curve}
})()

window.InflowLesson=(()=>{
 // Recorded S6 runs from Studio/Inflow/Trials.csv, ordered by tested share.
 const runs=[{"area":0.0,"pct":0.0,"inflow_m3":20.868,"out":0.0,"peak_lps":3262.1171875,"volume":10030},{"area":1000.0,"pct":4.82836373995397,"inflow_m3":71.776,"out":0.0,"peak_lps":3242.404052734375,"volume":9980},{"area":1996.54,"pct":9.64,"inflow_m3":122.508,"out":36.028,"peak_lps":3222.759033203125,"volume":9960},{"area":2000.0,"pct":9.65672747990795,"inflow_m3":122.684,"out":36.196,"peak_lps":3222.690673828125,"volume":9960},{"area":3000.0,"pct":14.4850912198619,"inflow_m3":173.592,"out":84.92,"peak_lps":3264.78515625,"volume":9960},{"area":4000.0,"pct":19.3134549598159,"inflow_m3":224.5,"out":134.228,"peak_lps":3264.961181640625,"volume":9960}]
 let index=3
 const votes={}
 function page(en){
   const t=(a,b)=>en?b:a
   const hints=[
    [t('没有接入硬地，花园还会进水吗？','Will any water enter with no pavement connected?'),0,t('400 m² 花园自己也淋雨。400 × 52.167 ÷ 1,000 约为 20.87 m³。','The garden receives rain. 400 × 52.167 ÷ 1,000 gives about 20.87 m³.')],
    [t('1,000 m² 指花园的面积吗？','Is 1,000 m² the area of the garden?'),1,t('花园仍是 400 m²。这是把接入的径流比例折算成硬地面积。','The garden stays at 400 m². This is the equivalent impervious area routed to it.')],
    [t('9.640% 和 9.657% 在图上很近，能据此定施工尺寸吗？','Do the two close points determine construction dimensions?'),1,t('保存峰值相差约 0.068 L/s。先核实接入条件、步长和降雨。','The saved peaks differ by about 0.068 L/s. Check connections, time steps and rainfall first.')],
    [t('接入量减半后，峰值和总量读数都比原案低吗？','Did both the peak and volume readings drop at half the connection?'),1,t('峰值降低约 42.27 L/s。两档报告的径流都是 9,960 m³，只能读到 10 m³ 这一级。','The peak falls by about 42.27 L/s. Both reports show 9,960 m³ at 10 m³ resolution.')],
    [t('进水增多时，花园表面流出的水也可能增多吗？','Can more inflow lead to more surface outflow?'),0,t('从折算 2,000 到 3,000 m²，表面出流从约 36 增到 85 m³。再查水从哪里排走。','At 2,000 and 3,000 m² equivalent area, surface outflow rises from about 36 to 85 m³. Check where it drains.')],
    [t('原案接入最多，所以全场径流峰值最低吗？','Does the largest connection give the lowest site runoff peak?'),1,t('看绿色点。原案峰值高于中间几档。换一场雨，次序还可能变化。','The green reference point is higher than the middle cases. Another storm may change this order.')]
   ]
   const [ask,ok,reason]=hints[index],v=votes[index],r=runs[index]
   const metric=(label,value,unit)=>`<div><small>${label} · ${unit}</small><b>${value}</b></div>`
   const pick=(action,items,pos)=>items.map((s,i)=>`<button data-learn="${action}" data-key="${i}" aria-pressed="${i===pos}">${s}</button>`).join('')
   return `<section class="lc-relay lc-inflow">
    <div class="lc-relayTop"><b>${t('溪畔社区 S6 · 400 m² 花园','Brookside S6 · 400 m² garden')}</b><span>${t('同一场雨 52.167 mm · SWMM 实算回放','One 52.167 mm storm · saved SWMM runs')}</span></div>
    <div class="lc-relayBar">${pick('case68',runs.map((z,i)=>i===0?t('仅直雨','Rain only'):i===5?t('原案','Original')+' '+z.pct.toFixed(3)+'%':z.pct.toFixed(3)+'%'),index)}</div>
    <div class="lc-relayData">
     ${metric(t('折算硬地','Equivalent'),r.area,'m²')}
     ${metric(t('花园进水','Garden in'),r.inflow_m3.toFixed(2),'m³')}
     ${metric(t('表面出流','Surface out'),r.out.toFixed(2),'m³')}
     ${metric(t('全场峰值','Site peak'),r.peak_lps.toFixed(3),'L/s')}
     ${metric(t('全场径流','Site volume'),r.volume,'m³')}
    </div>
    <div class="lc-stormGraph">
     <b>${t('全场径流峰值 L/s · 横轴为剩余硬地径流接入比例','Site runoff peak L/s · share of non-LID impervious runoff routed to the garden')}</b>
     ${IntakeView.curve(runs,index,'site',t)}
    </div>
    <div class="lc-relayAsk"><strong>${ask}</strong>
     <div>${pick('judge68',[t('是','Yes'),t('否','No')],v)}</div>
     <div role="status" class="${v!=null&&v!==ok?'lc-caution':''}">${v==null?'':(v===ok?t('答对了。','Correct. '):t('再想想。','Try again. '))+reason}</div></div>
    </section>`
 }
 function change(host,en,action,key){
    if(action==='case68')index=key
    else votes[index]=key
    host.querySelector('.lc-inflow').outerHTML=page(en)
    host.querySelector(`[data-learn="${action}"][data-key="${key}"]`).focus({preventScroll:true})
    if(action==='judge68')host.querySelector('.lc-relayAsk').scrollIntoView({block:'nearest'})
 }
 return {page,change}
})()
