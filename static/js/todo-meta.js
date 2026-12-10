/**
 * Details of a todo shared by the Inbox and day lists:
 * energy level (1–4, coloured), time estimate in minutes, and a free tag.
 */
export const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

export const ENERGY = { 1: 'Низький', 2: 'Середній', 3: 'Вище середнього', 4: 'Високий' };

/** 5-minute steps up to an hour, then coarser up to 8 hours. */
export const MINUTES = [5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 75, 90, 105, 120, 150, 180, 240, 300, 360, 420, 480];

export function fmtMinutes(m) {
  if (m < 60) return `${m} хв`;
  const h = Math.floor(m / 60);
  const rest = m % 60;
  return rest ? `${h} год ${rest} хв` : `${h} год`;
}

/** Short form for badges in a one-line row: 30хв, 1г 30хв. */
function shortMinutes(m) {
  if (m < 60) return `${m}хв`;
  const rest = m % 60;
  return `${Math.floor(m / 60)}г${rest ? ` ${rest}хв` : ''}`;
}

/** Compact badges shown next to the title. Empty when nothing is set. */
export function metaBadges(t) {
  let html = '';
  if (t.energy) html += `<i class="energy" data-e="${t.energy}" title="Енергія: ${ENERGY[t.energy].toLowerCase()}"></i>`;
  if (t.minutes) html += `<span class="mins" title="${fmtMinutes(t.minutes)}">${shortMinutes(t.minutes)}</span>`;
  if (t.tag) html += `<span class="ttag">#${esc(t.tag)}</span>`;
  return html ? `<span class="meta">${html}</span>` : '';
}
