(() => {
  const map=document.querySelector('[data-territory-svg]'), info=document.querySelector('[data-map-selection]');
  if(!map||!info)return;
  const start=[0,0,900,530];
  let view=start.slice(), drag=null;
  const update=()=>map.setAttribute('viewBox',view.join(' '));
  const pick=item=>{
    if(!item)return;
    map.querySelector('[aria-pressed=true]')?.setAttribute('aria-pressed','false');
    item.setAttribute('aria-pressed','true');
    const {name,parent,count,share}=item.dataset;
    info.textContent=[name,parent,count+'/'+info.dataset.denominator,share==='—'?share:share+' %'].filter(Boolean).join(' · ');
  };
  map.addEventListener('click',e=>pick(e.target.closest('[data-territory-item]')));
  map.addEventListener('focusin',e=>pick(e.target.closest('[data-territory-item]')));
  map.addEventListener('keydown',e=>{
    const selected=e.target.closest('[data-territory-item]');
    if(selected && ['Enter',' '].includes(e.key)){e.preventDefault();pick(selected);}
    const step=view[2]/20,offset={ArrowUp:[0,-step],ArrowDown:[0,step],ArrowLeft:[-step,0],ArrowRight:[step,0]}[e.key];
    if(offset){e.preventDefault();view[0]+=offset[0];view[1]+=offset[1];update();}
  });
  for(const btn of document.querySelectorAll('[data-map-zoom]'))btn.addEventListener('click',()=>{
    const action=btn.dataset.mapZoom;
    if(action==='reset'){view=start.slice();update();return;}
    const old=view[2],width=Math.max(120,Math.min(900,old*(action==='in'?.78:1/.78))),height=width*530/900;
    view=[view[0]+(old-width)/2,view[1]+(view[3]-height)/2,width,height];update();
  });
  map.addEventListener('pointerdown',e=>{
    if(view[2]>=900||e.button!==0)return;
    drag={x:e.clientX,y:e.clientY,id:e.pointerId,moved:false};
  });
  map.addEventListener('pointermove',e=>{
    if(!drag||drag.id!==e.pointerId)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(!drag.moved && Math.abs(dx)+Math.abs(dy)<5)return;
    if(!drag.moved){drag.moved=true;map.setPointerCapture(e.pointerId);}
    const factor=view[2]/map.getBoundingClientRect().width;
    view[0]-=dx*factor;view[1]-=dy*factor;drag.x=e.clientX;drag.y=e.clientY;update();
  });
  for(const type of ['pointerup','pointercancel','pointerleave'])map.addEventListener(type,()=>{drag=null;});
})();
