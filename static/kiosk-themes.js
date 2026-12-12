(() => {
  'use strict';
  document.querySelectorAll('[data-kiosk-theme-picker]').forEach(picker => {
    const preview=picker.querySelector('[data-kiosk-preview]');
    const dialog=picker.querySelector('[data-kiosk-dialog]');
    const heading=picker.querySelector('[data-kiosk-preview-title]');
    const headingBase=heading.textContent;
    const previewImage=picker.querySelector('[data-kiosk-preview-image]');
    let title='';
    const refresh = () => {
      const selected=picker.querySelector('input[name=home_theme]:checked');
      if(!selected)return;
      const active=selected.value;
      picker.querySelectorAll('[data-kiosk-theme-options]').forEach(panel => {
        panel.hidden=panel.dataset.kioskThemeOptions!==active;
        const radio=panel.querySelector('[data-kiosk-ambiance]:checked');
        const motion=panel.querySelector('[data-kiosk-motion]');
        const info=radio?.dataset??panel.dataset;
        const animated=info.motion==='1';
        if(motion)motion.hidden=!animated;
        panel.querySelectorAll('input').forEach(el => {el.disabled=panel.hidden||Boolean(el.closest('[data-kiosk-motion][hidden]'));});
        if(panel.hidden)return;
        const variant=radio?.value??panel.dataset.variant;
        const name=radio?.dataset.name??panel.dataset.variantName;
        const movement=Boolean(motion?.querySelector('input').checked);
        title=selected.dataset.name+(name?' — '+name:'');
        const dirty=active!==picker.dataset.currentTheme||variant!==picker.dataset.currentVariant||
          (animated&&movement!==(picker.dataset.currentMotion==='1'));
        picker.querySelector('[data-kiosk-pending]').hidden=!dirty;
        picker.querySelector('[data-kiosk-unchanged]').hidden=dirty;
        picker.querySelector('[data-kiosk-choice-name]').textContent=title;
        picker.querySelector('[data-kiosk-theme-save]').disabled=!dirty;
        preview.href=info.preview;
        const credit=picker.querySelector('[data-kiosk-credit]');
        credit.textContent=panel.dataset.credit;
        credit.hidden=!panel.dataset.credit;
      });
    };
    preview.addEventListener('click',event=>{
      if(typeof dialog.showModal!=='function'||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
      event.preventDefault();
      heading.textContent=headingBase+' — '+title;
      previewImage.src=preview.href;
      dialog.showModal();
    });
    dialog.querySelector('[data-kiosk-preview-close]').addEventListener('click',()=>dialog.close());
    dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close();});
    picker.addEventListener('change',refresh);
    refresh();
  });
  const visibility=()=>document.body.classList.toggle('ofl-theme-hidden',document.hidden);
  if(document.body.matches('.home-page,.identification-page')) {
    visibility();
    document.addEventListener('visibilitychange',visibility);
  }
  const source=document.getElementById('ofl-imported-kiosk-theme');
  if(!source)return;
  const {config,motion,screen}=JSON.parse(source.textContent);
  const colors=document.body.style;
  document.body.classList.toggle('ofl-kit-integrated',config.chrome_style==='integrated');
  document.body.classList.toggle('ofl-kit-cutout',config.paper_style==='cutout');
  Object.entries(config.colors).forEach(([key,value])=>colors.setProperty('--ofl-'+key.replaceAll('_','-'),value));
  const local=(src) => {
    const url=new URL(src,location.href);
    if(url.origin!==location.origin || !url.pathname.includes('/habillage/ressource/'))return null;
    return url.href;
  };
  const cover=(name,key)=>{
    if(!config[key])return;
    const url=local(config[key]);
    if(url)colors.setProperty('--ofl-'+name,'url('+JSON.stringify(url)+')');
  };
  for(const [name,key] of [['backdrop','background'],['foreground','foreground'],['panel-texture','panel_texture'],
    ['gauge-tip','gauge_tip'],['countdown-fill','countdown_fill']]) cover(name,key);
  const countdown=document.querySelector('[data-departure-dialog]');
  const footer=document.querySelector('.site-footer');
  if(footer && config.decorations.some(item=>item.anchor==='ground' && item.screen===screen)) {
    let update=0;
    const align=()=>{
      if(update)return;
      update=requestAnimationFrame(()=>{
        update=0;
        const height=document.documentElement.clientHeight;
        colors.setProperty('--ofl-kit-ground',(height-footer.getBoundingClientRect().top)+'px');
      });
    };
    align();
    window.addEventListener('resize',align,{passive:true});
    document.addEventListener('scroll',align,{capture:true,passive:true});
    if(typeof ResizeObserver==='function'){
      const measure=new ResizeObserver(align);
      [footer,document.querySelector('.page-shell')].filter(Boolean).forEach(el=>measure.observe(el));
    }
  }
  const layerAnimations=[];
  const sceneTracks=[];
  function layerFor(parent,screenName) {
    const scene=document.createElement('div');scene.className='ofl-kit-scene';
    scene.setAttribute('aria-hidden','true');
    const nodes=['back','foreground','front'].map(tag=>{
      const el=document.createElement('div');el.className=tag==='foreground'?'ofl-kit-foreground':'ofl-kit-layer';
      scene.append(el);return el;
    });
    if(screenName==='departure')nodes[1].remove();
    for (const layer of config.decorations.filter(entry=>entry.screen===screenName)) {
      const el=document.createElement('span');el.className='ofl-kit-decoration';
      Object.assign(el.style,{left:layer.x+'%',top:layer.y+'%',width:layer.width+'%',opacity:String((layer.opacity??100)/100)});
      if(layer.min_px)el.style.minWidth=layer.min_px+'px';
      if(layer.max_px)el.style.maxWidth=layer.max_px+'px';
      if(layer.anchor==='bottom') {
        el.classList.add('ofl-kit-bottom');
        el.style.top='auto';el.style.setProperty('--ofl-kit-lane-offset',layer.y+'vh');
      }
      if(layer.anchor==='ground') {
        el.classList.add('ofl-kit-ground');
        el.style.top='auto';
        el.style.setProperty('--ofl-kit-trim',((layer.ground_trim_bps??0)/100)+'%');
      }
      const images=[layer.image,...layer.frames].map((src,i)=>{
        const img=document.createElement('img');img.alt='';img.draggable=false;img.decoding='async';
        if(i)img.style.opacity='0';
        const url=local(src);if(url)img.src=url;
        el.append(img);return img;
      });
      const mount=layer.anchor==='counter'?document.querySelector('.counter-primary'):
        layer.anchor==='visitor'?document.querySelector('.touch-visitor'):null;
      if(mount) {
        mount.classList.add('ofl-kit-anchor');
        el.classList.add('ofl-kit-perched');
        mount.append(el);
      } else if(!['counter','visitor'].includes(layer.anchor))nodes[layer.layer==='front'?2:0].append(el);
      if(layer.tracks) {
        el.style.opacity='0';
        el.style.willChange=motion?'transform, opacity':'auto';
        if(motion)sceneTracks.push({layer,el,images,jitter:0,lastPose:0});
      }
      if (motion && el.animate && layer.duration_ms) {
        const duration=layer.duration_ms,cycle=layer.cycle_ms??duration,ratio=duration/cycle;
        const base={transform:'translate(0,0) rotate(0deg)',opacity:(layer.opacity??100)/100,offset:0};
        const finish={transform:`translate(${layer.move_x??0}vw,${layer.move_y??0}vh) rotate(${layer.rotate??0}deg)`,
          opacity:(layer.end_opacity??layer.opacity??100)/100,offset:ratio};
        const timing={duration:cycle,delay:layer.delay_ms??0,iterations:Infinity,direction:layer.alternate?'alternate':'normal'};
        const a=el.animate(ratio===1?[base,finish]:[base,finish,{...finish,offset:1}],timing);
        layerAnimations.push([a,screenName]);
        if(images.length>1)images.forEach((img,i)=>{
          const begin=ratio*i/images.length,end=ratio*(i+1)/images.length;
          const frames=[{opacity:i===0?1:0,offset:0}];
          if(begin>0)frames.push({opacity:1,offset:begin});
          if(end<1 && i<images.length-1)frames.push({opacity:0,offset:end});
          frames.push({opacity:i===images.length-1?1:0,offset:1});
          layerAnimations.push([img.animate(frames,{...timing,easing:'steps(1,end)'}),screenName]);
        });
      }
    }
    parent.prepend(scene);
  }
  layerFor(document.body,screen);
  if(countdown)layerFor(countdown.querySelector('.departure-dialog'),'departure');
  const less=matchMedia('(prefers-reduced-motion: reduce)');
  const scenePlan=config.scenes?.[screen];
  let frame=0,logical=0,stamp=0,painted=-Infinity,cycle=0;
  function draw(now) {
    frame=0;
    if(document.hidden || less.matches || countdown?.open) return;
    if(stamp)logical+=now-stamp;
    stamp=now;
    if(now-painted>=30) {
      painted=now;
      let special=Boolean(scenePlan.every && (cycle+1)%scenePlan.every===0);
      let duration=special?scenePlan.special_ms:scenePlan.normal_ms;
      if(logical>=duration) {
        logical%=duration;cycle++;
        special=Boolean(scenePlan.every && (cycle+1)%scenePlan.every===0);
        for(const item of sceneTracks)item.jitter=(Math.random()*2-1)*(item.layer.jitter_x??0);
      }
      for(const item of sceneTracks) {
        const {el,layer,images}=item;
        const points=special?(layer.tracks.special||layer.tracks.normal):layer.tracks.normal;
        const time=Math.min(logical,points.at(-1).at);
        const endIndex=points.findIndex(point=>point.at>time);
        const index=endIndex<0?points.length-1:endIndex-1;
        const a=points[index],b=points[index+1]||a;
        const mix=(key,value)=>(a[key]??value)+((b[key]??value)-(a[key]??value))*(a===b?0:(time-a.at)/(b.at-a.at));
        el.style.transform=`translate3d(${mix('x',0)+item.jitter}vw,${mix('y',0)}vh,0) rotate(${mix('angle',0)}deg) scaleY(${mix('scale_y',100)/100})`;
        el.style.opacity=String(mix('opacity',100)/100);
        const pose=a.pose===-1?Math.floor(time/(layer.frame_ms??100))%(layer.loop_frames??images.length):a.pose??0;
        if(item.lastPose!==pose){
          images[item.lastPose].style.opacity='0';images[pose].style.opacity='1';item.lastPose=pose;
        }
      }
    }
    frame=requestAnimationFrame(draw);
  }
  const update=()=>{
    layerAnimations.forEach(([animation,on])=>{
      if(less.matches) { animation.pause();animation.currentTime=0; }
      else if(document.hidden||(on==='departure'?!countdown?.open:countdown?.open))animation.pause();
      else animation.play();
    });
    if(!sceneTracks.length || !scenePlan)return;
    if(less.matches || document.hidden || countdown?.open) {
      if(frame)cancelAnimationFrame(frame);
      frame=stamp=0;
      if(less.matches)for(const {el} of sceneTracks)el.style.opacity='0';
    } else if(!frame)frame=requestAnimationFrame(draw);
  };
  if(countdown)new MutationObserver(update).observe(countdown,{attributes:true,attributeFilter:['open']});
  document.addEventListener('visibilitychange',update);
  less.addEventListener?.('change',update);
  update();
})();
