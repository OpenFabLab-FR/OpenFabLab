/* OFL native UI marked */
'use strict';
  const __oflT_97bf2a78=text=>window.OFLTranslate?.(text)||text;
// One reusable badge behavior: real text stays in the DOM for assistive
// technology; truncated labels can be read in a touch/keyboard dialog.
function refreshCategoryBadge(badge) {
  const label = badge.textContent.trim();
  badge.title = label;
  const truncated = badge.scrollWidth > badge.clientWidth + 1;
  badge.toggleAttribute('data-category-truncated', truncated);
  if (truncated && !badge.closest('button, a')) {
    badge.tabIndex = 0; badge.setAttribute('role', 'button');
    badge.setAttribute('aria-label', __oflT_97bf2a78("Catégorie : ") + label + __oflT_97bf2a78(". Afficher le nom complet."));
    badge.setAttribute('aria-haspopup', 'dialog');
  } else { badge.removeAttribute('tabindex'); badge.removeAttribute('role'); badge.removeAttribute('aria-haspopup'); badge.removeAttribute('aria-label'); }
}
const badgeObserver = typeof ResizeObserver === 'function' ? new ResizeObserver(entries => entries.forEach(({target}) => refreshCategoryBadge(target))) : null;
function prepareCategoryBadge(badge) { refreshCategoryBadge(badge); badgeObserver?.observe(badge); }
document.querySelectorAll('.category-badge').forEach(prepareCategoryBadge);
document.fonts?.ready.then(() => document.querySelectorAll('.category-badge').forEach(refreshCategoryBadge));
function revealCategory(badge) {
  if (document.querySelector('.category-label-dialog[open]')) return;
  document.querySelectorAll('.category-label-dialog:not([open])').forEach(dialog => dialog.remove());
  const dialog = document.createElement('dialog'); dialog.className = 'category-label-dialog';
  const title = document.createElement('h2'); title.id = 'category-label-title'; title.textContent = __oflT_97bf2a78("Catégorie");
  const text = document.createElement('p'); text.textContent = badge.textContent.trim();
  const close = document.createElement('button'); close.type = 'button'; close.className = 'admin-button secondary compact'; close.textContent = __oflT_97bf2a78("Fermer");
  close.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => { dialog.remove(); if (!document.querySelector('.category-label-dialog[open]')) (badge.closest('button,a') || badge).focus(); });
  dialog.setAttribute('aria-labelledby', title.id); dialog.append(title, text, close); document.body.append(dialog); dialog.showModal(); close.focus();
}
document.addEventListener('click', event => {
  const badge = event.target.closest('.category-badge[data-category-truncated]');
  if (badge) { event.preventDefault(); event.stopPropagation(); revealCategory(badge); }
}, true);
document.addEventListener('keydown', event => {
  if (['Enter',' '].includes(event.key) && event.target.matches('.category-badge[data-category-truncated]')) {
    event.preventDefault(); event.stopPropagation(); revealCategory(event.target);
  }
});
document.querySelectorAll('[data-affiliation-choice]').forEach(select => {
  const name = select.form.querySelector('[data-affiliation-name]');
  const update = () => { name.readOnly = select.value !== ''; if (select.value) name.value = select.selectedOptions[0].textContent; };
  select.addEventListener('change', update); update();
});
document.querySelectorAll('[data-minor-toggle]').forEach(box => {
  const form = box.form, exact = form.querySelector('[name="birth_date"]'), year = form.querySelector('[name="birth_year"]');
  if (!exact || !year) return;
  const update = () => {
    if (box.hasAttribute('data-keep-date')) {
      const current = form.querySelector('[data-collection-contact]') || form;
      const rules = JSON.parse(current.dataset.collectionContact);
      const entered = Number(year.value);
      const inferred = entered >= 1900 && Number(rules.today.slice(0,4))-entered < 18;
      const needsDate = box.checked || (inferred && current.dataset.collectionCreate === '1');
      exact.required = needsDate;
      exact.parentElement.dataset.empty = exact.value ? '0' : '1';
      year.readOnly = Boolean(exact.value);
      if (exact.value) year.value = exact.value.slice(0,4);
      year.required = !needsDate && !exact.value && year.dataset.originalRequired === '1';
      form.querySelector('[data-year-mark]').hidden = !year.required;
      form.querySelector('[data-date-mark]').hidden = !needsDate;
      return;
    }
    const showDate = box.checked || exact.value !== '';
    exact.closest('[data-birth-date]').hidden = !showDate;
    exact.required = box.checked;
    year.closest('[data-birth-year]').hidden = box.checked;
    year.required = !box.checked && year.dataset.originalRequired === '1';
  };
  year.dataset.originalRequired = year.required ? '1' : '0';
  box.addEventListener('change', update);
  if(box.hasAttribute('data-keep-date')){
    exact.addEventListener('input',update);
    year.addEventListener('input',update);
  }
  update();
});
document.querySelectorAll('form[data-collection-contact]').forEach(form => {
  const rules=JSON.parse(form.dataset.collectionContact), fields=form.elements;
  const creating=form.dataset.collectionCreate==='1';
  const initial={email:fields.email.value,phone:fields.phone.value};
  const update=()=>{
    const date=fields.birth_date.value, year=Number(date.slice(0,4)||fields.birth_year.value);
    const years=year>=1900 ? Number(rules.today.slice(0,4))-year-(date&&date.slice(5)>rules.today.slice(5)?1:0) : null;
    const group=years===null?'unknown':years<rules.autonomy?'dependent':years<rules.responsible_age?'autonomous':'responsible';
    const confirmedGuardian=years!==null&&years<18&&Boolean(form.querySelector('[name="responsible_ids"]:checked'));
    const hasOverride=fields.collection_contact_override?.checked;
    // When birth details are required but not yet entered, preview the explicit
    // adult choice rather than marking both contacts from the unknown-age fallback.
    const pendingAge=creating&&years===null&&fields.birth_year.dataset.originalRequired==='1';
    const mode=hasOverride||confirmedGuardian||(!creating&&!rules.adult) ? 'none' :
               pendingAge ? (rules.adult||'none') :
               years!==null&&years>=18&&rules.adult ? rules.adult : rules[group];
    for (const key of ['email','phone']) {
      const required=(creating||initial[key])&&(mode==='both'||mode===key);
      form.querySelector('[data-contact-mark="'+key+'"]').hidden=!required;
      if(required)fields[key].setAttribute('aria-required','true');
      else fields[key].removeAttribute('aria-required');
    }
    form.querySelector('[data-contact-either]').hidden=mode!=='either'||(!creating&&!initial.email&&!initial.phone);
  };
  form.addEventListener('input',update);
  form.addEventListener('change',update);
  update();
});
document.querySelectorAll('[data-character-count]').forEach(input => {
  const status = input.parentElement.querySelector('[data-character-status]');
  const update = () => { if (status) status.textContent = Array.from(input.value).length + ' / ' + input.maxLength + __oflT_97bf2a78(" caractères"); };
  input.addEventListener('input', update); update();
});
document.querySelectorAll('[data-welcome-email]').forEach(box => {
  const input = box.form?.querySelector('[name="email"]');
  if (!input) return;
  const update = () => {
    const valid = input.value.trim() !== '' && input.validity.valid;
    box.disabled = !valid || box.dataset.smtpReady !== '1';
    if (box.disabled) box.checked = false;
    else if (box.dataset.welcomeDefault === '1' && !box.dataset.userChosen) box.checked = true;
  };
  box.addEventListener('change', () => { box.dataset.userChosen = '1'; });
  input.addEventListener('input', update); update();
});
document.querySelectorAll('[data-enrollment-receipt]').forEach(element => {
  window.setTimeout(() => location.replace(element.dataset.home), 60000);
});

