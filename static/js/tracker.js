import { api, ROOT } from './api.js';
import { createReactor } from './reactor.js';
import { createTodos } from './todos.js';
import { createInbox } from './inbox.js';
import { createPlanEditor } from './plan.js';
import { chime, isMuted, setMuted, tick } from './sound.js';
import { setShowPlay, showPlay } from './settings.js';

const ICONS = {
  plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="4"/><path d="M12 8v8M8 12h8"/></svg>',
  scan: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5M8.5 12.5l1.5-2 1.5 1.5 2-3"/></svg>',
  cart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 4h2l2.4 11h10.2L20 8H6.3"/><circle cx="9" cy="19" r="1.4"/><circle cx="17" cy="19" r="1.4"/></svg>',
  up: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 15V4M7 9l5-5 5 5M4 15v4a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-4"/></svg>',
  code: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/></svg>',
  phone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 5a1 1 0 0 1 1-1z"/></svg>',
  msg: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 5h16v11H9l-5 4z"/><path d="M15 2.5l4 4M19 2.5l-4 4" stroke-width="1.6"/></svg>',
  dot: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="6"/></svg>',
};
const UI = {
  soundOn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"/></svg>',
  soundOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9l5 6M22 9l-5 6"/></svg>',
  check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>',
  play: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M8 5v14l11-7z"/></svg>',
  pause: '<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>',
};

/* ---------- helpers ---------- */
const $ = (id) => document.getElementById(id);
const pad = (n) => String(n).padStart(2, '0');
const key = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fromKey = (k) => { const [y, m, d] = k.split('-').map(Number); return new Date(y, m - 1, d); };
const shift = (k, n) => { const d = fromKey(k); d.setDate(d.getDate() + n); return key(d); };
const TODAY = () => key(new Date());
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const COLOR_RE = /^#[0-9a-f]{6}$/i;
const fmtT = (s) => {
  s = Math.floor(s);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60);
  return h ? `${h}:${pad(m)}:${pad(s % 60)}` : `${pad(m)}:${pad(s % 60)}`;
};
const fmtH = (s) => { const m = Math.round(s / 60); return m >= 60 ? `${Math.floor(m / 60)}г ${pad(m % 60)}хв` : `${m}хв`; };
const dayLabel = (k, opts) => fromKey(k).toLocaleDateString('uk-UA', opts);

/* ---------- state ---------- */
let T = [];          // tasks from the server
let REQ = [];        // required (non-optional) tasks
let S = {};          // { 'YYYY-MM-DD': { taskKey: value } }
let cur = TODAY();
let TM = {};         // { 'YYYY-MM-DD': { taskKey: seconds } } time tracked with play buttons
let run = null;      // the one running timer: { k, id, t0, notified }
let reactor = null;
let hover = -1;
let todos = null;
let inbox = null;
let todosDay = null;
const boxUndo = new Map(); // 'day|taskKey' -> value before the checkbox was ticked

const val = (k, id) => Math.max(0, Number(S[k]?.[id]) || 0);
const frac = (t, v) => Math.min(v / t.target, 1);
const tsec = (k, id) => Math.max(0, Number(TM[k]?.[id]) || 0);
const runDelta = (k, t) => (run && run.k === k && run.id === t.id ? (Date.now() - run.t0) / 1000 : 0);
const live = (k, t) => val(k, t.id) + runDelta(k, t);
// time spent on a task: timer tasks keep it in their value, the others in TM
const spent = (k, t) => (t.kind === 'timer' ? live(k, t) : tsec(k, t.id) + runDelta(k, t));
const isRunning = (t) => Boolean(run && run.k === cur && run.id === t.id);
const tv = (k, t) => (t.kind === 'timer' ? live(k, t) : val(k, t.id));
const pct = (k) => (REQ.length ? REQ.reduce((a, t) => a + frac(t, tv(k, t)), 0) / REQ.length : 0);
const doneCount = (k) => REQ.filter((t) => tv(k, t) >= t.target).length;

/* ---------- server sync: optimistic UI + write queue ---------- */
const pending = new Map(); // 'v|day|taskKey' (value) or 't|day|taskKey' (seconds) -> number
let flushTimer = 0;
let flushing = false;

const sync = (text) => { $('sync').textContent = text; };

function queue(k, id, v, field = 'v') {
  pending.set(`${field}|${k}|${id}`, v);
  clearTimeout(flushTimer);
  flushTimer = setTimeout(flush, 400);
}

