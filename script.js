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

for (const button of document.querySelectorAll('figure div[role="tabpanel"] button')) {
  button.addEventListener('click', () => {
    const status = button.nextElementSibling;
    // copies only the <kbd> commands, without the # comments
    const commands = Array.from(button.previousElementSibling.querySelectorAll('kbd'), (kbd) => kbd.textContent).join(' && ');
    navigator.clipboard?.writeText(commands).then(() => {
      button.textContent = 'Copied ✓';
      status.textContent = 'Commands copied to clipboard';
      setTimeout(() => { button.textContent = 'Copy'; status.textContent = ''; }, 1600);
    });
  });
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && document.activeElement.matches('[aria-describedby]')) document.activeElement.blur();
});
