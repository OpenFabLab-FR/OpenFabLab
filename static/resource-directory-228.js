(() => {
  const filters = document.querySelector('[data-resource-directory-controls]');
  const list = document.querySelector('[data-resource-directory]');
  if (!filters || !list) return;
  const normalized = value => String(value).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().trim();
  const cards = [...list.querySelectorAll('[data-resource-name]')].map(card => ({
    card, name:normalized(card.dataset.resourceName), category:card.dataset.resourceCategory, state:card.dataset.resourceState,
  }));
  const name = filters.querySelector('[data-resource-filter="name"]');
  const category = filters.querySelector('[data-resource-filter="category"]');
  const status = filters.querySelector('[data-resource-filter="status"]');
  function filter() {
    let visible = 0;
    for (const item of cards) {
      const state = item.state === 'available' || item.state === 'maintenance' ? item.state : 'other';
      item.card.hidden = !(item.name.includes(normalized(name.value)) &&
                           (!category.value || item.category === category.value) &&
                           (!status.value || state === status.value));
      if (!item.card.hidden) visible++;
    }
    document.querySelector('[data-resource-filter-empty]').hidden = visible > 0 || !cards.length;
  }
  const viewButtons = [...filters.querySelectorAll('[data-resource-view]')];
  const key = 'ofl:resource-view:'+location.pathname;
  function view(value) {
    list.dataset.view = value === 'list' ? 'list' : 'cards';
    for (const control of viewButtons) control.setAttribute('aria-pressed',String(control.dataset.resourceView === list.dataset.view));
  }
  try { view(localStorage.getItem(key)); } catch (_) { view('cards'); }
  for (const control of viewButtons) control.addEventListener('click',() => {
    view(control.dataset.resourceView);
    try { localStorage.setItem(key,list.dataset.view); } catch (_) {}
  });
  for (const control of [name,category,status]) control.addEventListener('input',filter);
  filters.querySelectorAll('[data-resource-client-controls]').forEach(control => { control.hidden = false; });
  const reveal = () => {
    if (location.hash === '#resource-add') document.querySelector('#resource-add details')?.setAttribute('open','');
  };
  window.addEventListener('hashchange',reveal);
  reveal();
})();
