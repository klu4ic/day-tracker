const ROOT = document.body.dataset.root || '';
const $ = (id) => document.getElementById(id);
let supabase = null;

function showError(message) {
  $('error').textContent = message;
}

async function loadConfig() {
  try {
    const res = await fetch(`${ROOT}/api/public/supabase_config`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    supabase = await res.json();
  } catch (e) {
    showError(`Не вдалося завантажити налаштування входу: ${e.message}`);
  }
}

async function signIn(email, password) {
  const res = await fetch(`${supabase.url.replace(/\/$/, '')}/auth/v1/token?grant_type=password`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      apikey: supabase.anon_key,
      Authorization: `Bearer ${supabase.anon_key}`,
    },
    body: JSON.stringify({ email, password }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !data.access_token) {
    throw new Error(data.error_description || data.msg || 'Невірний email або пароль');
  }
  return data;
}

async function persistSession(token, refreshToken) {
  const res = await fetch(`${ROOT}/api/auth/session`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ token, refresh_token: refreshToken || '' }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Помилка сесії (${res.status})`);
  return data;
}

async function login(event) {
  event.preventDefault();
  showError('');
  if (!supabase || !supabase.url || !supabase.anon_key) {
    showError('Вхід ще не налаштовано на сервері');
    return;
  }
  const email = $('email').value.trim();
  const password = $('password').value;
  if (!email || !password) {
    showError('Введи email і пароль');
    return;
  }
  const btn = $('btn');
  btn.disabled = true;
  btn.textContent = 'вхід…';
  try {
    const session = await signIn(email, password);
    const result = await persistSession(session.access_token, session.refresh_token);
    location.replace(result.redirect || `${ROOT}/`);
  } catch (e) {
    showError(e.message);
    btn.disabled = false;
    btn.textContent = 'увійти';
  }
}

$('loginForm').addEventListener('submit', login);
loadConfig();
$('email').focus();
