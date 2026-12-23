import './PlaceSearch.css';
import { useEffect, useMemo, useRef, useState } from 'react';
import { ComboBox, Input, Label, ListBox, ListBoxItem, Popover } from 'react-aria-components';
import { useUnits } from '../units';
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
// React Aria's ComboBox handles the keyboard, focus and screen-reader side; the list hangs from
// the search pill as one shape. Suggestions come from Photon (OpenStreetMap data, built for search-as-you-type, no key); only
// what is typed is sent, after a pause, biased towards the map's centre.

export type Place = { at: LngLat; label: string; area?: Area; /** no loops near it, but new ones can be made there */ make?: boolean };
type Option = Place & { id: string; sub: string; yours?: number; off?: { text: string; kind: 'has' | 'make' | 'none' | 'mine' } };

const NEAR_KM = 30;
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

export default function PlaceSearch({ areas, loops, mine = [], bias, canMake, onPick, onFocus, children }: {
  areas: Area[]; loops: Loop[]; mine?: { label: string; at: LngLat; n: number }[]; bias: LngLat | null; canMake?: (at: LngLat) => boolean; onPick: (p: Place) => void; onFocus?: () => void; children?: React.ReactNode;
}) {
  useUnits();
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [remote, setRemote] = useState<Option[]>([]);
  const [state, setState] = useState<'idle' | 'busy' | 'failed'>('idle');
  const pill = useRef<HTMLDivElement>(null);
  // the list is as wide as the whole pill (React Aria would size it to the text field alone)
  const [wide, setWide] = useState(0);
  // the list lives inside the search, not at the end of the page: on phones the sheet slides up
  // when the field gets focus, and the list has to move with it
  const [host, setHost] = useState<HTMLElement | null>(null);
  useEffect(() => {
    const el = pill.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWide(el.offsetWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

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

  // what each suggestion offers: loops nearby, new loops made on the device, or nothing yet
  // (Arwin, 23 Dec: no "nearest 80 km"; it hid that loops can be made in many places)
  const offer = (o: Option): { text: string; kind: 'has' | 'make' | 'none' | 'mine' } => {
    if (o.yours) return { text: `Your ${o.yours === 1 ? 'hike' : `${o.yours} hikes`}`, kind: 'mine' };
    // counted from the loops the list would show (filters applied), so picking a place shows that number
    const b = o.area?.bounds;
    const n = b ? loops.reduce((c, l) => c + (l.start[0] >= b[0][0] && l.start[0] <= b[1][0] && l.start[1] >= b[0][1] && l.start[1] <= b[1][1] ? 1 : 0), 0)
      : loops.reduce((c, l) => c + (distanceKm(o.at, l.start) <= NEAR_KM ? 1 : 0), 0);
    if (n) return { text: `${n} loop${n === 1 ? '' : 's'}`, kind: 'has' };
    return canMake?.(o.at) ? { text: 'Generate hikes here', kind: 'make' } : { text: 'No loops yet', kind: 'none' };
  };

  const options = useMemo(() => {
    const t = fold(q);
    const local = ours.filter(o => !t || fold(o.label).includes(t));
    // a remote hit on top of one of our places is the same place
    const rest = remote.filter(r => !local.some(o => fold(o.label) === fold(r.label) && distanceKm(o.at, r.at) < 30));
    // places with nothing to offer go last, in their own order
    // your hikes lead the list before anything is typed: one way back to them from anywhere
    const yours: Option[] = t ? [] : mine.slice(0, 3).map((m, i) => ({ id: `m${i}`, at: m.at, label: m.label, sub: '', yours: m.n }));
    const all = [...yours, ...local, ...rest], rank = (o: Option) => (offer(o).kind === 'none' ? 1 : 0);
    // a fresh object per render of the list: React Aria keeps an option's drawn content while the
    // object stays the same, which left an old count showing after the filters changed
    return all.map((o, i) => [o, i] as const).sort((a, b) => rank(a[0]) - rank(b[0]) || a[1] - b[1]).map(([o]) => ({ ...o, off: offer(o) })).slice(0, 8);
  }, [q, ours, remote, loops, canMake, mine]); // eslint-disable-line react-hooks/exhaustive-deps

  const input = useRef<HTMLInputElement>(null), picked = useRef(0);
  const pick = (o: Option) => {
    setQ(o.label);
    // React Aria puts focus back in the field after a tap on an option; drop it once that has
    // happened, so the list and the phone keyboard close and the sheet can come back down
    picked.current = Date.now();
    setTimeout(() => input.current?.blur(), 0);
    onPick({ at: o.at, label: o.label, area: o.area, make: offer(o).kind === 'make' });
  };

  const typed = fold(q).length >= 2;
  const message = state === 'failed' ? 'Place search isn’t working right now.'
    : !options.length && state === 'busy' ? 'Searching…'
    : !options.length && typed ? `No place called “${q.trim()}”.` : null;
  const shown = open && (options.length > 0 || !!message);


  return (
    <search className={`find-wrap${shown ? ' open' : ''}`} ref={setHost}>
      <ComboBox aria-label="Town or city" items={options} inputValue={q} menuTrigger="focus" allowsCustomValue allowsEmptyCollection
        selectedKey={null} onOpenChange={setOpen} onInputChange={setQ}
        onSelectionChange={k => { const o = options.find(x => x.id === k); if (o) pick(o); }}>
        <Label className="sr">Town or city</Label>
        <div className="find" ref={pill}>
          <svg className="glass" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></svg>
          <Input ref={input} type="search" placeholder="Town or city" onFocus={() => { if (Date.now() - picked.current > 500) onFocus?.(); }}
            // Enter with nothing highlighted takes the top suggestion, as a search box would
            onKeyDownCapture={e => { if (e.key === 'Enter' && !e.currentTarget.getAttribute('aria-activedescendant') && options[0]) { e.preventDefault(); e.stopPropagation(); pick(options[0]); } }}
            autoComplete="off" autoCorrect="off" autoCapitalize="none" spellCheck={false} enterKeyHint="search" />
          {children}
        </div>
        <Popover className="drop" triggerRef={pill} placement="bottom start" offset={0} isNonModal shouldFlip={false} style={{ width: wide || undefined }} UNSTABLE_portalContainer={host ?? undefined}>
          <ListBox<Option> aria-label="Places" className="drop-list" renderEmptyState={() => null}>
            {o => (
              <ListBoxItem id={o.id} textValue={o.label} className={`react-aria-ListBoxItem ${o.off!.kind}`}>
                <span className="pl"><b>{o.label}</b>{o.sub && <small>{o.sub}</small>}</span>
                <span className={`st ${o.off!.kind}`}>{o.off!.text}</span>
              </ListBoxItem>
            )}
          </ListBox>
          {message && <p className="msg" role="status">{message}</p>}
        </Popover>
      </ComboBox>
    </search>
  );
}
