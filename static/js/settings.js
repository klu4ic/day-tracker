/**
 * Per-browser display settings, kept in localStorage (like mute in sound.js).
 * showPlay: the ▶ time-tracking button on count/check tasks. Off by default; timer tasks always have it.
 */
const KEYS = { showPlay: 'pult-show-play' };

const read = (k) => { try { return localStorage.getItem(k); } catch { return null; } };
const write = (k, v) => { try { localStorage.setItem(k, v); } catch { /* storage unavailable */ } };

export const showPlay = () => read(KEYS.showPlay) === '1';
export const setShowPlay = (on) => write(KEYS.showPlay, on ? '1' : '0');
