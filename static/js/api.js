export const ROOT = document.body.dataset.root || '';

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

let refreshing = null;

/** The access token lives ~1 h; renew it once from the refresh cookie, then retry. */
function refreshSession() {
  refreshing ||= fetch(`${ROOT}/api/auth/refresh`, { method: 'POST', credentials: 'same-origin' })
    .then((r) => r.ok)
    .catch(() => false)
    .finally(() => { setTimeout(() => { refreshing = null; }, 0); });
  return refreshing;
}

export function goToLogin() {
  location.replace(`${ROOT}/login`);
}

export async function api(method, path, body, retried = false) {
  const opt = { method, credentials: 'same-origin', headers: { Accept: 'application/json' } };
  if (body !== undefined) {
    opt.headers['Content-Type'] = 'application/json';
    opt.body = JSON.stringify(body);
  }
  let res;
  try {
    res = await fetch(ROOT + path, opt);
  } catch {
    throw new ApiError(0, 'Немає зʼєднання з сервером');
  }
  if (res.status === 401 && !retried) {
    if (await refreshSession()) return api(method, path, body, true);
    goToLogin();
    throw new ApiError(401, 'Сесія завершилась');
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data && data.detail;
    throw new ApiError(res.status, typeof detail === 'string' ? detail : res.statusText || 'Помилка');
  }
  return data;
}
