import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MapView from './MapView';
import Profile from './Profile';
import Preview from './Preview';
import Logo from './Logo';
import StartIcon from './StartIcon';
import { ReportLoop, RequestArea } from './Feedback';
import { distanceKm, isSheet, fmtAway, fmtKm, loadIndex, loadLoop, type Index, type Loop, type LoopDetail, type LngLat } from './data';

type Locating = 'idle' | 'asking' | 'denied' | 'failed';
type Searching = 'idle' | 'busy' | 'none' | 'failed';
// where the list measures from: the visitor's own position, or a place they searched for
type Here = { at: LngLat; label: string; mine: boolean };
type Filters = { len: '' | 'short' | 'mid' | 'long'; climb: '' | '30' | '40' };

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
export type Sheet = 'full' | 'half' | 'closed';

const loopFromUrl = () => new URLSearchParams(location.search).get('loop');
const areaFromUrl = () => new URLSearchParams(location.search).get('area');
// the byline names the hill area; the start's own name (often a car park) says little
const title = (l: Loop) => l.region;
const FAR_KM = 80;
const LEN: Record<Filters['len'], [number, number]> = { '': [0, 1e9], short: [0, 15], mid: [15, 25], long: [25, 1e9] };
const fold = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();

// Any town, city or postcode, through Photon (OpenStreetMap data, no key). Only what the visitor
// typed is sent, and only when they press search.
async function geocode(q: string): Promise<{ at: LngLat; label: string } | null> {
  const r = await fetch(`https://photon.komoot.io/api/?limit=1&lang=en&q=${encodeURIComponent(q)}`);
  if (!r.ok) throw new Error(String(r.status));
  const f = (await r.json()).features?.[0];
  if (!f) return null;
  const p = f.properties ?? {};
  return { at: f.geometry.coordinates as LngLat, label: p.name || p.city || q };
}

const boxAround = (pts: LngLat[]): [LngLat, LngLat] => [
  [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1]))],
  [Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]];

