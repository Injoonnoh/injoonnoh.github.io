(() => {
  const root = document.documentElement;
  const menu = document.querySelector('.menu');
  const nav = document.getElementById('navigation');
  const theme = document.getElementById('theme');
  const bar = document.querySelector('.bar');
  const links = [...nav.querySelectorAll('a[href^="#"]')];
  const sections = links.map(a => document.getElementById(a.hash.slice(1)));
  const mobile = window.matchMedia('(max-width: 675px)');

  function themeLabel() {
    const label = root.dataset.theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode';
    theme.setAttribute('aria-label', label);
    theme.title = label;
  }
  themeLabel();
  theme.addEventListener('click', () => {
    root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('ijn-color', root.dataset.theme); } catch {}
    themeLabel();
  });

  function setMenu(open) {
    menu.setAttribute('aria-expanded', String(open));
    menu.setAttribute('aria-label', open ? 'Close menu' : 'Open menu');
    nav.classList.toggle('open', open);
    if (open) links[0].focus({ preventScroll:true });
  }
  menu.addEventListener('click', () => setMenu(!nav.classList.contains('open')));
  nav.addEventListener('click', event => {
    if (event.target.closest('a')) setMenu(false);
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && nav.classList.contains('open')) {
      setMenu(false);
      menu.focus();
    }
  });
  document.addEventListener('click', event => {
    if (!event.target.closest('nav')) setMenu(false);
  });
  document.addEventListener('focusin', event => {
    if (!event.target.closest('nav')) setMenu(false);
  });
  mobile.addEventListener('change', () => setMenu(false));

  document.querySelectorAll('.fold').forEach(button => {
    const text = document.getElementById(button.getAttribute('aria-controls'));
    button.addEventListener('click', () => {
      const expand = text.hidden;
      text.hidden = !expand;
      button.setAttribute('aria-expanded', String(expand));
    });
  });

  let previous = -1;
  function findSection() {
    let current = 0;
    const threshold = bar.offsetHeight + Math.min(120, innerHeight * .15);
    sections.forEach((section, i) => {
      if (section.getBoundingClientRect().top <= threshold) current = i;
    });
    if (Math.ceil(scrollY + innerHeight) >= root.scrollHeight - 3) current = links.length - 1;
    if (current === previous) return;
    links.forEach((link, i) => {
      if (i === current) link.setAttribute('aria-current','location');
      else link.removeAttribute('aria-current');
    });
    previous = current;
  }
  document.querySelector('.tools').hidden = false;
  root.classList.add('js');
  window.addEventListener('scroll', findSection, { passive:true });
  window.addEventListener('resize', findSection);
  window.addEventListener('load', findSection);
  findSection();
})();
