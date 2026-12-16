(() => {
  const form = document.querySelector('.ofl-annual-form');
  const year = document.getElementById('report-year');
  if (!form || !year) return;
  const initial = year.value;
  const snapshot = () => new URLSearchParams(new FormData(form)).toString();
  const saved = snapshot();
  let submitting = false;
  form.addEventListener('submit', () => { submitting = true; });
  window.addEventListener('pageshow', () => { submitting = false; year.value = initial; });
  window.addEventListener('beforeunload', event => {
    if (!submitting && snapshot() !== saved) {
      event.preventDefault();
      event.returnValue = '';
    }
  });
  year.addEventListener('change', () => {
    const target = year.selectedOptions[0].dataset.url;
    year.value = initial;
    window.location.assign(target);
  });
})();
