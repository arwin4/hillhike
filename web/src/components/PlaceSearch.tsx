import './PlaceSearch.css';
import { useEffect, useId, useMemo, useRef, useState } from 'react';
import { fmtAway, useUnits } from '../units';
import { distanceKm, type Area, type Loop, type LngLat } from '../data';

const PHOTON = 'https://photon.komoot.io';

/** The nearest named place to a point (Photon reverse lookup), for labels such as "Start near Westhumble". */
export async function placeNear(at: LngLat, signal?: AbortSignal): Promise<string | null> {
  const r = await fetch(`${PHOTON}/reverse?lon=${at[0]}&lat=${at[1]}&limit=1&lang=en`, { signal });
  if (!r.ok) return null;
  const p = (await r.json()).features?.[0]?.properties;
  return p ? (p.name || p.locality || p.district || p.city || null) : null;
}

// A place search with a dropdown: it opens on tap with the places that have loops, and suggests
// any town or city as you type, each with how many loops are near it (or how far the nearest is).
// Suggestions come from Photon (OpenStreetMap data, built for search-as-you-type, no key); only
// what is typed is sent, after a pause, biased towards the map's centre.

export type Place = { at: LngLat; label: string; area?: Area };
type Option = Place & { id: string; sub: string };

const NEAR_KM = 40;
const fold = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();
const centre = (a: Area): LngLat => [(a.bounds[0][0] + a.bounds[1][0]) / 2, (a.bounds[0][1] + a.bounds[1][1]) / 2];

async function suggest(q: string, bias: LngLat | null, signal: AbortSignal): Promise<Option[]> {
  const near = bias ? `&lat=${bias[1].toFixed(2)}&lon=${bias[0].toFixed(2)}` : '';
  const r = await fetch(`${PHOTON}/api/?limit=7&lang=en&osm_tag=place${near}&q=${encodeURIComponent(q)}`, { signal });
  if (!r.ok) throw new Error(String(r.status));
  const seen = new Set<string>();
  return ((await r.json()).features ?? []).flatMap((f: { geometry: { coordinates: LngLat }; properties: Record<string, string> }) => {
    const p = f.properties ?? {}, label = p.name;
    const sub = [p.county || p.state, p.country].filter(Boolean).join(', ');
    const key = `${label}|${sub}`;
    if (!label || seen.has(key)) return [];
    seen.add(key);
    return [{ id: `p${p.osm_id ?? key}`, at: f.geometry.coordinates, label, sub }];
  });
}

export default function PlaceSearch({ areas, loops, bias, onPick, onFocus, children }: {
  areas: Area[]; loops: Loop[]; bias: LngLat | null; onPick: (p: Place) => void; onFocus?: () => void; children?: React.ReactNode;
}) {
  useUnits();
  const id = useId();
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [remote, setRemote] = useState<Option[]>([]);
  const [state, setState] = useState<'idle' | 'busy' | 'failed'>('idle');
  const box = useRef<HTMLDivElement>(null);

  // our places, nearest to the map first, so the list is useful once there are many
  const ours: Option[] = useMemo(() => {
    const o = areas.map(a => ({ id: `a${a.id}`, at: centre(a), label: a.title, sub: '', area: a }));
    return bias ? o.sort((x, y) => distanceKm(bias, x.at) - distanceKm(bias, y.at)) : o;
  }, [areas, bias?.[0], bias?.[1]]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const t = fold(q);
    if (t.length < 2) { setRemote([]); setState('idle'); return; }
    const ctl = new AbortController();
    const timer = setTimeout(() => {
      setState('busy');
      suggest(q.trim(), bias, ctl.signal).then(r => { setRemote(r); setState('idle'); },
        e => { if (e.name !== 'AbortError') setState('failed'); });
    }, 250);
    return () => { clearTimeout(timer); ctl.abort(); };
  }, [q]); // eslint-disable-line react-hooks/exhaustive-deps

  const options = useMemo(() => {
    const t = fold(q);
    const local = ours.filter(o => !t || fold(o.label).includes(t));
    // a remote hit on top of one of our places is the same place
    const rest = remote.filter(r => !local.some(o => fold(o.label) === fold(r.label) && distanceKm(o.at, r.at) < 30));
    return [...local, ...rest].slice(0, 8);
  }, [q, ours, remote]);
  useEffect(() => setActive(0), [options]);

  // how many loops start near each suggestion, or how far away the nearest one is
  const status = (o: Option) => {
    if (o.area) return `${o.area.loops} loop${o.area.loops === 1 ? "" : "s"}`;
    let n = 0, best = Infinity;
    for (const l of loops) { const d = distanceKm(o.at, l.start); if (d <= NEAR_KM) n++; best = Math.min(best, d); }
    return n ? `${n} loop${n > 1 ? 's' : ''}` : best < Infinity ? `nearest ${fmtAway(best).replace(' away', '')}` : 'none yet';
  };

  const pick = (o: Option) => {
    setQ(o.label); setOpen(false);
    onPick({ at: o.at, label: o.label, area: o.area });
  };
  const key = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setOpen(true); setActive(a => Math.min(options.length - 1, a + 1)); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setActive(a => Math.max(0, a - 1)); }
    else if (e.key === 'Escape') setOpen(false);
    else if (e.key === 'Enter') { e.preventDefault(); if (options[active]) pick(options[active]); }
  };

  return (
    <search className={`find-wrap${open && (options.length > 0 || state !== 'idle' || fold(q).length >= 2) ? ' open' : ''}`} ref={box}
      onBlur={e => { if (!box.current?.contains(e.relatedTarget as Node)) setOpen(false); }}>
      <div className="find">
        <svg className="glass" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></svg>
        <label className="sr" htmlFor={`${id}-q`}>Town or city</label>
        <input id={`${id}-q`} type="search" placeholder="Town or city" value={q} role="combobox"
          aria-expanded={open && options.length > 0} aria-controls={`${id}-list`} aria-autocomplete="list"
          aria-activedescendant={open && options[active] ? `${id}-${options[active].id}` : undefined}
          onChange={e => { setQ(e.target.value); setOpen(true); }} onFocus={() => { setOpen(true); onFocus?.(); }} onClick={() => setOpen(true)} onKeyDown={key}
          autoComplete="off" autoCorrect="off" autoCapitalize="none" spellCheck={false} enterKeyHint="search" />
        {children}
      </div>
      {open && (options.length > 0 || state !== 'idle' || fold(q).length >= 2) && (
        <ul className="drop" id={`${id}-list`} role="listbox" aria-label="Places">
          {options.map((o, i) => (
            <li key={o.id} id={`${id}-${o.id}`} role="option" aria-selected={i === active} tabIndex={-1}
              onMouseDown={e => e.preventDefault()} onClick={() => pick(o)} onMouseEnter={() => setActive(i)}>
              <span className="pl"><b>{o.label}</b>{o.sub && <small>{o.sub}</small>}</span>
              <span className={`st${o.area || !status(o).startsWith('nearest') ? ' has' : ''}`}>{status(o)}</span>
            </li>
          ))}
          {state === 'busy' && options.length === 0 && <li className="msg" aria-live="polite">Searching…</li>}
          {state === 'failed' && <li className="msg">Place search isn’t working right now.</li>}
          {state === 'idle' && options.length === 0 && fold(q).length >= 2 && <li className="msg">No place called “{q.trim()}”.</li>}
        </ul>
      )}
    </search>
  );
}