export default function App() {
  const [data, setData] = useState<Index | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(loopFromUrl);
  const [detail, setDetail] = useState<LoopDetail | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [here, setHere] = useState<Here | null>(null);
  const [locating, setLocating] = useState<Locating>('idle');
  const [searching, setSearching] = useState<Searching>('idle');
  const [filters, setFilters] = useState<Filters>({ len: '', climb: '' });
  const [view, setView] = useState<[number, number, number, number] | null>(null);
  const [focus, setFocus] = useState<{ bounds: [LngLat, LngLat]; key: number } | null>(null);
  const [sheet, setSheet] = useState<Sheet>('half');
  const panelRef = useRef<HTMLElement>(null);
  useSheetTouch(panelRef, sheet, setSheet);
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => { scroller.current?.scrollTo({ top: 0 }); }, [selectedId]);
  // once located or searched, bring the nearest loops into view in the panel
  // (scrolls the panel only: scrollIntoView would also scroll the page under a half-open sheet)
  useEffect(() => {
    const box = scroller.current, head = box?.querySelector<HTMLElement>('.listhead');
    if (here && box && head) box.scrollTo({ top: box.scrollTop + head.getBoundingClientRect().top - box.getBoundingClientRect().top - 8, behavior: 'smooth' });
  }, [here]);

  useEffect(() => { loadIndex().then(setData, e => setError(String(e))); }, []);
  // a shared area link (?area=london, where the old area pages now redirect) opens on that area
  useEffect(() => {
    const a = data?.areas.find(x => x.id === areaFromUrl());
    if (a && !selectedId) setFocus({ bounds: a.bounds, key: Date.now() });
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const onPop = () => setSelectedId(loopFromUrl());
    addEventListener('popstate', onPop);
    return () => removeEventListener('popstate', onPop);
  }, []);

  const byId = useMemo(() => new Map((data?.loops ?? []).map(l => [l.id, l])), [data]);
  const selected = (selectedId && byId.get(selectedId)) || null;

  useEffect(() => {
    setDetail(null);
    if (!selected) return;
    let live = true;
    loadLoop(selected.id).then(d => { if (live) setDetail(d); }, () => {});
    document.title = `${title(selected)}, ${fmtKm(selected.km)} loop · Too Flat`;
    return () => { live = false; };
  }, [selected]);
  useEffect(() => { if (!selected) document.title = 'Too Flat · find a hilly hike near you'; }, [selected]);

  const select = useCallback((id: string | null) => {
    setSelectedId(id);
    setSheet(s => (s === 'closed' ? 'half' : s));
    const url = new URL(location.href);
    url.searchParams.delete('area');
    if (id) url.searchParams.set('loop', id); else url.searchParams.delete('loop');
    history.pushState(null, '', url);
  }, []);

  // The list: nearest to a located or searched place; otherwise the loops on the visible map,
  // steepest first, or the nearest to the map's centre when none are in view.
  const matching = useMemo(() => (data?.loops ?? []).filter(l => {
    const [lo, hi] = LEN[filters.len];
    return l.km >= lo && l.km < hi && l.gain_per_km >= Number(filters.climb || 0);
  }), [data, filters]);
  const { list, mode } = useMemo(() => {
    const near = (p: LngLat) => matching.map(l => ({ l, d: distanceKm(p, l.start) })).sort((a, b) => a.d - b.d);
    if (here) return { list: near(here.at), mode: 'near' as const };
    if (view) {
      const [w, s, e, n] = view;
      const inView = matching.filter(l => l.start[0] >= w && l.start[0] <= e && l.start[1] >= s && l.start[1] <= n);
      if (inView.length) return { list: inView.sort((a, b) => b.gain_per_km - a.gain_per_km).map(l => ({ l, d: null })), mode: 'view' as const };
      return { list: near([(w + e) / 2, (s + n) / 2]).map(x => ({ l: x.l, d: null })), mode: 'centre' as const };
    }
    return { list: [...matching].sort((a, b) => b.gain_per_km - a.gain_per_km).map(l => ({ l, d: null })), mode: 'all' as const };
  }, [matching, here, view]);

  const goTo = (h: Here) => {
    setHere(h); select(null);
    const near = [...(data?.loops ?? [])].sort((a, b) => distanceKm(h.at, a.start) - distanceKm(h.at, b.start)).slice(0, 3);
    setFocus({ key: Date.now(), bounds: boxAround([h.at, ...near.map(l => l.start)]) });
  };

  const locate = () => {
    if (!('geolocation' in navigator)) { setLocating('failed'); return; }
    setLocating('asking');
    // asked only on this tap; the position stays in memory and is never sent anywhere
    navigator.geolocation.getCurrentPosition(p => {
      setLocating('idle');
      goTo({ at: [p.coords.longitude, p.coords.latitude], label: 'you', mine: true });
    }, e => setLocating(e.code === e.PERMISSION_DENIED ? 'denied' : 'failed'), { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 });
  };

  const search = async (q: string) => {
    const t = fold(q);
    if (!t) return;
    // a city or hill area we have needs no lookup
    const area = data?.areas.find(a => fold(a.title) === t);
    if (area) { setHere(null); select(null); setFocus({ bounds: area.bounds, key: Date.now() }); setSearching('idle'); return; }
    setSearching('busy');
    try {
      const hit = await geocode(q.trim());
      if (!hit) { setSearching('none'); return; }
      setSearching('idle');
      goTo({ ...hit, mine: false });
    } catch { setSearching('failed'); }
  };

  if (error) return <main className="fatal"><h1>Too Flat</h1><p>The loops could not be loaded. Try again in a minute.</p></main>;

  return (
    <div className="app">
      <header className="bar">
        <a className="brand" href="/" aria-label="Too Flat, start again" onClick={e => { e.preventDefault(); select(null); setHere(null); }}>
          <Logo />
        </a>
      </header>
      {data && <MapView areas={data.areas} loops={data.loops} selected={selected} detail={detail} hovered={hovered}
        me={here?.at ?? null} focus={focus} sheet={sheet} onSelect={select} onHover={setHovered} onView={setView} />}
      <section ref={panelRef} className={`panel ${sheet}`} aria-label={selected ? title(selected) : 'Find a loop'}>
        <Grip sheet={sheet} onChange={setSheet} />
        <div className="scroll" ref={scroller}>
          {selected
            ? <Detail loop={selected} detail={detail} away={here ? distanceKm(here.at, selected.start) : null} onBack={() => select(null)} />
            : <Finder data={data} list={list} mode={mode} here={here} locating={locating} searching={searching} filters={filters}
                hovered={hovered} onLocate={locate} onSearch={search} onFilters={setFilters} onClear={() => setHere(null)}
                onPick={select} onHover={setHovered} />}
        </div>
      </section>
    </div>
  );
}

