'use strict';

document.querySelectorAll('[data-profile-list]').forEach(list => {
  const rows = list.querySelector('[data-profile-rows]');
  const add = list.querySelector('[data-profile-add]');
  const refresh = () => {
    const items = Array.from(rows.children);
    add.disabled = items.length >= Number(list.dataset.limit);
    items.forEach((row, index) => {
      row.querySelector('[data-profile-move="-1"]').disabled = index === 0;
      row.querySelector('[data-profile-move="1"]').disabled = index === items.length - 1;
    });
  };
  add.addEventListener('click', () => {
    if (add.disabled) return;
    rows.append(list.querySelector('template').content.cloneNode(true));
    rows.lastElementChild.querySelector('input,select').focus();
    refresh();
  });
  rows.addEventListener('click', event => {
    const toggle = event.target.closest('[data-profile-remove],[data-profile-move]');
    if (!toggle) return;
    const row = toggle.closest('[data-resource-profile-row]');
    const next = row.nextElementSibling;
    const previous = row.previousElementSibling;
    if (toggle.hasAttribute('data-profile-remove')) {
      row.remove();
      refresh();
      (next?.querySelector('input,select') || previous?.querySelector('input,select') || add).focus();
    } else {
      if (toggle.dataset.profileMove === '-1' && previous) rows.insertBefore(row, previous);
      if (toggle.dataset.profileMove === '1' && next) rows.insertBefore(next, row);
      refresh();
      (toggle.disabled ? row.querySelector('input,select') : toggle).focus();
    }
  });
  refresh();
});
