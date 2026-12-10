/**
 * One-off todos for the selected day, split into two blocks: work and personal.
 * Add, tick off, edit, move between blocks, postpone to tomorrow, send back to the Inbox, delete.
 * Unfinished todos from earlier days are moved to today by the server when today is listed.
 */
import { api } from './api.js';

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const short = (iso) => { const [, m, d] = iso.split('-'); return `${d}.${m}`; };

const CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';

const OTHER = { work: 'personal', personal: 'work' };
const LABEL = { work: 'Робочі', personal: 'Особисті' };

export function createTodos({ root, counter, note, toast, today, onToInbox }) {
  const groups = [...root.querySelectorAll('.todo-group')].map((el) => ({
    el,
    cat: el.dataset.cat,
    list: el.querySelector('.todo-list'),
    form: el.querySelector('.todo-add'),
    input: el.querySelector('.todo-add input'),
    count: el.querySelector('[data-count]'),
  }));
  let day = today();
  let items = [];
  let loading = 0;
  let editing = null;
  let carriedShown = false;
  let opened = null; // todo whose actions are expanded (phones: actions hide behind ⋯)

  const editable = () => day >= today();

  const tally = (list) => (list.length ? `${list.filter((t) => t.done).length}/${list.length}` : '');

  function render() {
    counter.textContent = tally(items);
    note.hidden = editable() || items.length > 0;
    groups.forEach((g) => renderGroup(g, items.filter((t) => (t.category || 'personal') === g.cat)));
    const field = root.querySelector('.todo-edit');
    if (field) { field.focus(); field.setSelectionRange(field.value.length, field.value.length); }
  }

  function renderGroup(g, own) {
    g.count.textContent = tally(own);
    g.form.hidden = !editable();
    g.el.hidden = !editable() && !own.length;
    if (!own.length) {
      g.list.innerHTML = editable() ? '<p class="todo-empty">Поки порожньо.</p>' : '';
      return;
    }
    g.list.innerHTML = own.map((t) => {
      const carried = t.carry_count > 0
        ? `<span class="carried" title="Вперше заплановано на ${short(t.original_day)}">↻<span class="cx"> ${t.carry_count > 1 ? `×${t.carry_count} · ` : ''}з ${short(t.original_day)}</span></span>`
        : '';
      const title = editing === t.id
        ? `<input class="todo-edit" data-id="${t.id}" value="${esc(t.title)}" maxlength="200" aria-label="Текст справи">`
        : `<span class="todo-title" data-a="edit" data-id="${t.id}">${esc(t.title)}</span>`;
      const later = !t.done && editable()
        ? `<button class="tbtn" type="button" data-a="later" data-id="${t.id}" title="Перенести на завтра">на завтра →</button>`
        : '';
      const other = OTHER[g.cat];
      const move = editable()
        ? `<button class="tbtn" type="button" data-a="move" data-id="${t.id}" title="Перенести в «${LABEL[other]}»">⇄ ${LABEL[other].toLowerCase()}</button>`
        : '';
      const back = !t.done && editable()
        ? `<button class="tbtn" type="button" data-a="inbox" data-id="${t.id}" title="Повернути в Inbox, щоб розібрати пізніше">→ inbox</button>`
        : '';
      const open = opened === t.id;
      return `<div class="todo ${t.done ? 'done' : ''} ${open ? 'open' : ''}">`
        + `<button class="tick" type="button" role="checkbox" aria-checked="${t.done}" data-a="tick" data-id="${t.id}" aria-label="${esc(t.title)}">${CHECK}</button>`
        + `<div class="todo-body">${title}${carried}</div>`
        + `<button class="tbtn more" type="button" data-a="more" data-id="${t.id}" aria-expanded="${open}" aria-label="Дії зі справою">⋯</button>`
        + `<div class="todo-acts">${later}${back}${move}`
        + `<button class="tbtn x" type="button" data-a="del" data-id="${t.id}" aria-label="Видалити">✕</button></div></div>`;
    }).join('');
  }

  async function load(nextDay) {
    day = nextDay;
    const ticket = ++loading;
    try {
      const data = await api('GET', `/api/todos?day=${day}`);
      if (ticket !== loading) return;
      items = data;
      const moved = day === today() ? items.filter((t) => !t.done && t.original_day < day).length : 0;
      if (moved && !carriedShown) {
        carriedShown = true;
        toast(`з минулих днів перенесено справ: ${moved}`);
      }
    } catch (e) {
      if (ticket === loading) { items = []; toast(e.message); }
    }
    render();
  }

  async function add(title, category) {
    const t = await api('POST', '/api/todos', { title, day, category });
    items = [...items.filter((x) => !x.done), t, ...items.filter((x) => x.done)];
    render();
  }

  async function patch(id, changes) {
    const before = items.map((t) => ({ ...t }));
    items = items.map((t) => (t.id === id ? { ...t, ...changes } : t));
    render();
    try {
      const saved = await api('PATCH', `/api/todos/${id}`, changes);
      items = items.map((t) => (t.id === id ? saved : t));
      items.sort((a, b) => Number(a.done) - Number(b.done));
      render();
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  async function postpone(id) {
    const before = items;
    items = items.filter((t) => t.id !== id);
    render();
    try {
      await api('POST', `/api/todos/${id}/postpone`);
      toast('перенесено на завтра');
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  async function toInbox(id) {
    const before = items;
    items = items.filter((t) => t.id !== id);
    if (opened === id) opened = null;
    render();
    try {
      const saved = await api('POST', `/api/todos/${id}/schedule`, { day: null });
      toast('повернуто в Inbox');
      onToInbox(saved);
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  let armedDelete = null;
  async function remove(id, button) {
    if (armedDelete !== id) {
      armedDelete = id;
      button.textContent = 'точно?';
      setTimeout(() => { if (armedDelete === id) { armedDelete = null; render(); } }, 2500);
      return;
    }
    armedDelete = null;
    const before = items;
    items = items.filter((t) => t.id !== id);
    render();
    try {
      await api('DELETE', `/api/todos/${id}`);
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  function finishEdit(field, save) {
    const id = Number(field.dataset.id);
    const title = field.value.trim();
    editing = null;
    const t = items.find((x) => x.id === id);
    if (save && t && title && title !== t.title) patch(id, { title });
    else render();
  }

  groups.forEach(({ form, input, cat }) => {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const title = input.value.trim();
      if (!title) return;
      input.disabled = true;
      try {
        await add(title, cat);
        input.value = '';
      } catch (err) {
        toast(err.message);
      } finally {
        input.disabled = false;
        input.focus();
      }
    });
  });

  root.addEventListener('click', (e) => {
    const b = e.target.closest('[data-a]');
    if (!b) return;
    const id = Number(b.dataset.id);
    const t = items.find((x) => x.id === id);
    if (!t) return;
    if (b.dataset.a === 'tick') patch(id, { done: !t.done });
    else if (b.dataset.a === 'later') postpone(id);
    else if (b.dataset.a === 'inbox') toInbox(id);
    else if (b.dataset.a === 'move') patch(id, { category: OTHER[t.category || 'personal'] });
    else if (b.dataset.a === 'del') remove(id, b);
    else if (b.dataset.a === 'more') { opened = opened === id ? null : id; render(); }
    else if (b.dataset.a === 'edit' && !t.done) { editing = id; render(); }
  });
  root.addEventListener('keydown', (e) => {
    if (!e.target.classList.contains('todo-edit')) return;
    if (e.key === 'Enter') finishEdit(e.target, true);
    if (e.key === 'Escape') finishEdit(e.target, false);
  });
  root.addEventListener('focusout', (e) => {
    if (e.target.classList.contains('todo-edit')) finishEdit(e.target, true);
  });

  return {
    load,
    reloadIfToday() { if (day === today()) load(day); },
    /** A todo got a day elsewhere (from the Inbox): show it if that day is open. */
    scheduled(todo) { if (todo.day === day) load(day); },
  };
}
