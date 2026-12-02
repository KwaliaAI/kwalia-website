'use strict';

// The text stays readable and selectable when scripting or clipboard access fails.
document.querySelectorAll('[data-copy]').forEach((button) => {
  const code = document.getElementById(button.dataset.copy);
  if (!code || !navigator.clipboard?.writeText) return;
  button.hidden = false;
  button.addEventListener('click', async () => {
    const status = document.getElementById('copy-status');
    try {
      await navigator.clipboard.writeText(code.textContent.replace(/\n$/, ''));
      button.textContent = 'Copied';
      status.textContent = 'Text copied. Paste it into your chat and fill in the gaps.';
      setTimeout(() => { button.textContent = 'Copy text'; }, 2000);
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(code);
      selection.removeAllRanges();
      selection.addRange(range);
      button.textContent = 'Text selected';
      status.textContent = 'Copy was blocked. The text is selected; use your device’s Copy command.';
    }
  });
});