async function flush() {
  if (flushing) return;
  flushing = true;
  let ok = true;
  try {
    for (const [pk, v] of [...pending]) {
      const [field, k, id] = pk.split('|');
      if (field === 't') await api('PUT', `/api/days/${k}/${encodeURIComponent(id)}/time`, { seconds: Math.round(v) });
      else await api('PUT', `/api/days/${k}/${encodeURIComponent(id)}`, { value: Math.round(v) });
      if (pending.get(pk) === v) pending.delete(pk);
    }
    sync('синхр. ✓');
  } catch (e) {
    ok = false;
    if (e.status !== 401) sync('офлайн · повтор…');
  } finally {
    flushing = false;
    if (pending.size) {
      clearTimeout(flushTimer);
      flushTimer = setTimeout(flush, ok ? 400 : 5000);
    }
  }
}

function setVal(k, id, v) {
  (S[k] ||= {})[id] = v;
  queue(k, id, v);
}

function setTime(k, id, seconds) {
  (TM[k] ||= {})[id] = seconds;
  queue(k, id, seconds, 't');
}

addEventListener('beforeunload', (e) => {
  if (run) stopRun();
  if (pending.size) { flush(); e.preventDefault(); }
});

/* ---------- rendering ---------- */
function segs(t, v) {
  const n = t.kind === 'timer' ? 12 : Math.min(t.target, 12);
  const on = t.kind === 'timer'
    ? Math.floor(Math.min(v, t.target) / (t.target / 12))
    : Math.min(Math.floor((v / t.target) * n), n);
  let h = '';
  for (let j = 0; j < n; j++) h += `<b class="${j < on ? 'on' : ''}"></b>`;
  return `<div class="segs" id="s-${esc(t.id)}">${h}</div>`;
}

function rowHTML(t, i) {
  const v = tv(cur, t);
  const f = frac(t, v);
  const done = f >= 1;
  const id = esc(t.id);
  const name = esc(t.name);
  let ctr = '';
  if (t.kind === 'count') {
    ctr = `<button class="btn" data-a="dec" data-id="${id}" aria-label="Мінус: ${name}">−</button>`
      + `<span class="val">${v}<small>/${t.target}</small></span>`
      + `<button class="btn main" data-a="inc" data-id="${id}" aria-label="Плюс один: ${name}">+</button>`;
  } else if (t.kind === 'timer') {
    const on = isRunning(t);
    ctr = `<span class="val" id="t-${id}">${fmtT(v)}</span>`
      + `<button class="btn main ${on ? 'on' : ''}" data-a="timer" data-id="${id}" aria-label="${on ? 'Пауза' : 'Старт'}: ${name}">${on ? UI.pause : UI.play}</button>`;
  }
  if (t.kind !== 'timer') {
    const on = isRunning(t);
    const sec = spent(cur, t);
    // the ▶ button is optional (settings); a running one stays visible so it can be stopped
    const play = on || showPlay()
      ? `<button class="btn play ${on ? 'on' : ''}" data-a="timer" data-id="${id}" aria-pressed="${on}" aria-label="${on ? 'Зупинити облік часу' : 'Почати облік часу'}: ${name}" title="${on ? 'Пауза' : 'Засікти час'}">${on ? UI.pause : UI.play}</button>`
      : '';
    ctr = `<span class="tt ${on ? 'on' : ''}" id="tt-${id}">${on || sec >= 1 ? fmtT(sec) : ''}</span>${play}${ctr}`;
  }
  const hint = esc(t.hint) + (t.opt ? `${t.hint ? ' · ' : ''}<em>опц.</em>` : '');
  const box = `<button class="cb" type="button" role="checkbox" aria-checked="${done}" data-a="box" data-id="${id}"`
    + ` aria-label="${name}"${i < 9 ? ` aria-keyshortcuts="${i + 1}" title="${done ? 'Зняти позначку' : 'Виконано'} · клавіша ${i + 1}"` : ''}>${UI.check}</button>`;
  return `<div class="row ${done ? 'done' : ''} ${t.opt ? 'opt' : ''} ${t.kind === 'check' ? 'only-box' : ''}" data-i="${i}" id="c-${id}" style="--c:${t.c}">`
    + box
    + `<div class="what"><h3 title="${name}">${name}</h3><div class="sub">${hint}</div>${segs(t, v)}</div>`
    + `<div class="ctr">${ctr}</div><i class="bar" id="b-${id}" style="width:${Math.round(f * 100)}%"></i><div class="scan"></div></div>`;
}