function Finder({ data, list, mode, here, locating, searching, filters, hovered, onLocate, onSearch, onFilters, onClear, onPick, onHover }: {
  data: Index | null; list: { l: Loop; d: number | null }[]; mode: 'near' | 'view' | 'centre' | 'all'; here: Here | null;
  locating: Locating; searching: Searching; filters: Filters; hovered: string | null;
  onLocate: () => void; onSearch: (q: string) => void; onFilters: (f: Filters) => void; onClear: () => void;
  onPick: (id: string) => void; onHover: (id: string | null) => void;
}) {
  const [q, setQ] = useState('');
  // more than about an hour's drive to the nearest loop: offer to ask for the area up front
  const far = !!here && (list[0]?.d ?? Infinity) > FAR_KM;
  // places we already have, suggested while typing (no lookup needed)
  const places = useMemo(() => {
    const names = new Map<string, string>();
    for (const a of data?.areas ?? []) names.set(fold(a.title), a.title);
    return [...names.values()];
  }, [data]);
  const sugg = q.trim().length >= 2 ? places.filter(p => fold(p).startsWith(fold(q)) && fold(p) !== fold(q)).slice(0, 4) : [];
  const head = mode === 'near' ? (here?.mine ? 'Nearest to you' : `Nearest to ${here?.label}`)
    : mode === 'view' ? `${list.length} on this map` : mode === 'centre' ? 'Nearest to this map' : 'Steepest loops';
  return (
    <>
      <h1>Let’s find a hilly hike near you</h1>
      <div className="cta">
        <button type="button" className="btn primary" onClick={onLocate} disabled={locating === 'asking'}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
          {locating === 'asking' ? 'Finding you…' : here?.mine ? 'Update my location' : 'Use my location'}
        </button>
        <form className="find" role="search" onSubmit={e => { e.preventDefault(); onSearch(q); }}>
          <label className="sr" htmlFor="place">Town, city or postcode</label>
          <input id="place" type="search" placeholder="Or a town or city" value={q} onChange={e => setQ(e.target.value)}
            autoComplete="off" enterKeyHint="search" />
          <button type="submit" className="go" aria-label="Search" disabled={searching === 'busy'}>
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="11" cy="11" r="6.5" /><path d="M16 16l4.5 4.5" /></svg>
          </button>
        </form>
        {sugg.length > 0 && <div className="sugg">{sugg.map(p => (
          <button key={p} type="button" className="chip" onClick={() => { setQ(p); onSearch(p); }}>{p}</button>))}</div>}
      </div>
      {locating === 'denied' && <p className="note" role="status">Location is blocked for this site. Search for a place instead, or allow location in your browser settings.</p>}
      {locating === 'failed' && <p className="note" role="status">Your location could not be found. Search for a place instead.</p>}
      {searching === 'none' && <p className="note" role="status">No place found for “{q}”.</p>}
      {searching === 'failed' && <p className="note" role="status">Search is not working right now. Try again, or move the map.</p>}
      <div className="filters">
        <label className="sr" htmlFor="f-len">Length</label>
        <select id="f-len" value={filters.len} onChange={e => onFilters({ ...filters, len: e.target.value as Filters['len'] })}>
          <option value="">Any length</option><option value="short">Under 15 km</option><option value="mid">15–25 km</option><option value="long">Over 25 km</option>
        </select>
        <label className="sr" htmlFor="f-climb">Climbing</label>
        <select id="f-climb" value={filters.climb} onChange={e => onFilters({ ...filters, climb: e.target.value as Filters['climb'] })}>
          <option value="">Any climbing</option><option value="30">30+ m per km</option><option value="40">40+ m per km</option>
        </select>
      </div>
      <h2 className="listhead">{head}{here && <button type="button" className="clear" onClick={() => { setQ(''); onClear(); }}>Clear</button>}</h2>
      {far && <RequestArea me={here?.mine ? here.at : null} far />}
      {list.length === 0 && <p className="note" role="status">No loops match these filters.</p>}
      <ol className="loops">
        {list.map(({ l, d }) => (
          <li key={l.id}>
            <button type="button" className={`card${hovered === l.id ? ' hot' : ''}`} onClick={() => onPick(l.id)}
              onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(l.id)} onBlur={() => onHover(null)}>
              <span className="pvbox"><Preview loop={l} relief={l.relief ? data?.reliefs[l.relief] : undefined} /><span className="tag">↑ {l.gain} m</span></span>
              <span className="body">
                <span className="name">{title(l)}</span>
                <span className="meta"><StartIcon kind={l.kind} />{d !== null ? fmtAway(d) : l.name}</span>
                <span className="nums"><b>{fmtKm(l.km)}</b><b>{Math.round(l.gain_per_km)} m per km</b></span>
              </span>
            </button>
          </li>
        ))}
      </ol>
      {!far && <RequestArea me={here?.mine ? here.at : null} far={false} />}
      <p className="fine">Elevation: Environment Agency LIDAR and OS Terrain 50 (© Crown copyright) for the search; Mapzen terrain tiles for the map. Paths © OpenStreetMap contributors. Place search: Photon, OpenStreetMap data.</p>
    </>
  );
}

