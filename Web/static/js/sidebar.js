(() => {
  const sidebar = document.getElementById('app-sidebar');
  const toggle = document.querySelector('[data-sidebar-toggle]');
  if (!sidebar || !toggle) return;

  const setOpen = (open) => {
    sidebar.classList.toggle('open', open);
    document.body.classList.toggle('sidebar-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Cerrar menú' : 'Abrir menú');
    if (open) sidebar.querySelector('[data-sidebar-close]')?.focus();
    else if (document.activeElement?.matches('[data-sidebar-close]')) toggle.focus();
  };

  toggle.addEventListener('click', () => setOpen(!sidebar.classList.contains('open')));
  document.querySelectorAll('[data-sidebar-close]').forEach((button) => {
    button.addEventListener('click', () => setOpen(false));
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && sidebar.classList.contains('open')) setOpen(false);
  });
  window.matchMedia('(min-width: 701px)').addEventListener('change', (event) => {
    if (event.matches) setOpen(false);
  });
})();
