/* Administrative dashboard only: fit whole entries, then disclose history. */
(() => {
  'use strict';
  const bookWindow=document.querySelector('[data-overview-booking-window]');
  const bookToggle=document.querySelector('[data-overview-bookings-toggle]');
  if(bookWindow && bookToggle) {
    const more=document.querySelector('[data-overview-bookings-more]');
    const all=document.querySelector('[data-overview-bookings-all]');
    bookToggle.hidden=false;
    bookToggle.addEventListener('click',()=>{
      const open=more.hidden;
      more.hidden=!open;all.hidden=!open;
      bookWindow.classList.toggle('is-open',open);
      bookToggle.textContent=open?bookToggle.dataset.less:bookToggle.dataset.more;
      bookToggle.setAttribute('aria-expanded',String(open));
      if(open)bookWindow.setAttribute('tabindex','0');
      else {bookWindow.removeAttribute('tabindex');bookWindow.scrollTop=0;}
    });
  }

  const recent=document.querySelector('[data-overview-recent]');
  const list=recent?.querySelector('[data-overview-recent-list]');
  const recentToggle=recent?.querySelector('[data-overview-recent-toggle]');
  if(list && recentToggle) {
    const mobile=matchMedia('(max-width:680px)');
    const rows=[...list.children], count=recent.querySelector('[data-overview-recent-count]');
    let frame=0,expanded=false;
    recent.classList.add('is-enhanced');
    function fit(){
      frame=0;
      const full=expanded||mobile.matches;
      const focused=document.activeElement;
      // Measure unhidden whole rows in one frame; flex reserves the space.
      let visible=full?(expanded?rows.length:Math.min(6,rows.length)):0;
      for(const row of rows)row.hidden=false;
      if(!full) {
        const cutoff=list.getBoundingClientRect().top+list.clientHeight+0.5;
        for(const row of rows) {
          if(row.getBoundingClientRect().bottom>cutoff)break;
          visible++;
        }
      }
      recentToggle.hidden=visible>=rows.length&&!expanded;
      rows.forEach((row,index)=>{
        row.hidden=index>=visible;
        if(row.hidden && row.contains(focused) && !recentToggle.hidden)recentToggle.focus({preventScroll:true});
      });
      count.textContent=visible+' / '+rows.length;
    }
    const schedule=()=>{if(!frame)frame=requestAnimationFrame(fit);};
    recentToggle.addEventListener('click',()=>{
      expanded=!expanded;
      list.classList.toggle('is-open',expanded);
      recentToggle.textContent=expanded?recentToggle.dataset.less:recentToggle.dataset.more;
      recentToggle.setAttribute('aria-expanded',String(expanded));
      if(!expanded)list.scrollTop=0;
      fit();
    });
    if('ResizeObserver' in window)new ResizeObserver(schedule).observe(list);
    window.addEventListener('resize',schedule,{passive:true});
    document.fonts?.ready.then(schedule);
    fit();
  }
  const toggle = document.querySelector('[data-overview-identifications-toggle]');
  const more = document.querySelector('[data-overview-identifications]');
  if (toggle && more) {
    toggle.hidden = false;
    toggle.addEventListener('click', () => {
      const expanded = more.hidden;
      more.hidden = !expanded;
      toggle.setAttribute('aria-expanded', String(expanded));
      toggle.textContent = expanded ? toggle.dataset.less : toggle.dataset.more;
    });
  }
})();
