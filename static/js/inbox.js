/**
 * Inbox: todos without a day. Capture fast, sort later: give each one a day
 * (today, tomorrow or a picked date) and a block (work or personal), or finish it right away.
 * Each one can carry an energy level, a time estimate and a tag; they stay with it on its day.
 * The list is collapsed by default; the capture field is always visible.
 */
import { api } from './api.js';
import { ENERGY, MINUTES, esc, fmtMinutes, metaBadges } from './todo-meta.js';

const CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
const OTHER = { work: 'personal', personal: 'work' };
const TAG = { work: 'роб', personal: 'ос' };
const NAME = { work: 'робоча', personal: 'особиста' };
const OPEN_KEY = 'pult-inbox-open';

function nextDay(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  const t = new Date(y, m - 1, d + 1);
  return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, '0')}-${String(t.getDate()).padStart(2, '0')}`;
}

export function createInbox({ root, toast, today, onScheduled }) {
  const head = root.querySelector('.inbox-h');
  const count = head.querySelector('[data-count]');
  const list = root.querySelector('.todo-list');
  const form = root.querySelector('.todo-add');
  const input = form.querySelector('input');
  let items = [];
  let editing = null;
  let opened = null;
  let expanded = localStorage.getItem(OPEN_KEY) === '1';
  let tags = [];
  const tagList = document.createElement('datalist');
  tagList.id = 'todoTags';
  root.append(tagList);

  function details(t) {
    const levels = Object.entries(ENERGY).map(([n, label]) => `<button class="tbtn en-pick" type="button" data-a="energy" data-v="${n}" data-id="${t.id}" data-e="${n}" aria-pressed="${t.energy === Number(n)}">${label}</button>`).join('');
    const times = ['<option value="0">—</option>', ...MINUTES.map((m) => `<option value="${m}" ${t.minutes === m ? 'selected' : ''}>${fmtMinutes(m)}</option>`)].join('');
    return '<div class="todo-details">'
      + `<div class="det"><span class="det-l">енергія</span><div class="en-row">${levels}</div></div>`
      + `<label class="det"><span class="det-l">час</span><select class="det-in" data-f="minutes" data-id="${t.id}">${times}</select></label>`
      + `<label class="det"><span class="det-l">тег</span><input class="det-in" data-f="tag" data-id="${t.id}" value="${esc(t.tag || '')}" maxlength="32" list="todoTags" placeholder="напр. дім, клієнт" enterkeyhint="done"></label>`
      + '</div>';
  }

  function refreshTags() {
    tagList.innerHTML = tags.map((x) => `<option value="${esc(x)}"></option>`).join('');
  }

  function render() {
    count.textContent = items.length ? String(items.length) : '';
    root.classList.toggle('has-items', items.length > 0);
    head.setAttribute('aria-expanded', String(expanded));
    list.hidden = !expanded;
    if (!expanded) return;
    if (!items.length) {
      list.innerHTML = '<p class="todo-empty">Inbox порожній. Усе розібрано.</p>';
      return;
    }
    const min = today();
    list.innerHTML = items.map((t) => {
      const cat = t.category || 'personal';
      const title = editing === t.id
        ? `<input class="todo-edit" data-id="${t.id}" value="${esc(t.title)}" maxlength="200" aria-label="Текст справи">`
        : `<span class="todo-title" data-a="edit" data-id="${t.id}">${esc(t.title)}</span>`;
      const open = opened === t.id;
      return `<div class="todo ${open ? 'open' : ''}">`
        + `<button class="tick" type="button" role="checkbox" aria-checked="false" data-a="tick" data-id="${t.id}" aria-label="${esc(t.title)}">${CHECK}</button>`
        + `<div class="todo-body">${title}${metaBadges(t)}<span class="cat-tag" data-cat="${cat}">${TAG[cat]}</span></div>`
        + `<button class="tbtn more" type="button" data-a="more" data-id="${t.id}" aria-expanded="${open}" aria-label="Розібрати справу">⋯</button>`
        + '<div class="todo-acts">'
        + `<button class="tbtn go" type="button" data-a="today" data-id="${t.id}">сьогодні</button>`
        + `<button class="tbtn go" type="button" data-a="tomorrow" data-id="${t.id}">завтра</button>`
        + `<label class="tbtn pick" title="Вибрати дату">дата…<input type="date" min="${min}" data-id="${t.id}" aria-label="Запланувати на дату"></label>`
        + `<button class="tbtn" type="button" data-a="move" data-id="${t.id}" title="Змінити блок">⇄ ${NAME[OTHER[cat]]}</button>`
        + `<button class="tbtn x" type="button" data-a="del" data-id="${t.id}" aria-label="Видалити">✕</button>`
        + `</div>${open ? details(t) : ''}</div>`;
    }).join('');
    const field = list.querySelector('.todo-edit');
    if (field) { field.focus(); field.setSelectionRange(field.value.length, field.value.length); }
  }

  async function load() {
    try {
      [items, tags] = await Promise.all([api('GET', '/api/todos/inbox'), api('GET', '/api/todos/tags')]);
      refreshTags();
    } catch (e) {
      toast(e.message);
    }
    render();
  }

  /** Optimistically drop the item, run the request, put it back on failure. */
  async function takeOut(id, request, done) {
    const before = items;
    items = items.filter((t) => t.id !== id);
    if (opened === id) opened = null;
    render();
    try {
      const saved = await request();
      if (done) done(saved);
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  function schedule(id, day) {
    const label = day === today() ? 'на сьогодні' : day === nextDay(today()) ? 'на завтра' : `на ${day.slice(8)}.${day.slice(5, 7)}`;
    takeOut(id, () => api('POST', `/api/todos/${id}/schedule`, { day }), (saved) => {
      toast(`заплановано ${label}`);
      onScheduled(saved);
    });
  }

  async function patch(id, changes) {
    const before = items;
    items = items.map((t) => (t.id === id ? { ...t, ...changes } : t));
    render();
    try {
      const saved = await api('PATCH', `/api/todos/${id}`, changes);
      items = items.map((t) => (t.id === id ? saved : t));
      if (saved.tag && !tags.includes(saved.tag)) { tags = [...tags, saved.tag]; refreshTags(); }
      render();
    } catch (e) {
      items = before;
      render();
      toast(e.message);
    }
  }

  let armedDelete = null;
  function remove(id, button) {
    if (armedDelete !== id) {
      armedDelete = id;
      button.textContent = 'точно?';
      setTimeout(() => { if (armedDelete === id) { armedDelete = null; render(); } }, 2500);
      return;
    }
    armedDelete = null;
    takeOut(id, () => api('DELETE', `/api/todos/${id}`));
  }

  function finishEdit(field, save) {
    const id = Number(field.dataset.id);
    const title = field.value.trim();
    editing = null;
    const t = items.find((x) => x.id === id);
    if (save && t && title && title !== t.title) patch(id, { title });
    else render();
  }

  head.addEventListener('click', () => {
    expanded = !expanded;
    localStorage.setItem(OPEN_KEY, expanded ? '1' : '0');
    render();
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const title = input.value.trim();
    if (!title) return;
    input.disabled = true;
    try {
      items = [...items, await api('POST', '/api/todos', { title, inbox: true })];
      input.value = '';
      if (!expanded) toast('додано в Inbox');
      render();
    } catch (err) {
      toast(err.message);
    } finally {
      input.disabled = false;
      input.focus();
    }
  });

  list.addEventListener('click', (e) => {
    const b = e.target.closest('[data-a]');
    if (!b) return;
    const id = Number(b.dataset.id);
    const t = items.find((x) => x.id === id);
    if (!t) return;
    const a = b.dataset.a;
    if (a === 'tick') {
      takeOut(id, () => api('PATCH', `/api/todos/${id}`, { done: true }), (saved) => {
        toast('зроблено, записано в сьогодні');
        onScheduled(saved);
      });
    } else if (a === 'today') schedule(id, today());
    else if (a === 'tomorrow') schedule(id, nextDay(today()));
    else if (a === 'move') patch(id, { category: OTHER[t.category || 'personal'] });
    else if (a === 'energy') {
      const level = Number(b.dataset.v);
      patch(id, { energy: t.energy === level ? 0 : level });
    }
    else if (a === 'del') remove(id, b);
    else if (a === 'more') { opened = opened === id ? null : id; render(); }
    else if (a === 'edit') { editing = id; render(); }
  });
  function saveDetail(field) {
    const id = Number(field.dataset.id);
    const t = items.find((x) => x.id === id);
    if (!t) return;
    if (field.dataset.f === 'minutes') {
      const minutes = Number(field.value);
      if (minutes !== (t.minutes || 0)) patch(id, { minutes });
    } else if (field.dataset.f === 'tag') {
      const tag = field.value.trim().replace(/^#+/, '');
      if (tag !== (t.tag || '')) patch(id, { tag });
    }
  }

  list.addEventListener('change', (e) => {
    if (e.target.type === 'date' && e.target.value) schedule(Number(e.target.dataset.id), e.target.value);
    else if (e.target.dataset.f) saveDetail(e.target);
  });
  list.addEventListener('keydown', (e) => {
    if (e.target.dataset.f === 'tag' && e.key === 'Enter') { e.preventDefault(); e.target.blur(); return; }
    if (!e.target.classList.contains('todo-edit')) return;
    if (e.key === 'Enter') finishEdit(e.target, true);
    if (e.key === 'Escape') finishEdit(e.target, false);
  });
  list.addEventListener('focusout', (e) => {
    if (e.target.classList.contains('todo-edit')) finishEdit(e.target, true);
  });

  return {
    load,
    /** A todo from a day was sent back here. */
    received(todo) {
      items = [...items.filter((t) => t.id !== todo.id), todo];
      render();
    },
  };
}