function Detail({ loop, detail, away, onBack }: { loop: Loop; detail: LoopDetail | null; away: number | null; onBack: () => void }) {
  const [copied, setCopied] = useState(false);
  const share = async () => {
    const url = location.href;
    try {
      if (navigator.share) await navigator.share({ title: `${title(loop)} · Too Flat`, url });
      else { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 2000); }
    } catch { /* the share sheet was closed */ }
  };
  return (
    <article className="detail">
      <button type="button" className="back" onClick={onBack}>← All loops</button>
      <span className="tag">↑ {loop.gain} m of climbing</span>
      <h1>{title(loop)}</h1>
      <p className="lede start"><StartIcon kind={loop.kind} />{loop.name}{away !== null ? ` · ${fmtAway(away)}` : ''}</p>
      <dl className="stats">
        <div><dt>Length</dt><dd>{fmtKm(loop.km)}</dd></div>
        <div><dt>Climbing</dt><dd>{loop.gain} m</dd></div>
        <div><dt>Per km</dt><dd>{Math.round(loop.gain_per_km)} m</dd></div>
      </dl>
      <div className="actions">
        {loop.gpx && <a className="btn primary wide" href={`/${loop.gpx}`} download>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg>
          Download GPX</a>}
        <a className="btn" href={`https://www.google.com/maps/dir/?api=1&destination=${loop.start[1]},${loop.start[0]}`} target="_blank" rel="noopener">Directions to start</a>
        <button type="button" className="btn" onClick={share}>{copied ? 'Link copied' : 'Share'}</button>
      </div>
      {detail ? <Profile ele={detail.ele} km={loop.km} /> : <div className="profile placeholder" aria-hidden="true" />}
      <ReportLoop key={loop.id} loopId={loop.id} />
    </article>
  );
}

// Dragging the phone sheet. The stops match the CSS: full at 0, half leaves 52dvh showing,
// closed leaves just the tab. The sheet follows the finger and settles on the nearest stop, or
// carries on to the next one when flicked.
type Drag = { y: number; t: number; base: number; stops: Record<Sheet, number>; panel: HTMLElement };
const ORDER: Sheet[] = ['full', 'half', 'closed'];

function startDrag(panel: HTMLElement, sheet: Sheet, y: number, t: number): Drag {
  const h = panel.offsetHeight, tab = panel.querySelector<HTMLElement>('.grip')?.offsetHeight ?? 44;
  const stops = { full: 0, half: Math.max(0, h - innerHeight * 0.52), closed: h - tab - 8 };
  return { y, t, base: stops[sheet], stops, panel };
}
function moveDrag(d: Drag, y: number) {
  d.panel.style.transition = 'none';
  d.panel.style.translate = `0 ${Math.min(d.stops.closed, Math.max(0, d.base + y - d.y))}px`;
}
function endDrag(d: Drag, y: number, t: number): Sheet {
  const dy = y - d.y, v = dy / Math.max(1, t - d.t), pos = d.base + dy;
  d.panel.style.transition = '';
  d.panel.style.translate = '';
  const nearest = (c: Sheet[]) => c.reduce((a, b) => (Math.abs(d.stops[b] - pos) < Math.abs(d.stops[a] - pos) ? b : a));
  const ahead = ORDER.filter(k => (v < 0 ? d.stops[k] < pos : d.stops[k] > pos));
  return Math.abs(v) > 0.5 && ahead.length ? nearest(ahead) : nearest(ORDER);
}

