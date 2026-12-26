// Private, in-memory draft only. No transport, persistence or combined address list.
(() => {
    const draft = document.querySelector('[data-notice]');
    if (!draft) return;
    const mode = draft.querySelector('#notice-mode');
    const date = draft.querySelector('#notice-date');
    const body = draft.querySelector('#notice-body');
    const feedback = draft.querySelector('#notice-feedback');
    const copyBody = draft.querySelector('[data-copy="notice-body"]');
    let paragraph = '';
    let previousMode = mode.value;
    let previousDate = date.value;

    function updateReport() {
        // Never silently duplicate or overwrite a paragraph edited by hand.
        if (paragraph && !body.value.includes(paragraph) && !window.confirm(draft.dataset.edited)) {
            mode.value = previousMode;
            date.value = previousDate;
            return;
        }
        previousMode = mode.value;
        previousDate = date.value;
        const dated = mode.value === 'date';
        date.closest('label').hidden = !dated;
        date.required = dated;
        copyBody.disabled = dated && !date.validity.valid;
        let text = body.value;
        if (paragraph) text = text.replace(paragraph, '');
        const message = mode.selectedOptions[0].dataset.text;
        paragraph = '';
        if (message && !copyBody.disabled) {
            // Wall time at the FabLab, not a conversion to the browser's time zone.
            const local = dated ? new Intl.DateTimeFormat(document.documentElement.lang || 'fr',
                { dateStyle: 'long', timeStyle: 'short', timeZone: 'UTC' }).format(date.valueAsNumber) : '';
            paragraph = '\n\n' + message.replace('{0}', local) + ' ' + body.dataset.noTransfer;
            const closing = text.lastIndexOf('\n\n');
            const at = closing > 0 ? closing : text.length;
            text = text.slice(0, at) + paragraph + text.slice(at);
        }
        body.value = text;
    }
    mode.addEventListener('change', updateReport);
    date.addEventListener('input', updateReport);
    if (mode.value !== 'none') updateReport();

    for (const button of draft.querySelectorAll('[data-copy]')) {
        const field = document.getElementById(button.dataset.copy);
        const label = button.textContent;
        let timer;
        button.addEventListener('click', async () => {
            feedback.textContent = '';
            try {
                await navigator.clipboard.writeText(field.value ?? field.textContent);
                button.textContent = feedback.textContent = feedback.dataset.copied;
                clearTimeout(timer);
                timer = setTimeout(() => { button.textContent = label; }, 1800);
            } catch {
                if (field.select) field.select();
                else window.getSelection().selectAllChildren(field);
                feedback.textContent = feedback.dataset.manual;
            }
        });
    }
})();
