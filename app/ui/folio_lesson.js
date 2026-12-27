'use strict'
window.ReviewLesson=(()=>{
 async function open(english,button){
    if(document.querySelector('#folio71'))return
    const t=(z,e)=>english?e:z
    const questions=[
      [t('哪一项能用来估算这块花园的种植量？','Which area belongs to this garden?'),t('400 m² 的分块','400 m² footprint'),t('2,000 m² 的接水面积','2,000 m² contributing area'),0,
       t('图上大圈为定位符号。分块面积 400 m²，细化种植时还要扣除构筑物。2,000 m² 指折算来水的硬地面积。','The ring marks a 400 m² piece. Allow for structures before estimating planting. The other area describes the hardscape sending water here.')],
      [t('从观察点到花园边缘，怎么读高差？','How should you read the grade from A to B?'),t('直接用尺量图上斜度','Measure the picture'),t('读标高，高差约 43 mm','Subtract the two elevations'),1,
       t('观察点 19.851 m，花园边缘 19.808 m，相差约 43 mm。地形竖向放大 12 倍，点植只作示意。','The probe starts at 19.851 m and ends at 19.808 m, about 43 mm lower. Vertical scale is exaggerated 12 times.')],
      [t('只改构造，花园表出少了多少？','How much less water leaves over the surface?'),t('约 28.7 m³','About 28.7 m³'),t('约 58.2 m³','About 58.2 m³'),0,
       t('用接水基准 05 减 A。36.196 − 7.528 = 28.668 m³。58.232 m³ 是另一个候选 B 与 A 的差。','Compare 05 to A. 36.196 − 7.528 = 28.668 m³. The larger difference compares B with A.')],
      [t('沿线没有回升，能确定雨水进得来吗？','No uphill segment. Will water enter?'),t('可以，线向下就够了','Yes, downhill is enough'),t('仍要现场核实路缘开口','Check the curb opening'),1,
       t('这里的直线投影长 27.91 m，垂向约放大 175 倍。路缘、局部洼地和高程误差都可能改变流向。','A straight 27.91 m probe with about 175× vertical exaggeration cannot confirm a hydraulic connection. Inspect curbs and local dips.')],
      [t('A 与 05 的保存峰值相同，过程也相同吗？','If A and 05 have the same peak, do the curves match?'),t('完全重合','Exactly the same'),t('部分时刻 A 更低','A is lower at some times'),1,
       t('下方每条短线对齐同一时刻。本例差值最低约 −30.6 L/s。每 300 秒保存一次，保存点之间仍可能有更高峰值。','The lower strip pairs the same times. The minimum difference is about −30.6 L/s. Samples 300 s apart may miss short peaks.')],
      [t('哪一种表述只计算了改构造的影响？','Which comparison isolates layer changes?'),t('约少 30 m³，保存峰值相同','About 30 m³ less, same saved peak'),t('约少 130 m³，削峰约 53 L/s','About 130 m³ less and 53 L/s lower'),0,
       t('用表中末两行相减。全场总量按 10 m³ 报告，30 m³ 是近似值。第一行减末行还包括落位和接水变化。本例有未收敛步，设计前复核。','Use the last two rows. Runoff is reported in 10 m³ units. The first-to-last comparison includes the layout and inflow changes. Check unconverged steps.')]
    ]
    const marks=[],solved=new Set()
    function show(d,active,frame){
       const box=d.querySelector('#flQuiz')
       const score=solved.size+t(' / 6 题已掌握',' / 6 answered correctly')
       const key=active-1,task=questions[key],choice=marks[key],right=task&&choice===task[3]
       const intro=t('溪畔社区 · 一场 52.167 mm 的降雨。图中封存了三次试算的对照读数。按 1 到 6 逐块找证据，再判断能否把结论写在展板上。','Brookside · One 52.167 mm storm. Inspect six details from a fixed set of simulations before writing a conclusion.')
       box.innerHTML=`<strong>${score}</strong>`
       if(task){
          box.innerHTML+=`<h3>${task[0]}</h3>`+[0,1].map(k=>`<button type="button" data-response="${k}" aria-pressed="${choice===k}" class="${choice===k?(right?'pass':'retry'):''}">${task[k+1]}</button>`).join('')+
              `<p role="status">${choice==null?'':(right?t('答对了。','Correct. '):t('再对照一次。','Look again. '))+task[4]}</p>`
       }else box.innerHTML+=`<p>${intro}</p>`
       const complete=solved.size===6
       if(complete)box.innerHTML+=`<p class="fl-sum">${t('可以这样写 「本场雨下，A 比原构造少约 28.7 m³ 的花园表面出流，未降低全场保存峰值。」','Suggested caption · Under this storm, A cuts garden surface outflow by about 28.7 m³ with no reduction in the saved site peak.')}</p>`
       box.innerHTML+=`<button type="button" class="fl-next">${complete?t('重做练习','Try again'):!active?t('从第 1 题开始','Start at 1'):t('下一道未完成题','Next unanswered')}</button>`
       box.onclick=e=>{
          const b=e.target.closest('button')
          if(!b)return
          if(b.classList.contains('fl-next')){
             if(complete){solved.clear();marks.length=0}
             for(let n=0;n<6;n++){const i=(active+n)%6;if(!solved.has(i)){frame(i+1);break}}
             d.querySelector('.fl-side').scrollTop=0
             box.querySelector('button')?.focus({preventScroll:true})
             return
          }
          const k=+b.dataset.response
          marks[key]=k
          if(k===task[3])solved.add(key);else solved.delete(key)
          show(d,active,frame)
          box.querySelector('[data-response="'+k+'"]').focus({preventScroll:true})
          box.querySelector('p[role=status]').scrollIntoView({block:'nearest'})
       }
    }
    const data=await api('folioExample',{english})
    const first={image:data,lang:english?'en':'zh',info:{bound:[],zone:'S6',option:3,index:3,alternate:1,ground:true,probe:true,terrain:true,risks:[t('示例有未收敛步，先核对再作判断。','Review unconverged steps before drawing conclusions.')]}}
    await Folio71.open(t,document.body,null,null,[],first,null,()=>api('manual',{page,learn:'folio'}),()=>button.focus({preventScroll:true}),show)
 }
 return {open}
})()