function render() {
  $('list').innerHTML = T.map(rowHTML).join('');
  const p = pct(cur);
  $('pct').innerHTML = `${Math.round(p * 100)}<sup>%</sup>`;
  $('sub').textContent = `${doneCount(cur)}/${REQ.length} ЗАКРИТО`;
  $('stage').classList.toggle('win', p >= 1);
  $('mood').textContent = p >= 1 ? '// день закрито' : '';
  const tracked = T.reduce((a, t) => a + spent(cur, t), 0);
  $('bonus').textContent = tracked >= 60 ? `у роботі ${fmtH(tracked)}` : '';

  const today = TODAY();
  $('dname').textContent = cur === today ? 'сьогодні' : cur === shift(today, -1) ? 'вчора' : dayLabel(cur, { weekday: 'long' });
  const d = fromKey(cur);
  if (todos && todosDay !== cur) { todosDay = cur; todos.load(cur); }
  $('ddate').textContent = `${dayLabel(cur, { weekday: 'short' }).toUpperCase()} ${pad(d.getDate())}.${pad(d.getMonth() + 1)}`;
  $('next').disabled = cur >= today;
  $('next').style.opacity = cur >= today ? 0.35 : 1;

  renderHistory();
  reactor?.update(T.map((t) => frac(t, tv(cur, t))), p);
}

function renderHistory() {
  const today = TODAY();
  let cells = '', closed = 0, sum = 0, dev = 0;
  for (let i = 20; i >= 0; i--) {
    const k = shift(today, -i);
    const p = pct(k);
    sum += p;
    if (p >= 1) closed++;
    dev += T.reduce((a, t) => a + (t.kind === 'timer' ? val(k, t.id) : tsec(k, t.id)), 0);
    const lab = `${dayLabel(k, { day: 'numeric', month: 'short' })} · ${Math.round(p * 100)}%`;
    cells += `<button class="day ${p >= 1 ? 'full' : p > 0 ? 'part' : ''} ${k === today ? 'today' : ''} ${k === cur ? 'sel' : ''}"`
      + ` data-k="${k}" aria-label="${lab}" title="${lab}"><b style="height:${Math.max(p * 100, 3)}%"></b></button>`;
  }
  $('cells').innerHTML = cells;
  const f = fromKey(shift(today, -20));
  $('dFrom').textContent = `${pad(f.getDate())}.${pad(f.getMonth() + 1)}`;

  let streak = 0, k = today;
  if (pct(k) < 1) k = shift(k, -1);
  while (pct(k) >= 1 && streak < 5000) { streak++; k = shift(k, -1); }
  $('streak').textContent = streak;

  let best = 0, run_ = 0, prev = null;
  for (const x of Object.keys(S).sort()) {
    if (pct(x) >= 1) { run_ = prev && shift(prev, 1) === x ? run_ + 1 : 1; best = Math.max(best, run_); prev = x; }
    else { run_ = 0; prev = null; }
  }
  $('sClosed').textContent = closed;
  $('sBest').textContent = best;
  $('sAvg').textContent = `${Math.round((sum / 21) * 100)}%`;
  $('sDev').textContent = `${(dev / 3600).toFixed(1).replace('.0', '')} год`;
}

