/**
 * Daily plan editor: rename, retarget, recolor, make optional, reorder, archive and add tasks.
 * Every change is saved immediately; the page reloads on close so the reactor is rebuilt.
 */
import { api } from './api.js';

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const PALETTE = ['#ff2bd6', '#29e7ff', '#a35cff', '#ff4f8b', '#ffa63d', '#3df0c2', '#5b8cff', '#c6ff3d'];
const KIND_LABEL = { count: 'лічильник', check: 'галочка', timer: 'таймер' };

export function createPlanEditor({ dialog, list, form, error, openButton, closeButton, toast }) {
  let tasks = [];
  let changed = false;
  let armed = null;

  const showError = (msg) => { error.textContent = msg || ''; };
  const targetValue = (t) => (t.kind === 'timer' ? Math.round(t.target / 60) : t.target);

  function render() {
    list.innerHTML = tasks.map((t, i) => `
      <div class="prow" data-id="${t.id}" style="--c:${esc(t.color)}">
        <div class="pmove">
          <button type="button" data-a="up" aria-label="Вище" ${i === 0 ? 'disabled' : ''}>↑</button>
          <button type="button" data-a="down" aria-label="Нижче" ${i === tasks.length - 1 ? 'disabled' : ''}>↓</button>
        </div>
        <div class="pfields">
          <input class="pname" data-f="name" value="${esc(t.name)}" maxlength="80" aria-label="Назва">
          <input class="phint" data-f="hint" value="${esc(t.hint)}" maxlength="120" placeholder="підказка" aria-label="Підказка">
          <div class="pmeta">
            <span class="pkind">${KIND_LABEL[t.kind] || t.kind}</span>
            ${t.kind === 'check' ? '' : `<label>ціль <input type="number" data-f="target" min="1" value="${targetValue(t)}"> ${t.kind === 'timer' ? 'хв' : 'шт'}</label>`}
            <label class="chk"><input type="checkbox" data-f="optional" ${t.optional ? 'checked' : ''}> опціональна</label>
            <span class="swatches">${PALETTE.map((c) => `<button type="button" class="sw ${c === t.color ? 'on' : ''}" data-a="color" data-c="${c}" style="--s:${c}" aria-label="Колір ${c}"></button>`).join('')}</span>
          </div>
        </div>
        <button type="button" class="tbtn x" data-a="archive">${armed === t.id ? 'точно?' : 'прибрати'}</button>
      </div>`).join('');
  }

  async function load() {
    tasks = await api('GET', '/api/tasks');
    render();
  }

  async function patch(id, changes) {
    showError('');
    try {
      const saved = await api('PATCH', `/api/tasks/${id}`, changes);
      tasks = tasks.map((t) => (t.id === id ? saved : t));
      changed = true;
    } catch (e) {
      showError(e.message);
    }
    render();
  }

  async function move(id, delta) {
    const i = tasks.findIndex((t) => t.id === id);
    const j = i + delta;
    if (i < 0 || j < 0 || j >= tasks.length) return;
    const ids = tasks.map((t) => t.id);
    [ids[i], ids[j]] = [ids[j], ids[i]];
    try {
      tasks = await api('PUT', '/api/tasks/order', { ids });
      changed = true;
    } catch (e) {
      showError(e.message);
    }
    render();
  }

  async function archive(id) {
    if (armed !== id) {
      armed = id;
      render();
      setTimeout(() => { if (armed === id) { armed = null; render(); } }, 2500);
      return;
    }
    armed = null;
    try {
      await api('DELETE', `/api/tasks/${id}`);
      tasks = tasks.filter((t) => t.id !== id);
      changed = true;
    } catch (e) {
      showError(e.message);
    }
    render();
  }

  list.addEventListener('change', (e) => {
    const field = e.target.dataset.f;
    const row = e.target.closest('.prow');
    if (!field || !row) return;
    const id = Number(row.dataset.id);
    const task = tasks.find((t) => t.id === id);
    let value = e.target.type === 'checkbox' ? e.target.checked : e.target.value;
    if (field === 'name' && !String(value).trim()) { render(); return; }
    if (field === 'target') {
      value = Math.round(Number(value));
      if (!(value >= 1)) { render(); return; }
      if (task.kind === 'timer') value *= 60;
    }
    patch(id, { [field]: value });
  });

  list.addEventListener('click', (e) => {
    const b = e.target.closest('[data-a]');
    const row = e.target.closest('.prow');
    if (!b || !row) return;
    const id = Number(row.dataset.id);
    if (b.dataset.a === 'up') move(id, -1);
    else if (b.dataset.a === 'down') move(id, 1);
    else if (b.dataset.a === 'archive') archive(id);
    else if (b.dataset.a === 'color') patch(id, { color: b.dataset.c });
  });

  const kind = form.querySelector('[name=kind]');
  const target = form.querySelector('[name=target]');
  const unit = form.querySelector('.unit');
  const syncKind = () => {
    target.disabled = kind.value === 'check';
    unit.textContent = kind.value === 'timer' ? 'хв' : kind.value === 'check' ? '' : 'шт';
    if (kind.value === 'timer' && Number(target.value) < 5) target.value = 60;
    if (kind.value === 'count' && Number(target.value) > 50) target.value = 2;
  };
  kind.addEventListener('change', syncKind);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    showError('');
    const name = form.querySelector('[name=name]').value.trim();
    if (!name) { showError('Вкажи назву задачі'); return; }
    let value = kind.value === 'check' ? 1 : Math.round(Number(target.value));
    if (!(value >= 1)) { showError('Ціль має бути більше нуля'); return; }
    if (kind.value === 'timer') value *= 60;
    const color = PALETTE[tasks.length % PALETTE.length];
    try {
      const task = await api('POST', '/api/tasks', {
        name, kind: kind.value, target: value, color,
        optional: form.querySelector('[name=optional]').checked,
        icon: kind.value === 'timer' ? 'code' : kind.value === 'check' ? 'phone' : 'plus',
      });
      tasks = [...tasks, task];
      changed = true;
      form.reset();
      syncKind();
      render();
      toast(`задача «${task.name}» у плані`);
    } catch (err) {
      showError(err.message);
    }
  });

  openButton.addEventListener('click', async () => {
    changed = false;
    showError('');
    try {
      await load();
      dialog.showModal();
    } catch (e) {
      toast(e.message);
    }
  });
  closeButton.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    if (changed) location.reload();
  });
  syncKind();
}
