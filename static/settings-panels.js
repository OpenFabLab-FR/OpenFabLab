/* OFL native UI marked */
/* Progressive enhancement only: one form, no duplicated/disabled inputs. */
document.addEventListener('DOMContentLoaded', () => {
  const catalogue = document.getElementById('catalogue-location');
  if (catalogue) {
    catalogue.classList.add('rental-enhanced');
    const money = new Intl.NumberFormat((document.documentElement.lang==='en'?'en-GB':'fr-FR'), {style: 'currency', currency: 'EUR'});
    catalogue.querySelectorAll('[data-rental-machine]').forEach(machine => {
      const button = machine.querySelector('.rental-toggle');
      const editor = machine.querySelector('.rental-edit-row');
      const open = value => {
        editor.classList.toggle('is-open', value);
        button.setAttribute('aria-expanded', String(value));
        button.querySelector('.rental-toggle-label').textContent = value ? __oflT_07641638("Replier ⌃") : __oflT_07641638("Modifier ⌄");
      };
      button.addEventListener('click', () => open(button.getAttribute('aria-expanded') !== 'true'));
      machine.addEventListener('invalid', () => open(true), true);
      const update = () => {
        machine.querySelector('[data-rental-name]').textContent = machine.querySelector('[name^=machine_name_]').value || __oflT_07641638("Machine sans nom");
        machine.querySelector('[data-rental-state]').textContent = machine.querySelector('[type=checkbox]').checked ? __oflT_07641638("Active") : __oflT_07641638("Inactive");
        const monthly = machine.querySelector('[name^=machine_monthly_]').valueAsNumber;
        const deposit = machine.querySelector('[name^=machine_deposit_]').valueAsNumber;
        machine.querySelector('[data-rental-amounts]').textContent = `${Number.isFinite(monthly) ? money.format(monthly) : '—'}${__oflT_07641638("/mois · caution ")}${Number.isFinite(deposit) ? money.format(deposit) : '—'}`;
      };
      machine.addEventListener('input', update); machine.addEventListener('change', update);
      update();
    });
  }
  // Links into a collapsed panel (notably #smtp) must reveal their target.
  const reveal = () => {
    const target = document.getElementById(location.hash.slice(1));
    if (target) {
      for (let parent = target; parent; parent = parent.parentElement) {
        if (parent.tagName === 'DETAILS') parent.open = true;
      }
      target.scrollIntoView({block: 'start'});
    }
  };
  if (location.hash) reveal();
  window.addEventListener('hashchange', reveal);
});
document.querySelectorAll('[data-theme-unsaved]').forEach(hint=>{
    const form=hint.closest('form');
    function update(){
        const selected=form?.querySelector('[name=home_theme]:checked')?.value;
        hint.hidden=!selected||selected===hint.dataset.activeTheme;
    }
    form?.addEventListener('change',update);
    update();
});

/* Fetch only the read-only section; never replace the settings forms. */
(() => {
  const panel = document.querySelector('[data-observations-url]');
  if (!panel) return;
  const results = panel.querySelector('[data-observations]');
  const progress = panel.querySelector('[data-progress]');
  const refresh = async () => {
    if (results.getAttribute('aria-busy') === 'true') return;
    results.setAttribute('aria-busy', 'true');
    results.replaceChildren();
    progress.textContent = panel.dataset.loading;
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch(panel.dataset.observationsUrl, {
        credentials: 'same-origin', cache: 'no-store', redirect: 'error', signal: controller.signal
      });
      if (!response.ok) throw new Error();
      const data = await response.json();
      if (typeof data.html !== 'string' || !data.html) throw new Error();
      results.innerHTML = data.html; // same-origin, escaped server template only
      progress.textContent = results.querySelector('[data-outcome]').textContent;
      results.querySelector('[data-outcome]').remove();
    } catch {
      progress.textContent = panel.dataset.unavailable;
    } finally {
      clearTimeout(timeout);
      results.removeAttribute('aria-busy');
    }
  };
  panel.querySelector('[data-refresh]').addEventListener('click', event => {
    event.preventDefault();
    refresh();
  });
  if (!results.querySelector('.installation-health-grid')) refresh();
  window.addEventListener('pageshow', event => { if (event.persisted) refresh(); });
})();
