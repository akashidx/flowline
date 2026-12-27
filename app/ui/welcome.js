// Open on demand, never replace a drawing or run a solver merely on startup.
window.Workbench=(()=>{
 let working=false;
 async function sample(){
    const t=tr;
    if(working||running)return;
    if(Compare.count()>=8){toast(t('请先在方案对比中腾出一个位置。','Free one slot in Compare first.'),true);return}
    const yes=await modal(t('制作一套对比图','Build a comparison atlas'),`
      <p>${t('将切换到虚构的溪畔社区，运行原场地并设为基准，然后计算雨水花园方案，打开对比图集。','Switch to the fictional Brookside project. Run the original and pin it as baseline. Simulate the rain garden design, then open the atlas.')}</p>
      <p>${t('当前画布和显示的结果会切换。已锁定的其他方案仍会保留。需要保留现有结果时请先取消并导出。','This replaces the current view and its displayed run. Other pinned scenarios remain available. Cancel and export any results you wish to keep first.')}</p>
      <p>${t('不会改写原文件。导出前可检查选项并指定新文件夹。','Source files are unchanged. Review options and choose a destination before export.')}</p>`,t('计算两个方案','Run both scenarios'));
    if(!yes)return;
    working=true;
    try{
      if(!await example(1))return;
      $('#app').inert=true;
      await simulate();if(!meta?.job)return;
      await Compare.keepCurrent(meta,runData.report,api,t('溪畔社区','Brookside'),t);
      if(!await example(2))return;
      await simulate();if(!meta?.job)return;
      PlateStudio.primeDemo(meta.job);
      navigate('atlas');
    }finally{working=false;$('#app').inert=false}
 }
 async function open(){
    if(working||running||$('#dialog').open)return;
    const t=tr;
    const list=[
      ['open','folder-open',t('打开工程','Open project'),t('继续编辑本地 INP','Continue from a local INP'),openFile],
      ['site','box',t('导入场地','Import site'),'SketchUp  ·  Blender  ·  DXF',()=>navigate('site')],
      ['rain','database',t('查找气象与土壤','Find rain & soil'),t('地点检索与 2025 年降水','Locations & 2025 rainfall'),()=>navigate('climate')],
      ['concept','leaf',t('自动设计方案','Auto design'),t('约束选址、模拟与比选','Site constraints & scenarios'),()=>AutoDesign.open()],
      ['book','panels-top-left',t('当前工程出图','Plot current model'),t('分层 PSD、矢量 PDF 与展板','Layered PSD, PDF and posters'),()=>navigate('atlas')]
    ];
    const content=`<div class="home-shell"><div class="home-intro">
     <div class="home-kicker">FLOWLINE　 /　 DESIGN STUDY</div>
     <h3>${t('让雨水回到花园','Rain in the garden')}</h3>
     <p>${t('从 12 个汇水区的管网出发，比较新增 14 个雨水花园前后的径流变化。','Explore a 12-catchment network before and after adding 14 rain garden units.')}</p>
     <img src="${window.BrooksidePreview}" alt="${t('溪畔社区模型','Brookside model')}">
     <div class="home-base"><b>29.04 ha</b><span>${t('合成场地与降雨','Illustrative site and rainfall')}</span></div>
     <button id="homeDemo" class="sbtn primary">${icon('play')}${t('运行演示并准备图集','Run demo & prepare atlas')}</button></div>
     <div class="home-steps"><div class="home-kicker">${t('选择工作起点','START HERE')}</div>
     ${list.map(([id,ic,l,n])=>`<button data-go="${id}">${icon(ic)}<span><strong>${l}</strong><small>${n}</small></span><b>↗</b></button>`).join('')}
     <div class="home-foot"><button id="homeBlank">${icon('file-plus-2')}${t('新建空白模型','New model')}</button>
     <button id="homeGuide">${icon('circle-help')}${t('使用手册','User guide')}　F1</button></div></div></div>`;
    const d=$('#dialog');
    let action=null;
    const promise=modal(t('设计工作台','Design workspace'),content,t('返回当前工程','Back to project'),false);
    d.classList.add('home-dialog');
    const choose=fn=>{action=fn;$('#ok').click()};
    list.forEach(([id,ic,l,n,fn])=>d.querySelector('[data-go="'+id+'"]').onclick=()=>choose(fn));
    at('homeBlank',()=>choose(()=>example(0)));
    const learn=document.createElement('button')
    learn.id='homeLearn';learn.innerHTML=FlowLearn.openBook+t('学习中心','Learn')
    learn.onclick=()=>choose(FlowLearn.open)
    d.querySelector('.home-foot').append(learn)
    at('homeGuide',()=>api('manual',{page}));
    at('homeDemo',()=>choose(sample));
    const back=document.createElement('button');
    back.className='sbtn';back.textContent=t('操作提示','Quick tips');back.onclick=()=>choose(guide);
    d.querySelector('.actions').prepend(back);
    const lessons=document.createElement('button');
    lessons.className='sbtn';lessons.id='homeStudies';
    lessons.textContent=t('成套练习','Study files');
    lessons.onclick=()=>choose(ProjectBook.studies);
    d.querySelector('.actions').prepend(lessons);
    const works=document.createElement('button');
    works.id='homeWorks';works.className='sbtn';works.innerHTML=icon('layers')+t('示例图集','Sheet library');
    works.onclick=()=>choose(()=>SheetLibrary.open());
    d.querySelector('.actions').prepend(works);
    $('#ok').focus();
    try{await promise}finally{d.classList.remove('home-dialog')}
    if(action)await action()
 }
 return {open,busy:()=>working}
})();
