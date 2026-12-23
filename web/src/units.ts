import { useSyncExternalStore } from 'react';

// Kilometres and metres, or miles and feet. The default follows the browser's region (the US and
// the few others that walk in miles); a visitor's choice is remembered on this device only.
export type Units = 'metric' | 'imperial';
const KEY = 'tf-units';
const MI = 1.609344, FT = 3.28084;

function guess(): Units {
  const region = (navigator.languages?.[0] ?? navigator.language ?? '').split('-')[1]?.toUpperCase();
  return region && ['US', 'LR', 'MM'].includes(region) ? 'imperial' : 'metric';
}
let units: Units = (() => { try { const v = localStorage.getItem(KEY); if (v === 'metric' || v === 'imperial') return v; } catch { /* private mode */ } return guess(); })();
const subs = new Set<() => void>();

export function setUnits(u: Units) {
  units = u;
  try { localStorage.setItem(KEY, u); } catch { /* private mode */ }
  document.documentElement.dataset.units = u;
  subs.forEach(f => f());
}
export const useUnits = () => useSyncExternalStore(f => { subs.add(f); return () => subs.delete(f); }, () => units);

const imp = () => units === 'imperial';
const comma = (n: number) => Math.round(n).toLocaleString('en');
/** a distance: 12.9 km or 8.0 mi */
export const fmtDist = (km: number) => imp() ? `${(km / MI).toFixed(1)} mi` : `${km.toFixed(1)} km`;
/** how far away: one decimal close by, whole numbers further out */
export const fmtAway = (km: number) => { const v = imp() ? km / MI : km; return `${v < 10 ? v.toFixed(1) : Math.round(v)} ${imp() ? 'mi' : 'km'} away`; };
/** height: 955 m or 3,133 ft */
export const fmtUp = (m: number) => imp() ? `${comma(m * FT)} ft` : `${comma(m)} m`;
/** steepness: 46 m per km or 243 ft per mi */
export const fmtRate = (mPerKm: number) => imp() ? `${Math.round(mPerKm * FT * MI)} ft per mi` : `${Math.round(mPerKm)} m per km`;
export const unitDist = () => (imp() ? 'mi' : 'km');
export const unitUp = () => (imp() ? 'ft' : 'm');
/** a length in km shown in the visitor's unit, rounded to a whole number, for filter labels */
export const roundDist = (km: number) => Math.round(imp() ? km / MI : km);
/** a filter threshold: 30+ m per km or 160+ ft per mi */
export const fmtAtLeast = (mPerKm: number) => imp() ? `${Math.round(mPerKm * FT * MI / 10) * 10}+ ft per mi` : `${mPerKm}+ m per km`;