// Touch anywhere on the sheet drags it (Arwin, 23 Dec), except where the list should scroll:
// when the sheet is full, a drag scrolls the list, and only pulls the sheet down from the top.
// Touch events, because only a non-passive touchmove can stop the browser's own scrolling.
function useSheetTouch(panel: React.RefObject<HTMLElement | null>, sheet: Sheet, onChange: (s: Sheet) => void) {
  const live = useRef({ sheet, onChange });
  live.current = { sheet, onChange };
  useEffect(() => {
    const el = panel.current;
    if (!el) return;
    let start: { y: number; t: number; scroll: HTMLElement | null } | null = null;
    let drag: Drag | null = null;
    const onStart = (e: TouchEvent) => {
      if (e.touches.length !== 1 || !isSheet()) { start = null; return; }
      start = { y: e.touches[0].clientY, t: e.timeStamp, scroll: el.querySelector('.scroll') };
      drag = null;
    };
    const onMove = (e: TouchEvent) => {
      if (!start) return;
      const y = e.touches[0].clientY, dy = y - start.y;
      if (!drag) {
        if (Math.abs(dy) < 8) return;
        const atTop = (start.scroll?.scrollTop ?? 0) <= 0;
        if (live.current.sheet === 'full' && !(atTop && dy > 0)) { start = null; return; } // let the list scroll
        drag = startDrag(el, live.current.sheet, start.y, start.t);
      }
      e.preventDefault();
      moveDrag(drag, y);
    };
    const onEnd = (e: TouchEvent) => {
      if (drag) live.current.onChange(endDrag(drag, e.changedTouches[0].clientY, e.timeStamp));
      start = null; drag = null;
    };
    el.addEventListener('touchstart', onStart, { passive: true });
    el.addEventListener('touchmove', onMove, { passive: false });
    el.addEventListener('touchend', onEnd);
    el.addEventListener('touchcancel', onEnd);
    return () => {
      el.removeEventListener('touchstart', onStart);
      el.removeEventListener('touchmove', onMove);
      el.removeEventListener('touchend', onEnd);
      el.removeEventListener('touchcancel', onEnd);
    };
  }, [panel]);
}

// The pull tab: a tap toggles the sheet; with a mouse it can be dragged too (touch is handled
// for the whole sheet above).
function Grip({ sheet, onChange }: { sheet: Sheet; onChange: (s: Sheet) => void }) {
  const drag = useRef<Drag | null>(null);
  const dragged = useRef(false);
  const down = (e: React.PointerEvent<HTMLButtonElement>) => {
    const panel = e.currentTarget.closest<HTMLElement>('.panel');
    dragged.current = false; // a drag swallows only its own click, never the next tap
    if (!panel || e.pointerType !== 'mouse' || e.button > 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = startDrag(panel, sheet, e.clientY, e.timeStamp);
  };
  const move = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d || (!dragged.current && Math.abs(e.clientY - d.y) < 6)) return;
    dragged.current = true;
    moveDrag(d, e.clientY);
  };
  const up = (e: React.PointerEvent) => {
    const d = drag.current;
    drag.current = null;
    if (d && dragged.current) onChange(endDrag(d, e.clientY, e.timeStamp));
  };
  const label = sheet === 'closed' ? 'Show the list' : sheet === 'half' ? 'Hide the list' : 'Show more map';
  return (
    <button type="button" className="grip" aria-expanded={sheet !== 'closed'}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onClick={() => { if (dragged.current) dragged.current = false; else onChange(sheet === 'closed' ? 'half' : sheet === 'half' ? 'closed' : 'half'); }}>
      <span aria-hidden="true" /><span className="sr">{label}</span>
    </button>
  );
}
