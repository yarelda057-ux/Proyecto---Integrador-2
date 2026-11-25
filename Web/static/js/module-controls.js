
document.querySelectorAll('[data-member-search]').forEach(select => {
  const options = Array.from(select.options).filter(o => o.value)
    .map(o => ({value: o.value, text: o.text}));
  const normalize = text => text.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
  const originalId = select.id;
  const wrapper = document.createElement('div');
  wrapper.style.position = 'relative';
  const input = document.createElement('input');
  input.type = 'text';
  input.id = originalId;
  input.className = 'control';
  input.placeholder = 'Escribe DNI, nombres o apellidos';
  input.autocomplete = 'off';
  input.required = select.required;
  input.setAttribute('role', 'combobox');
  input.setAttribute('aria-autocomplete', 'list');
  input.setAttribute('aria-expanded', 'false');
  const list = document.createElement('div');
  list.id = originalId + '-results';
  list.setAttribute('role', 'listbox');
  list.setAttribute('aria-label', 'Socios encontrados');
  list.hidden = true;
  list.style.cssText = 'position:absolute;top:100%;left:0;right:0;z-index:20;background:white;border:1px solid #cbd5c5;border-radius:8px;box-shadow:0 8px 20px #0002;max-height:250px;overflow:auto;';
  input.setAttribute('aria-controls', list.id);
  const status = document.createElement('small');
  status.setAttribute('role', 'status');
  status.style.cssText = 'display:block;margin-top:5px;color:#667260;';
  select.before(wrapper);
  wrapper.append(input, list);
  wrapper.after(status);
  input.value = options.find(o => o.value === select.value)?.text || '';
  select.id = originalId + '-value';
  select.required = false;
  select.hidden = true;
  let matches = [];
  let active = -1;
  const close = () => {
    list.hidden = true;
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
    active = -1;
  };
  const choose = option => {
    input.value = option.text;
    select.value = option.value;
    input.setCustomValidity('');
    status.textContent = 'Socio seleccionado.';
    close();
  };
  const render = () => {
    const terms = normalize(input.value).split(/\s+/).filter(Boolean);
    list.replaceChildren();
    active = -1;
    input.removeAttribute('aria-activedescendant');
    if (!terms.length) {
      status.textContent = '';
      close();
      return;
    }
    const all = options.filter(o => terms.every(term => normalize(o.text).includes(term)));
    matches = all.slice(0, 30);
    status.textContent = all.length ? all.length + ' coincidencias. Selecciona un socio.' : 'No se encontraron socios.';
    if (all.length > 30) status.textContent += ' Se muestran las primeras 30; escribe más para precisar.';
    matches.forEach((option, index) => {
      const item = document.createElement('div');
      item.id = originalId + '-option-' + index;
      item.setAttribute('role', 'option');
      item.setAttribute('aria-selected', 'false');
      item.textContent = option.text;
      item.style.cssText = 'padding:12px;cursor:pointer;border-bottom:1px solid #edf0eb;font-size:13px;';
      item.addEventListener('mousedown', event => event.preventDefault());
      item.addEventListener('click', () => choose(option));
      list.append(item);
    });
    list.hidden = matches.length === 0;
    input.setAttribute('aria-expanded', String(matches.length > 0));
  };
  input.addEventListener('input', () => {
    select.value = '';
    input.setCustomValidity(input.value ? 'Selecciona un socio de las coincidencias.' : '');
    render();
  });
  input.addEventListener('focus', render);
  input.addEventListener('keydown', event => {
    if (event.key === 'Escape') { close(); return; }
    if (event.key === 'Tab') { close(); return; }
    if (event.key === 'Enter' && !list.hidden && active >= 0) {
      event.preventDefault();
      choose(matches[active]);
      return;
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    if (list.hidden) render();
    if (!matches.length || list.hidden) return;
    active = (active + (event.key === 'ArrowDown' ? 1 : -1) + matches.length) % matches.length;
    Array.from(list.children).forEach((item, index) => {
      item.setAttribute('aria-selected', String(index === active));
      item.style.background = index === active ? '#edf5d7' : 'white';
    });
    input.setAttribute('aria-activedescendant', list.children[active].id);
    list.children[active].scrollIntoView({block: 'nearest'});
  });
  document.addEventListener('click', event => { if (!wrapper.contains(event.target)) close(); });
  select.form?.addEventListener('submit', event => {
    if (!select.value) {
      input.setCustomValidity('Escribe y selecciona un socio de las coincidencias.');
      event.preventDefault();
      input.reportValidity();
    }
  });
  select.form?.addEventListener('reset', () => setTimeout(() => {
    input.value = options.find(o => o.value === select.value)?.text || '';
    input.setCustomValidity('');
    status.textContent = '';
    close();
  }, 0));
});
if (location.pathname.includes('/modulos/cronograma/') || location.pathname.includes('/modulos/reservas/')) {
  let edited = false;
  document.querySelectorAll('input, select, textarea').forEach(e => e.addEventListener('input', () => edited = true));
  setTimeout(() => { if (!edited && !location.search.includes('editar')) location.reload(); }, 60000);
}

const summary = document.getElementById('purchase-summary');
if (summary) {
  const rates = JSON.parse(document.getElementById('plan-prices').textContent);
  const plan = document.getElementById('id_plan');
  const months = document.getElementById('id_months');
  const start = document.getElementById('id_start_date');
  const end = document.getElementById('id_end_date');
  const update = () => {
    const count = Number(months.value);
    if (!Number.isInteger(count) || count < 1 || count > 120 || !start.value) {
      summary.textContent = 'Ingresa una cantidad entera entre 1 y 120 meses.';
      return;
    }
    const [year, month, day] = start.value.split('-').map(Number);
    const target = new Date(Date.UTC(year, month - 1 + count, 1));
    const lastDay = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth()+1, 0)).getUTCDate();
    target.setUTCDate(Math.min(day, lastDay));
    end.value = target.toISOString().slice(0,10);
    const rate = rates[plan.value];
    if (rate == null) {
      summary.textContent = 'Selecciona un plan con costo mensual configurado.';
      return;
    }
    const cents = Math.round(Number(rate) * 100);
    summary.textContent = 'Costo mensual: ' + (cents/100).toFixed(2) + ' × ' + count + ' meses = Total: ' + (cents*count/100).toFixed(2);
  };
  plan.addEventListener('change', update);
  months.addEventListener('input', update);
  update();
}
const amountsNode = document.getElementById('membership-amounts');
const membership = document.getElementById('id_membership');
const amountInput = document.getElementById('id_amount');
if (amountsNode && membership && amountInput) {
  const amounts = JSON.parse(amountsNode.textContent);
  const updateAmount = () => { amountInput.value = amounts[membership.value] ?? ''; };
  membership.addEventListener('change', updateAmount);
  updateAmount();
}



const rejection = document.getElementById('id_rejection_reason');
const paymentState = document.getElementById('id_status');
if (rejection && paymentState) {
  const updateRejection = () => {
    const rejected = paymentState.value === 'rejected';
    rejection.closest('.field').hidden = !rejected;
    rejection.required = rejected;
    if (!rejected) rejection.value = '';
  };
  paymentState.addEventListener('change', updateRejection);
  updateRejection();
}
