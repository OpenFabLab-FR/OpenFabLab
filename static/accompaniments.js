(() => {
  const form=document.querySelector('[data-support-exchange]');
  const parent=form?.elements.structure_id;
  const project=form?.elements.project_id;
  if(parent && project) {
    const inline=form.querySelector('[data-support-inline-project]');
    const filter=()=>{
      for(const entry of project.options) {
        if(!entry.dataset.structure)continue;
        const valid=entry.dataset.structure===parent.value;
        entry.hidden=!valid;entry.disabled=!valid;
        if(!valid && entry.selected)project.value='';
      }
      if(inline) {
        inline.hidden=project.value!=='new';
        inline.querySelector('input').disabled=inline.hidden;
        inline.querySelector('input').required=!inline.hidden;
      }
    };
    parent.addEventListener('change',filter);
    project.addEventListener('change',filter);
    filter();
  }
  document.querySelector('[data-support-print]')?.addEventListener('click',()=>window.print());
  const normalize=value=>value.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
  for(const toggle of document.querySelectorAll('[data-support-separate]')){
    const fields=document.getElementById(toggle.getAttribute('aria-controls'));
    if(!fields)continue;
    const sync=()=>{fields.hidden=!toggle.checked;};
    toggle.addEventListener('change',sync);sync();
  }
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
  const picker=form?.querySelector('[data-support-picker]');
  if(picker && parent){
    const search=picker.querySelector('[data-support-query]'),results=picker.querySelector('.support-suggestions');
    const status=picker.querySelector('[data-support-status]'),create=picker.querySelector('[data-support-create]');
    const quick=picker.querySelector('.support-quick-new'),name=form.elements.quick_name,source=form.elements.structure_source;
    const client=form.elements.client_ref;
    const selected=picker.querySelector('[data-support-selected]');
    const chosen=(label='',meta='')=>{
      selected.hidden=!label;
      selected.querySelector('[data-support-selected-name]').textContent=label;
      selected.querySelector('[data-support-selected-meta]').textContent=meta;
      search.closest('label').hidden=!!label;
      create.hidden=!!label;
      status.textContent='';
    };
    let timer, pending;
    const close=()=>{clearTimeout(timer);pending?.abort();results.replaceChildren();results.hidden=true;};
    const select=(value)=>{parent.value=value.startsWith('s:')?value.slice(2):'';
      client.value=value.startsWith('c:')?value.slice(2):'';
      parent.dispatchEvent(new Event('change'));
    };
    const toggle=(open)=>{quick.hidden=!open;create.setAttribute('aria-expanded',String(open));name.required=open;
      source.value=open?'new':'';search.setCustomValidity('');};
    const show=async()=>{
      const request=new AbortController();pending=request;status.textContent=picker.dataset.loading;
      try{
        const url=new URL(picker.dataset.url,location.href);url.searchParams.set('q',search.value);
        const response=await fetch(url,{signal:request.signal,credentials:'same-origin'});
        if(!response.ok)throw Error();
        const {items}=await response.json();if(request.signal.aborted)return;
        for(const item of items) {
          const li=document.createElement('li'),button=document.createElement('button');
          const label=document.createElement('strong'),meta=document.createElement('small');
          button.type='button';label.textContent=item.name;
          meta.textContent=[item.kind,item.city,item.postal,item.source].filter(Boolean).join(' · ');
          button.append(label,meta);li.append(button);results.append(li);
          button.addEventListener('click',()=>{
            select(item.key);toggle(false);search.value=item.name;close();chosen(item.name,meta.textContent);
            selected.querySelector('[data-support-change]').focus();
          });
        }
        results.hidden=!items.length;
        status.textContent=items.length?'':picker.dataset.empty;
      }catch {if(!request.signal.aborted)status.textContent=picker.dataset.error;}
    };
    search.addEventListener('input',()=>{
      close();toggle(false);select('');status.textContent='';
      if(search.value.trim().length>=2)timer=setTimeout(show,170);
    });
    picker.addEventListener('keydown',event=>{
      if(event.key==='Escape'){close();search.focus();}
      if(!results.hidden && ['ArrowDown','ArrowUp'].includes(event.key)) {
        const choices=[...results.querySelectorAll('button')],i=choices.indexOf(document.activeElement);
        if(choices.length){
          const next=i+(event.key==='ArrowDown'?1:-1);
          (choices[next]||search).focus();event.preventDefault();
        }
      }
    });
    create.addEventListener('click',()=>{
      const open=quick.hidden;close();select('');toggle(open);
      if(open){status.textContent='';if(!name.value)name.value=search.value;name.focus();}
    });
    selected.querySelector('[data-support-change]').addEventListener('click',()=>{
      select('');chosen();search.value='';search.focus();
    });
    if(source.value==='new')toggle(true);
    else if(parent.value||client.value)chosen(search.value,status.textContent.trim());
    form.addEventListener('submit',event=>{
      if(!parent.value&&!client.value&&source.value!=='new'){
        search.setCustomValidity(picker.dataset.required);search.reportValidity();event.preventDefault();
      }
    });
  }
})();
