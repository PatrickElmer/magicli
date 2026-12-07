document.querySelector('nav button').addEventListener('click', () => {
  const root = document.documentElement;
  const dark = root.dataset.theme ? root.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
  root.dataset.theme = dark ? 'light' : 'dark';
});

for (const list of document.querySelectorAll('[role="tablist"]')) {
  const tabs = Array.from(list.querySelectorAll('[role="tab"]'));
  const select = (tab) => {
    for (const t of tabs) {
      const selected = t === tab;
      t.setAttribute('aria-selected', selected);
      t.tabIndex = selected ? 0 : -1;
      document.getElementById(t.getAttribute('aria-controls')).hidden = !selected;
    }
  };
  list.addEventListener('click', (e) => {
    const tab = e.target.closest('[role="tab"]');
    if (tab) select(tab);
  });
  list.addEventListener('keydown', (e) => {
    const i = tabs.indexOf(document.activeElement);
    const target = { ArrowLeft: i - 1, ArrowRight: i + 1, Home: 0, End: tabs.length - 1 }[e.key];
    if (i < 0 || target === undefined) return;
    e.preventDefault();
    const next = tabs[(target + tabs.length) % tabs.length];
    select(next);
    next.focus();
  });
}

const copyStatus = document.querySelector('#start [role="status"]');
document.querySelector('#start button').addEventListener('click', (e) => {
  const button = e.currentTarget;
  // strip # comments: interactive zsh does not treat them as comments
  const commands = button.previousElementSibling.textContent.replace(/\s+#.*$/gm, '');
  navigator.clipboard?.writeText(commands).then(() => {
    button.textContent = 'Copied ✓';
    copyStatus.textContent = 'Commands copied to clipboard';
    setTimeout(() => { button.textContent = 'Copy'; copyStatus.textContent = ''; }, 1600);
  });
});

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && document.activeElement.matches('[aria-describedby]')) document.activeElement.blur();
});