document.querySelectorAll('[data-session-toggle]').forEach(button => {
  const row = document.getElementById(button.getAttribute('aria-controls'));
  if (!row) return;
  const close = () => { row.hidden = true; button.setAttribute('aria-expanded', 'false'); button.focus(); };
  button.addEventListener('click', () => {
    if (!row.hidden) return close();
    row.hidden = false; button.setAttribute('aria-expanded', 'true');
    row.querySelector('input:not([type="hidden"])')?.focus();
  });
  row.querySelector('[data-session-close]')?.addEventListener('click', close);
  row.addEventListener('keydown', event => { if (event.key === 'Escape') { event.preventDefault(); close(); } });
});

// One ordering component for all registries. Pointer gestures are limited to
// the handle: normal form editing and scrolling remain native on touch screens.
document.querySelectorAll('[data-order-list]').forEach(list => {
  const items = () => Array.from(list.children).filter(el => el.dataset.orderKey);
  const status = list.parentElement.querySelector('[data-order-status]');
  let busy = false, drag = null;
  const announce = text => { if (status) status.textContent = text; };
  const update = () => items().forEach((el, i, all) => {
    el.querySelector('[data-order-move="-1"]').disabled = busy || i === 0;
    el.querySelector('[data-order-move="1"]').disabled = busy || i === all.length - 1;
  });
  const persist = async before => {
    busy = true; update(); list.setAttribute('aria-busy', 'true'); announce('Enregistrement…');
    try {
      const body = new URLSearchParams({evolution_csrf: list.dataset.csrf, keys: JSON.stringify(items().map(el => el.dataset.orderKey))});
      const response = await fetch(list.dataset.orderUrl, {method: 'POST', credentials: 'same-origin', body});
      const result = await response.json();
      if (!response.ok || !result.ok) throw new Error();
      announce('Ordre enregistré.');
    } catch (_) {
      before.forEach(el => list.append(el));
      announce('Ordre non enregistré. La liste précédente est rétablie ; rechargez la page et réessayez.');
    } finally { busy = false; list.removeAttribute('aria-busy'); update(); }
  };
  list.addEventListener('click', event => {
    const button = event.target.closest('[data-order-move]');
    if (!button || busy) return;
    const card = button.closest('[data-order-key]'), before = items();
    const target = before[before.indexOf(card) + Number(button.dataset.orderMove)];
    if (!target) return;
    if (Number(button.dataset.orderMove) < 0) list.insertBefore(card, target);
    else list.insertBefore(target, card);
    // Keep focus on a usable control even when the item reaches an end.
    const direction = button.dataset.orderMove;
    persist(before).then(() => {
      const next = card.querySelector('[data-order-move="' + direction + '"]');
      (next.disabled ? card.querySelector('[data-order-move="' + (direction === '1' ? '-1' : '1') + '"]') : next).focus();
    });
  });
  list.addEventListener('pointerdown', event => {
    const handle = event.target.closest('.drag-handle');
    if (!handle || busy || (event.pointerType === 'mouse' && event.button !== 0)) return;
    event.preventDefault();
    drag = {card: handle.closest('[data-order-key]'), before: items(), pointer: event.pointerId, handle};
    handle.setPointerCapture(event.pointerId); drag.card.classList.add('is-dragging');
  });
  list.addEventListener('pointermove', event => {
    if (!drag || drag.pointer !== event.pointerId) return;
    const target = document.elementFromPoint(event.clientX, event.clientY)?.closest('[data-order-key]');
    if (!target || target.parentElement !== list || target === drag.card) return;
    const bounds = target.getBoundingClientRect();
    list.insertBefore(drag.card, event.clientY < bounds.top + bounds.height / 2 ? target : target.nextSibling);
  });
  const finish = cancelled => {
    if (!drag) return;
    const {card, before, handle, pointer} = drag; drag = null;
    card.classList.remove('is-dragging');
    if (handle.hasPointerCapture(pointer)) handle.releasePointerCapture(pointer);
    if (cancelled) { before.forEach(el => list.append(el)); update(); return; }
    if (items().some((el, i) => el !== before[i])) persist(before);
  };
  list.addEventListener('pointerup', () => finish(false));
  list.addEventListener('pointercancel', () => finish(true));
  list.addEventListener('keydown', event => { if (event.key === 'Escape') finish(true); });
  update();
});