/* ---------- feedback ---------- */
let toastTimer = 0;
function toast(msg, win) {
  const e = $('toast');
  e.textContent = msg;
  e.className = `toast on${win ? ' win' : ''}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { e.className = 'toast'; }, 2400);
}
function flash(id) {
  const c = document.getElementById(`c-${id}`);
  if (!c) return;
  c.classList.remove('flash');
  void c.offsetWidth;
  c.classList.add('flash');
}

/* ---------- actions ---------- */
function stopRun() {
  if (!run) return;
  const { k, id, t0 } = run;
  run = null;
  const add = (Date.now() - t0) / 1000;
  const t = T.find((x) => x.id === id);
  if (t && t.kind !== 'timer') setTime(k, id, Math.round(tsec(k, id) + add));
  else setVal(k, id, Math.round(val(k, id) + add));
}

function act(a, id) {
  const t = T.find((x) => x.id === id);
  if (!t) return;
  const before = { p: pct(cur), v: tv(cur, t) };

  if (a === 'inc') setVal(cur, id, val(cur, id) + 1);
  else if (a === 'dec') setVal(cur, id, Math.max(0, val(cur, id) - 1));
  else if (a === 'tog') setVal(cur, id, val(cur, id) >= 1 ? 0 : 1);
  else if (a === 'box') {
    // checkbox: tick = count the task as fully done; untick = back to the value it had before the tick (or 0)
    const slot = `${cur}|${id}`;
    if (run && run.k === cur && run.id === id && t.kind === 'timer') stopRun();
    if (tv(cur, t) >= t.target) {
      const prev = boxUndo.get(slot);
      boxUndo.delete(slot);
      setVal(cur, id, prev !== undefined && prev < t.target ? prev : 0);
    } else {
      boxUndo.set(slot, val(cur, id));
      setVal(cur, id, t.target);
    }
  }
  else if (a === 'timer') {
    if (run && run.k === cur && run.id === id) { stopRun(); chime(false); }
    else {
      if (run) stopRun();
      run = { k: cur, id, t0: Date.now(), notified: before.v >= t.target };
      chime(true);
    }
  }

  render();
  flash(id);
  const after = pct(cur);
  const v = tv(cur, t);
  if (v >= t.target && before.v < t.target) {
    reactor?.burst(T.indexOf(t), false);
    if (after < 1) toast(`${t.name.toLowerCase()} ✓`);
  }
  if (after >= 1 && before.p < 1) {
    reactor?.burst(-1, true);
    toast('день закрито', true);
  }
}

let resetArmed = 0;
async function resetDay() {
  const btn = $('reset');
  if (Date.now() - resetArmed > 3000) {
    resetArmed = Date.now();
    btn.textContent = 'точно?';
    setTimeout(() => { btn.textContent = 'скинути'; }, 3000);
    return;
  }
  resetArmed = 0;
  btn.textContent = 'скинути';
  const day = cur;
  if (run && run.k === day) run = null;
  for (const pk of [...pending.keys()]) if (pk.split('|')[1] === day) pending.delete(pk);
  const backup = S[day];
  const backupTime = TM[day];
  delete S[day];
  delete TM[day];
  render();
  try {
    await api('DELETE', `/api/days/${day}`);
    toast('день скинуто');
  } catch {
    S[day] = backup;
    if (backupTime) TM[day] = backupTime;
    render();
    toast('не вдалося скинути');
  }
}

/* ---------- auth ---------- */
async function logout() {
  if (run) stopRun();
  await flush();
  location.href = `${ROOT}/logout`;
}

/* ---------- loading ---------- */
async function importLocal() {
  // one-time migration of progress kept in the browser by the old single-file version
  let raw;
  try {
    if (localStorage.getItem('pult-imported')) return;
    raw = JSON.parse(localStorage.getItem('pult-v1') || 'null');
  } catch { return; }
  if (!raw || typeof raw.days !== 'object') return;

  const days = {};
  for (const [d, o] of Object.entries(raw.days)) {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(d) || !o || typeof o !== 'object') continue;
    const x = {};
    for (const [k, v] of Object.entries(o)) { const n = Math.round(Number(v)); if (n > 0) x[k] = n; }
    if (Object.keys(x).length) days[d] = x;
  }
  try {
    if (Object.keys(days).length) {
      const r = await api('POST', '/api/days/import', { days });
      if (r.imported) toast(`перенесено ${r.imported} записів з браузера`);
    }
    localStorage.setItem('pult-imported', '1');
  } catch { /* try again next time */ }
}

async function load() {
  const tasks = await api('GET', '/api/tasks');
  T = tasks.map((t) => ({
    id: t.key,
    name: t.name,
    hint: t.hint || '',
    target: Math.max(1, t.target),
    kind: t.kind,
    opt: t.optional,
    c: COLOR_RE.test(t.color) ? t.color : '#ff2bd6',
    ic: ICONS[t.icon] ? t.icon : 'dot',
  }));
  REQ = T.filter((t) => !t.opt);

  await importLocal();
  const today = TODAY();
  const days = await api('GET', `/api/days?start=${shift(today, -400)}&end=${today}`);
  S = days && typeof days === 'object' ? days : {};
  const time = await api('GET', `/api/days/time?start=${shift(today, -400)}&end=${today}`);
  TM = time && typeof time === 'object' ? time : {};

  if (!reactor) reactor = createReactor($('stage'), $('gl'), T, () => hover);
  if (!todos) {
    todos = createTodos({
      root: $('todos'), counter: $('todoCount'), note: $('todoNote'), toast, today: TODAY,
      onToInbox: (todo) => inbox.received(todo),
    });
    inbox = createInbox({ root: $('inbox'), toast, today: TODAY, onScheduled: (todo) => todos.scheduled(todo) });
    inbox.load();
  }
  document.body.classList.remove('loading');
  sync('синхр. ✓');
  render();
}

async function boot() {
  try {
    await load();
  } catch (e) {
    if (e.status === 401) return; // api() is already redirecting to /login
    sync(e.status ? e.message : 'сервер недоступний');
    setTimeout(boot, 5000);
  }
}

/* ---------- events ---------- */
$('list').addEventListener('click', (e) => { const b = e.target.closest('[data-a]'); if (b) act(b.dataset.a, b.dataset.id); });
$('list').addEventListener('pointerover', (e) => { const r = e.target.closest('.row'); hover = r ? Number(r.dataset.i) : -1; });
$('list').addEventListener('pointerleave', () => { hover = -1; });
$('cells').addEventListener('click', (e) => { const b = e.target.closest('.day'); if (b) { cur = b.dataset.k; render(); } });
$('prev').addEventListener('click', () => { cur = shift(cur, -1); render(); });
$('next').addEventListener('click', () => { if (cur < TODAY()) { cur = shift(cur, 1); render(); } });
$('reset').addEventListener('click', resetDay);
$('logout').addEventListener('click', logout);
createPlanEditor({
  dialog: $('planDlg'), list: $('planList'), form: $('planAdd'), error: $('planErr'),
  openButton: $('planBtn'), closeButton: $('planClose'), toast,
});

document.addEventListener('keydown', (e) => {
  if (e.target.closest('input,textarea,select,dialog') || $('planDlg').open || e.metaKey || e.ctrlKey || e.altKey) return;
  const n = Number(e.code.startsWith('Digit') ? e.code.slice(5) : e.key);
  if (n >= 1 && n <= Math.min(9, T.length)) {
    const t = T[n - 1];
    act(t.kind === 'count' ? (e.shiftKey ? 'dec' : 'inc') : t.kind === 'check' ? 'tog' : 'timer', t.id);
  }
});

// timer tick: update only the running row, tick-tock, checkpoint to the server every 30 s
let ticks = 0;
setInterval(() => {
  if (!run) return;
  const t = T.find((x) => x.id === run.id);
  if (!t) { run = null; return; }
  ticks++;
  tick(ticks);
  const sec = spent(run.k, t);
  if (run.k === cur) {
    const el = document.getElementById(t.kind === 'timer' ? `t-${t.id}` : `tt-${t.id}`);
    if (el) el.textContent = fmtT(sec);
    if (t.kind === 'timer') {
      const sg = document.getElementById(`s-${t.id}`);
      if (sg) {
        const on = Math.floor(Math.min(sec, t.target) / (t.target / 12));
        [...sg.children].forEach((x, j) => { x.className = j < on ? 'on' : ''; });
      }
      const bar = document.getElementById(`b-${t.id}`);
      if (bar) bar.style.width = `${Math.round(Math.min(sec / t.target, 1) * 100)}%`;
      reactor?.update(T.map((x) => frac(x, tv(cur, x))), pct(cur));
    }
    const total = T.reduce((acc, x) => acc + spent(cur, x), 0);
    $('bonus').textContent = total >= 60 ? `у роботі ${fmtH(total)}` : '';
  }
  if (t.kind === 'timer' && sec >= t.target && !run.notified) {
    run.notified = true;
    toast(`${t.name.toLowerCase()} ✓`);
    reactor?.burst(T.indexOf(t), false);
    render();
  }
  if (ticks % 30 === 0) {
    const { k, id, notified } = run;
    stopRun();
    run = { k, id, t0: Date.now(), notified };
  }
}, 1000);

/* ---------- sound ---------- */
function renderMute() {
  const muted = isMuted();
  $('muteBtn').setAttribute('aria-pressed', String(muted));
  $('muteBtn').setAttribute('aria-label', muted ? 'Увімкнути звук' : 'Вимкнути звук');
  $('muteBtn').title = muted ? 'Звук вимкнено' : 'Звук увімкнено';
  $('muteBtn').innerHTML = muted ? UI.soundOff : UI.soundOn;
}
$('muteBtn').addEventListener('click', () => { setMuted(!isMuted()); renderMute(); });
renderMute();

/* ---------- display settings ---------- */
$('setPlay').checked = showPlay();
$('setPlay').addEventListener('change', (e) => { setShowPlay(e.target.checked); render(); });

boot();
