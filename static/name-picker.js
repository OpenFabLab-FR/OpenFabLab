(() => {
  const element = (tag, text, cls) => {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  for (const root of document.querySelectorAll('[data-name-picker]')) {
    const data = root.dataset, territory = root.hasAttribute('data-territory-picker'), speaker = root.hasAttribute('data-speaker-picker'),
      commune = root.hasAttribute('data-commune-picker');
    const fallback = root.querySelector('[data-picker-fallback]'), target = fallback.querySelector('input');
    const interfaceNode = root.querySelector('[data-picker-interface]'), selected = root.querySelector('[data-picker-selected]');
    const input = root.querySelector('[data-picker-input]'), results = root.querySelector('[data-picker-results]');
    const status = root.querySelector('[data-picker-status]'), limit = Number(data.limit);
    let items;
    try { items = JSON.parse(data.initial); } catch { continue; }
    if (!Array.isArray(items)) continue;
    const before = target.value;
    const refresh = root.closest('form').querySelector('button[value=refresh]');
    const save = root.closest('form').querySelector('[data-save-commune]');
    const refreshDisabled = refresh?.disabled;
    let mode = items.length ? 'add' : 'main', timer, pending, sequence = 0;
    const sync = () => {
      target.value = items.map(i => i.code).join(' ');
      if (refresh) refresh.disabled = refreshDisabled || before.trim() !== target.value.trim();
      if (save) save.disabled = !items.length;
    };
    const button = (text, fn) => {
      const b = element('button', text, 'admin-button secondary compact');
      b.type = 'button';
      b.addEventListener('click', fn);
      return b;
    };
    const row = (item, detail, action) => {
      const li = element('li', '', 'ofl-picker-row'), copy = element('div');
      if (detail) copy.append(element('small', detail));
      copy.append(element('strong', item.name));
      li.append(copy, action);
      return li;
    };
    const reset = () => {
      clearTimeout(timer);
      pending?.abort();
      sequence++;
      input.value = '';
      results.replaceChildren();
      status.textContent = '';
    };
    const show = () => {
      selected.replaceChildren(...items.map((item, index) => {
        const edit = territory && index === 0;
        const action = button(edit ? data.change : data.remove, () => {
          if (edit) mode = 'main';
          else { items.splice(index, 1); sync(); show(); }
          reset();
          status.textContent = edit ? data.principal : '';
          input.focus();
        });
        action.setAttribute('aria-label', action.textContent + ' : ' + item.name);
        if (speaker) {
          action.textContent = '×';
          action.className = 'ofl-picker-remove';
          const chip = element('li', '', 'ofl-picker-chip');
          const text = element('span', item.name);
          if (item.detail) text.append(element('small', item.detail));
          chip.append(text,action);
          return chip;
        }
        return row(item, territory ? (edit ? data.principal : data.partner) : item.detail || item.code, action);
      }));
    };
    input.addEventListener('keydown', e => { if (e.key === 'Enter') e.preventDefault(); });
    input.addEventListener('input', () => {
      clearTimeout(timer);
      pending?.abort();
      const id = ++sequence, q = input.value.trim();
      status.textContent = '';
      results.replaceChildren();
      if (q.length < 2) return;
      timer = setTimeout(async () => {
        pending = new AbortController();
        try {
          const endpoint = new URL(data.url, location.href);
          endpoint.searchParams.set('q', q);
          const reply = await fetch(endpoint, {signal:pending.signal, headers:{Accept:'application/json'},cache:'no-store'});
          if (!reply.ok) throw new Error();
          const found = (await reply.json()).filter(item => !items.some(existing => existing.code === item.code));
          if (id !== sequence) return;
          status.textContent = found.length ? '' : data.empty;
          for (const item of found) {
            const choose = () => {
              if (territory && mode === 'main') {
                if (items.length) items.splice(0, 1, item);
                else items.push(item);
                mode = 'add';
              } else if (commune) {
                items.splice(0, items.length, item);
              } else {
                if (items.length >= limit) { status.textContent = data.limitText; return; }
                items.push(item);
              }
              sync(); show(); reset(); input.focus();
            };
            const action = button(commune || territory && mode === 'main' ? data.choose : data.add, choose);
            action.setAttribute('aria-label', action.textContent + ' : ' + item.name);
            const detail = territory ? [...item.departments,item.code].join(' · ') : item.detail || item.code;
            if (speaker || commune) {
              const ambiguous = found.some(other => other !== item && other.name === item.name && other.detail === item.detail);
              const copy = element('span'), match = element('li');
              action.className = 'family-choice ofl-picker-hit';
              action.removeAttribute('aria-label');
              copy.append(element('strong',item.name),element('small', ambiguous ? detail+' · '+item.code : detail));
              const plus = element('span','+','ofl-picker-plus');
              plus.setAttribute('aria-hidden','true');
              action.replaceChildren(copy,plus);
              match.append(action); results.append(match);
              continue;
            }
            results.append(row(item, detail, action));
          }
        } catch (error) {
          if (error.name !== 'AbortError' && id === sequence) status.textContent = data.error;
        }
      }, 180);
    });
    show();sync();
    // Keep the original value untouched until a person makes a selection.
    fallback.hidden = true;
    target.type = 'hidden';
    interfaceNode.hidden = false;
  }
})();