// Existing category forms also remain explicitly submit-able without JS.
document.querySelectorAll('[data-order-key] .category-form, [data-order-key] .resource-category-form').forEach(form => {
  let queue = Promise.resolve(), sequence = 0;
  const status = form.closest('[data-order-list]').parentElement.querySelector('[data-order-status]');
  const save = () => {
    if (!form.reportValidity()) return;
    const body = new FormData(form), version = ++sequence;
    queue = queue.then(async () => {
      if (status) status.textContent = __oflT_97bf2a78("Enregistrement…");
      try {
        // A hidden input named "action" masks HTMLFormElement.action.
        const response = await fetch(form.getAttribute('action') || location.href, {method:'POST', body, credentials:'same-origin', headers:{'X-OpenFabLab-Autosave':'1'}});
        if (!response.headers.get('content-type')?.includes('application/json')) throw new Error(__oflT_97bf2a78("Réglages non enregistrés. La session ou le serveur doit être vérifié."));
        const result = await response.json();
        if (!response.ok || !result.ok) throw new Error(__oflT_97bf2a78(result.message) || __oflT_97bf2a78("Réglages non enregistrés."));
        if (version === sequence && status) status.textContent = __oflT_97bf2a78("Réglages enregistrés.");
      } catch (error) {
        if (status) status.textContent = __oflT_97bf2a78(error.message) + __oflT_97bf2a78(" Rechargez pour retrouver les réglages enregistrés.");
      }
    });
  };
  form.addEventListener('change', save);
  form.addEventListener('submit', event => { event.preventDefault(); save(); });
});

