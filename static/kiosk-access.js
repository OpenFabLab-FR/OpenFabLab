(() => {
  const menu = document.querySelector('.kiosk-account');
  if (menu) {
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape' && menu.open) {
        menu.open = false;
        menu.querySelector('summary').focus();
      }
    });
    for (const event of ['click', 'focusin']) {
      document.addEventListener(event, e => { if (!menu.contains(e.target)) menu.open = false; });
    }
  }
  const card = document.querySelector('.badge-recovery');
  if (!card) return;
  const email = card.querySelector('#recovery-email');
  const clear = () => { if (email) email.value = ''; };
  let timer;
  function refresh() {
    clearTimeout(timer);
    timer = setTimeout(() => { clear(); location.replace(card.dataset.home); }, email ? 90000 : 30000);
  }
  window.addEventListener('pagehide', clear);
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) clear(); });
  for (const event of ['input', 'keydown', 'pointerdown']) document.addEventListener(event, refresh);
  card.querySelector('form')?.addEventListener('formdata', clear);
  refresh();
})();
