(() => {
  const form=document.querySelector('[data-support-exchange]');
  const parent=form?.elements.structure_id;
  const project=form?.elements.project_id;
  if(parent && project) {
    const filter=()=>{
      for(const entry of project.options) {
        if(!entry.dataset.structure)continue;
        const valid=entry.dataset.structure===parent.value;
        entry.hidden=!valid;entry.disabled=!valid;
        if(!valid && entry.selected)project.value='';
      }
    };
    parent.addEventListener('change',filter);
    filter();
  }
  document.querySelector('[data-support-print]')?.addEventListener('click',()=>window.print());
  const normalize=value=>value.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
  for(const field of document.querySelectorAll('[data-support-search]'))field.addEventListener('input',()=>{
    const target=field.form?.elements[field.dataset.supportSearch];if(!target)return;
    const terms=normalize(field.value).trim().split(/\s+/);
    for(const choice of target.options)choice.hidden=!!choice.value&&!choice.selected&&!terms.every(word=>normalize(choice.textContent).includes(word));
  });
  const client=document.querySelector('select[name=billing_client_id]');
  if(client){
    const preview=document.querySelector('[data-support-client-preview]');
    client.addEventListener('change',()=>{const info=client.selectedOptions[0]?.dataset||{};preview.textContent=[info.name,info.postal,info.city].filter(Boolean).join(' · ');});
    document.querySelector('[data-support-client-apply]')?.addEventListener('click',()=>{
      const info=client.selectedOptions[0]?.dataset;if(!info?.name)return;
      for(const field of ['name','city','postal'])if(info[field])client.form.elements[field].value=info[field];
      client.form.elements.commune_code.value='';
    });
  }
  for(const city of document.querySelectorAll('[data-support-communes]')){
    const zone=city.parentElement.querySelector('[data-support-commune-results]');let pending=0,timer;
    const postal=city.form.elements.postal;
    const search=()=>{
      const ticket=++pending;city.form.elements.commune_code.value='';zone.replaceChildren();clearTimeout(timer);
      if(city.value.trim().length<2)return;
      timer=setTimeout(async()=>{
        try{
          const url=new URL(city.dataset.supportCommunes,location.href);url.searchParams.set('q',city.value);url.searchParams.set('postal',postal.value);
          const response=await fetch(url);if(!response.ok||ticket!==pending)return;
          const data=await response.json();if(ticket!==pending)return;
          for(const row of data.items||[]){
            const button=document.createElement('button');button.type='button';button.className='admin-button secondary compact';
            button.textContent=row.name+' · '+row.postals.join(', ');
            button.addEventListener('click',()=>{city.value=row.name;if(!postal.value&&row.postals.length===1)postal.value=row.postals[0];city.form.elements.commune_code.value=row.code;zone.replaceChildren();city.focus();});
            zone.append(button);
          }
        }catch{/* Free-form declared values remain usable. */}
      },180);
    };
    city.addEventListener('input',search);postal?.addEventListener('input',search);
  }
  const quick=form?.querySelector('[data-quick-structure]');
  if(quick&&parent){
    let token='';const action=quick.querySelector('[data-quick-save]'),output=quick.querySelector('[data-quick-output]');
    quick.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('[data-quick]')){e.preventDefault();action.click();}});
    action.addEventListener('click',async()=>{
      if(action.disabled)return;
      if(!token)token=Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
      const values=new FormData();for(const field of quick.querySelectorAll('[data-quick]'))values.set(field.dataset.quick,field.value);
      values.set('request_key',token);values.set('evolution_csrf',form.elements.evolution_csrf.value);action.disabled=true;
      try{
        const response=await fetch(quick.dataset.quickStructure,{method:'POST',body:values});const entry=await response.json();
        if(!response.ok){output.textContent=entry.error||'';token='';return;}
        if(![...parent.options].some(o=>o.value===String(entry.id)))parent.add(new Option([entry.name,entry.city].filter(Boolean).join(' · '),entry.id));
        parent.value=entry.id;parent.dispatchEvent(new Event('change'));quick.open=false;token='';
        for(const field of quick.querySelectorAll('[data-quick]'))field.value='';output.textContent='';
      }catch{output.textContent='…';}finally{action.disabled=false;}
    });
  }
})();