// No auto-play or automatic navigation. A small dialog provides a keyboard/
// touch equivalent to hover details, with an explicit link to the source page.
// Use the measured line box, including wrapped time ranges on narrow lanes.
const timedEvents=document.querySelectorAll('.calendar-event');
if(timedEvents.length){
 const tip=document.createElement('div');
 tip.className='calendar-event-tip';tip.hidden=true;tip.setAttribute('aria-hidden','true');document.body.append(tip);
 const size=new ResizeObserver(entries=>{
  for(const {target} of entries){
   const title=target.querySelector('strong'),hours=target.querySelector('.event-hours');
   if(!title||!hours)continue;
   const line=parseFloat(getComputedStyle(title).lineHeight);
   const free=target.clientHeight-hours.offsetHeight-4;
   target.style.setProperty('--title-lines',Math.max(1,Math.floor(free/line)));
  }
 });
 const hide=()=>{tip.hidden=true;};
 for(const item of timedEvents){
  size.observe(item);
  const label=item.title;
  if(!label)continue;
  item.setAttribute('aria-label',label);
  item.removeAttribute('title');
  function show(){
   const rect=item.getBoundingClientRect();
   tip.textContent=label;tip.hidden=false;
   tip.style.left=Math.max(6,Math.min(rect.left,innerWidth-tip.offsetWidth-8))+'px';
   tip.style.top=(rect.bottom+tip.offsetHeight+8<innerHeight?rect.bottom+4:Math.max(4,rect.top-tip.offsetHeight-4))+'px';
  }
  item.addEventListener('mouseenter',show);
  item.addEventListener('focus',show);
  for(const event of ['mouseleave','blur','click'])item.addEventListener(event,hide);
 }
 window.addEventListener('scroll',hide,true);
 document.addEventListener('keydown',e=>{if(e.key==='Escape')hide();});
}
document.querySelectorAll('[data-calendar-detail]').forEach(link => {
  link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    const dialog = document.createElement('dialog'); dialog.className = 'calendar-dialog';
    const title = document.createElement('h2'); title.id = 'calendar-dialog-title'; title.textContent = link.dataset.title;
    dialog.setAttribute('aria-labelledby', title.id);
    const details = document.createElement('p'); details.className = 'multiline'; details.textContent = link.dataset.details;
    const people = document.createElement('ul'); people.className = 'calendar-people';
    let rows = [];
    try { rows = JSON.parse(link.dataset.people || '[]'); } catch (_) { /* Keep the source page accessible. */ }
    if (Array.isArray(rows)) rows.forEach(person => {
      const row = document.createElement('li');
      const name = document.createElement('strong'); name.textContent = person.name;
      row.append(name);
      if (person.category && /^[a-zA-Z0-9_-]+$/.test(person.category)) {
        const badge = document.createElement('span'); badge.className = 'category-badge category-' + person.category;
        badge.textContent = person.category_label || person.category;
        row.append(badge);
      }
      if (person.state) { const state = document.createElement('span'); state.className = 'calendar-person-state'; state.textContent = person.state; row.append(state); }
      people.append(row);
    });
    const open = document.createElement('a'); open.href = link.href; open.className = 'admin-button primary compact'; open.textContent = link.dataset.actionLabel || __oflT_97bf2a78("Ouvrir la page");
    const close = document.createElement('button'); close.type = 'button'; close.className = 'admin-button secondary compact'; close.textContent = __oflT_97bf2a78("Fermer");
    close.addEventListener('click', () => dialog.close());
    dialog.addEventListener('close', () => { dialog.remove(); link.focus(); });
    dialog.append(title, details);
    if (link.dataset.description) {
      const text = link.dataset.description;
      const description = document.createElement(text.length > 260 ? 'details' : 'p'); description.className = 'calendar-description';
      if (text.length > 260) {
        const summary = document.createElement('summary'); summary.textContent = __oflT_97bf2a78("Lire la description complète");
        const preview = document.createElement('p'); preview.className = 'calendar-description-preview'; preview.textContent = text.slice(0, 160) + '…';
        const full = document.createElement('p'); full.textContent = text; description.append(summary, full);
        const update = () => { preview.hidden = description.open; full.hidden = !description.open; };
        description.addEventListener('toggle', update); update();
        dialog.append(preview);
      } else description.textContent = text;
      dialog.append(description);
    }
    if (people.childElementCount) dialog.append(people);
    const noteTemplate = document.getElementById('calendar-note-form');
    if (noteTemplate) {
      const note = noteTemplate.content.cloneNode(true);
      const form = note.querySelector('form');
      for (const key of ['kind', 'key', 'day']) form.elements.namedItem(key).value = link.dataset[key];
      form.elements.namedItem('note').value = link.dataset.note || '';
      form.addEventListener('submit', event => {
        if (form.dataset.saving === '1') { event.preventDefault(); return; }
        form.dataset.saving = '1';
        form.querySelector('button[type=submit]').disabled = true;
      });
      dialog.append(note);
    }
    const actions = document.createElement('div'); actions.className = 'calendar-dialog-actions';
    actions.append(open, close); dialog.append(actions); document.body.append(dialog); dialog.showModal(); close.focus();
    dialog.querySelectorAll('.category-badge').forEach(prepareCategoryBadge);
    const visibility = document.getElementById('calendar-visibility');
    if (visibility) {
      const button = document.createElement('button');button.type = 'button';button.className = 'admin-button secondary compact calendar-visibility-action';
      button.textContent = link.dataset.hidden === '1' ? __oflT_97bf2a78("Réafficher cet événement") : __oflT_97bf2a78("Masquer cet événement");
      button.addEventListener('click', () => {
        for (const key of ['kind', 'key', 'day']) visibility.elements.namedItem(key).value = link.dataset[key];
        visibility.elements.namedItem('hidden').value = link.dataset.hidden === '1' ? '0' : '1';
        visibility.submit();
      });actions.append(button);
    }
  });
});
