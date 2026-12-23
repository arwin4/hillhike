import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MapView from './MapView';
import Profile from './Profile';
import Preview from './Preview';
import Logo from './Logo';
import { fmtAway, fmtDist, fmtRate, fmtUp, roundDist, fmtAtLeast, setUnits, unitDist, useUnits } from './units';
import PlaceSearch, { type Place } from './PlaceSearch';
import StartIcon from './StartIcon';
import { ReportLoop, RequestArea } from './Feedback';
import { SETS, coverageReady, covers, findLoops, loopFromShareId, shareId, toGpx, type FoundLoop, type Progress } from './search';
import { distanceKm, isSheet, loadIndex, loadLoop, type Index, type Loop, type LoopDetail, type LngLat, type Relief } from './data';

type Locating = 'idle' | 'asking' | 'denied' | 'failed';
// where the list measures from: the visitor's own position, or a place they searched for
type Here = { at: LngLat; label: string; mine: boolean };
type Filters = { len: '' | 'u10' | '10-15' | '15-25' | 'o25'; climb: '' | '30' | '40' };

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
export type Sheet = 'full' | 'half' | 'closed';

const loopFromUrl = () => new URLSearchParams(location.search).get('loop');
const areaFromUrl = () => new URLSearchParams(location.search).get('area');
// the byline names the hill area; the start's own name (often a car park) says little
const title = (l: Loop) => l.region;
const FAR_KM = 80;
const LEN: Record<Filters['len'], [number, number]> = { '': [0, 1e9], u10: [0, 10], '10-15': [10, 15], '15-25': [15, 25], o25: [25, 1e9] };
const lenLabel = (k: Exclude<Filters['len'], ''>) => { const [lo, hi] = LEN[k], u = fmtDist(1).split(' ')[1];
  return lo === 0 ? `Under ${roundDist(hi)} ${u}` : hi > 1e8 ? `Over ${roundDist(lo)} ${u}` : `${roundDist(lo)}–${roundDist(hi)} ${u}`; };
const LENS = ['u10', '10-15', '15-25', 'o25'] as const;
// lengths for a search on the device (made loops are 5–30 km)
// where a made loop starts, in the words and signs of the precomputed loops
const startOf = (l: FoundLoop) => ({
  kind: l.startKind === 'parking' ? 'car park' : l.startKind === 'station' ? 'station' : '',
  name: l.startName || (l.startKind === 'parking' ? 'Car park' : l.startKind === 'station' ? 'Station' : l.startKind === 'point' ? 'Your start point' : 'Path junction'),
});
export type Spec = { len: 'short' | 'mid' | 'long'; climb: '' | '30' | '40'; exact: boolean };
const SPEC_KM: Record<Spec['len'], [number, number]> = { short: [5, 10], mid: [10, 20], long: [20, 30] };
// the generate step starts from the list's filters, but changing it never changes them
const specFrom = (f: Filters): Spec => ({ len: f.len === 'u10' ? 'short' : f.len === 'o25' ? 'long' : 'mid', climb: f.climb, exact: false });

const boxAround = (pts: LngLat[]): [LngLat, LngLat] => [
  [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1]))],
  [Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]];

export default function App() {
  useUnits(); // a unit switch redraws every number
  const [data, setData] = useState<Index | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(loopFromUrl);
  const [detail, setDetail] = useState<LoopDetail | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [here, setHere] = useState<Here | null>(null);
  const [locating, setLocating] = useState<Locating>('idle');
  const [filters, setFilters] = useState<Filters>({ len: '', climb: '' });
  const [view, setView] = useState<[number, number, number, number] | null>(null);
  const [focus, setFocus] = useState<{ bounds: [LngLat, LngLat]; key: number } | null>(null);
  const [sheet, setSheet] = useState<Sheet>('half');
  // loops made on this device from a chosen spot, where the map data for that is published
  const [found, setFound] = useState<FoundLoop[]>([]);
  const [making, setMaking] = useState<(Progress & { from: string; kept: number }) | null>(null);
  const [flow, setFlow] = useState<'find' | 'make'>('find');
  const [spec, setSpec] = useState<Spec>({ len: 'mid', climb: '', exact: false });
  const [shared, setShared] = useState<'idle' | 'busy' | 'gone'>('idle');
  const [coverReady, setCoverReady] = useState(false);
  const makeAbort = useRef<AbortController | null>(null);
  useEffect(() => { coverageReady.then(() => setCoverReady(true)); }, []);
  // the outer box of the areas where new loops can be made, for "Show where"
  const [coverBox, setCoverBox] = useState<[LngLat, LngLat] | null>(null);
  useEffect(() => {
    Promise.all(SETS.map(n => fetch(`/tiles/${n}/index.json`).then(r => (r.ok ? r.json() : null), () => null))).then(all => {
      const rs = all.filter(Boolean).map(j => j.region as number[]); // [s, w, n, e]
      if (rs.length) setCoverBox([[Math.min(...rs.map(r => r[1])), Math.min(...rs.map(r => r[0]))], [Math.max(...rs.map(r => r[3])), Math.max(...rs.map(r => r[2]))]]);
    });
  }, []);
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
  // the same for loops being made: their heading goes to the top of the panel
  const makingNow = !!making;
  useEffect(() => {
    const box = scroller.current, head = box?.querySelector<HTMLElement>('.listhead.making');
    if (makingNow && box && head) box.scrollTo({ top: box.scrollTop + head.getBoundingClientRect().top - box.getBoundingClientRect().top - 8, behavior: 'smooth' });
  }, [makingNow]);

  useEffect(() => { loadIndex().then(setData, e => setError(String(e))); }, []);
  // a shared area link (?area=london, where the old area pages now redirect) opens on that area
  useEffect(() => {
    const a = data?.areas.find(x => x.id === areaFromUrl());
    if (a && !selectedId) setFocus({ bounds: a.bounds, key: Date.now() });
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const id = loopFromUrl();
    if (!id?.startsWith('r-')) return;
    setShared('busy');
    // rebuilt from its recipe while the data is unchanged, else drawn from the route copy in the link
    loopFromShareId(id).then(l => {
      if (!l) { setShared('gone'); return; }
      setFound(f => [...f, { ...l, id, region: 'Shared loop', ...(l.fromLink ? { kind: '', name: 'Shared route' } : startOf(l)) }]);
      setShared('idle');
    }, () => setShared('gone'));
  }, []);
  useEffect(() => {
    const onPop = () => setSelectedId(loopFromUrl());
    addEventListener('popstate', onPop);
    return () => removeEventListener('popstate', onPop);
  }, []);

  const allLoops = useMemo(() => [...(data?.loops ?? []), ...found], [data, found]);
  const byId = useMemo(() => new Map<string, Loop>([...(data?.loops ?? []), ...found].map(l => [l.id, l])), [data, found]);
  const selected = (selectedId && byId.get(selectedId)) || null;

  useEffect(() => {
    setDetail(null);
    if (!selected) return;
    let live = true;
    if ('ele' in selected) setDetail({ id: selected.id, line: selected.line, ele: (selected as FoundLoop).ele });
    else loadLoop(selected.id).then(d => { if (live) setDetail(d); }, () => {});
    document.title = `${title(selected)}, ${fmtDist(selected.km)} loop · Too Flat`;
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

  // new loops start from the picked place or your location, else from the middle of the visible map
  const origin: Here | null = here ?? (view ? { at: [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2], label: 'the map’s centre', mine: false } : null);
  // an exact start is a pin on the map: it starts on the origin, and a tap or a drag moves it
  const [pin, setPin] = useState<LngLat | null>(null);
  const exactOn = flow === 'make' && spec.exact && !selected;
  useEffect(() => { if (exactOn && !pin && origin) setPin(origin.at); }, [exactOn]); // eslint-disable-line react-hooks/exhaustive-deps
  const start: Here | null = exactOn && pin ? { at: pin, label: 'your start point', mine: false } : origin;
  const makeState = !coverReady || !start ? 'wait' : covers(start.at[1], start.at[0]) ? 'ok' : 'outside';
  const make = () => {
    if (!start || makeState !== 'ok') return;
    const here = start, exact = exactOn; // fixed for this run, even if the map moves
    makeAbort.current?.abort();
    const ctl = new AbortController(), from = here.mine ? 'you' : here.label, [minKm, maxKm] = SPEC_KM[spec.len], climb = Number(spec.climb || 0);
    makeAbort.current = ctl;
    setFound([]);
    setMaking({ tried: 0, found: 0, rejected: { paved: 0, length: 0, reuse: 0, 'no route': 0 }, done: false, from, kept: 0 });
    // the search has no climbing target: loops below the chosen climbing are skipped, and the search
    // keeps going until five pass or it runs out of tries or time
    let kept = 0;
    findLoops({ lat: here.at[1], lon: here.at[0], minKm, maxKm, exact, want: climb ? 40 : 5, maxTries: climb ? 80 : 40 }, l => {
      if (l.gain_per_km < climb) return;
      kept++;
      const name = here.mine ? `New loop ${kept} near you` : exact || here.label.startsWith('the map') ? `New loop ${kept}` : `New loop ${kept} near ${here.label}`;
      setFound(f => [...f, { ...l, id: shareId(l), region: name, ...startOf(l) }]);
      if (kept >= 5) ctl.abort();
    }, ctl.signal, p => { if (makeAbort.current === ctl) setMaking({ ...p, from, kept, done: p.done || kept >= 5 }); })
      .then(() => { if (makeAbort.current === ctl) setMaking(m => m && { ...m, kept, done: true }); },
        () => { if (makeAbort.current === ctl) setMaking(m => m && { ...m, kept, done: true }); });
  };
  const stopMaking = () => { makeAbort.current?.abort(); makeAbort.current = null; setMaking(null); setFound(f => f.filter(l => l.id === selectedId)); };

  const goTo = (h: Here) => {
    stopMaking();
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

  const pickPlace = (p: Place) => {
    if (isSheet()) setSheet('half'); // show the map and the nearest loops together
    if (p.area) { setHere(null); select(null); setFocus({ bounds: p.area.bounds, key: Date.now() }); return; }
    goTo({ at: p.at, label: p.label, mine: false });
  };

  if (error) return <main className="fatal"><h1>Too Flat</h1><p>The loops could not be loaded. Try again in a minute.</p></main>;

  return (
    <div className="app">
      <header className="bar">
        <a className="brand" href="/" aria-label="Too Flat, start again" onClick={e => { e.preventDefault(); select(null); setHere(null); }}>
          <Logo />
        </a>
        <UnitToggle />
      </header>
      {data && <MapView areas={data.areas} loops={allLoops} selected={selected} detail={detail} hovered={hovered}
        me={here?.at ?? null} focus={focus} sheet={sheet} onSelect={select} onHover={setHovered} onView={setView}
        pin={exactOn ? pin : null} onPin={exactOn && !making ? setPin : undefined} />}
      <section ref={panelRef} className={`panel ${sheet}`} aria-label={selected ? title(selected) : 'Find a loop'}>
        <Grip sheet={sheet} onChange={setSheet} />
        <div className="scroll" ref={scroller}>
          {selected
            ? <Detail loop={selected} detail={detail} away={here ? distanceKm(here.at, selected.start) : null} reliefs={data?.reliefs} onBack={() => select(null)} />
            : flow === 'make'
            ? <MakeFlow origin={origin} makeState={makeState} spec={spec} onSpec={s => { if (s.exact && !spec.exact && isSheet()) setSheet('half'); setSpec(s); }} making={making} found={found} reliefs={data?.reliefs}
                hovered={hovered} onPick={select} onHover={setHovered} onMake={make} onStop={() => { makeAbort.current?.abort(); makeAbort.current = null; setMaking(m => m && { ...m, done: true }); }}
                onAgain={() => { stopMaking(); }} onBack={() => { stopMaking(); setFlow('find'); }}
                onShowWhere={coverBox ? () => { setHere(null); if (isSheet()) setSheet('half'); setFocus({ bounds: coverBox, key: Date.now() }); } : undefined} />
            : <Finder data={data} list={list} mode={mode} here={here} locating={locating} filters={filters} bias={view ? [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2] : null}
                hovered={hovered} onLocate={locate} onPlace={pickPlace} onSearchFocus={() => { if (isSheet()) setSheet('full'); }} onFilters={setFilters} onClear={() => { stopMaking(); setHere(null); }}
                onOpenMake={() => { setSpec(specFrom(filters)); setFlow('make'); scroller.current?.scrollTo({ top: 0 }); }} shared={shared}
                onPick={select} onHover={setHovered} />}
        </div>
      </section>
    </div>
  );
}

function Finder({ data, list, mode, here, locating, filters, bias, hovered, onLocate, onPlace, onSearchFocus, onFilters, onClear, onPick, onHover,
  onOpenMake, shared }: {
  data: Index | null; list: { l: Loop; d: number | null }[]; mode: 'near' | 'view' | 'centre' | 'all'; here: Here | null;
  locating: Locating; filters: Filters; bias: LngLat | null; hovered: string | null;
  onLocate: () => void; onPlace: (p: Place) => void; onSearchFocus: () => void; onFilters: (f: Filters) => void; onClear: () => void;
  onPick: (id: string) => void; onHover: (id: string | null) => void;
  onOpenMake: () => void; shared: 'idle' | 'busy' | 'gone';
}) {
  const card = (l: Loop, d: number | null) => <LoopCard key={l.id} l={l} d={d} relief={l.relief ? data?.reliefs[l.relief] : undefined} hot={hovered === l.id} onPick={onPick} onHover={onHover} />;
  // more than about an hour's drive to the nearest loop: offer to ask for the area up front
  const far = !!here && (list[0]?.d ?? Infinity) > FAR_KM;
  const head = mode === 'near' ? (here?.mine ? 'Nearest to you' : `Nearest to ${here?.label}`)
    : mode === 'view' ? `${list.length} on this map` : mode === 'centre' ? 'Nearest to this map' : 'Steepest loops';
  return (
    <>
      <h1>Let’s find a hilly hike near you</h1>
      {/* one control for where: type a place, or tap Near me */}
      {data && <PlaceSearch areas={data.areas} loops={data.loops} bias={bias} onPick={onPlace} onFocus={onSearchFocus}>
        <button type="button" className="near" onClick={onLocate} disabled={locating === 'asking'}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
          {locating === 'asking' ? 'Finding…' : 'Near me'}
        </button>
      </PlaceSearch>}
      <div className="filters">
        <label className="sr" htmlFor="f-len">Length</label>
        <select id="f-len" value={filters.len} onChange={e => onFilters({ ...filters, len: e.target.value as Filters['len'] })}>
          <option value="">Length</option>
          {/* only the lengths some loop has, so no choice leads to an empty list */}
          {LENS.filter(k => data?.loops.some(l => l.km >= LEN[k][0] && l.km < LEN[k][1])).map(k => <option key={k} value={k}>{lenLabel(k)}</option>)}
        </select>
        <label className="sr" htmlFor="f-climb">Climbing</label>
        <select id="f-climb" value={filters.climb} onChange={e => onFilters({ ...filters, climb: e.target.value as Filters['climb'] })}>
          <option value="">Climbing</option><option value="30">{fmtAtLeast(30)}</option><option value="40">{fmtAtLeast(40)}</option>
        </select>
      </div>
      {locating === 'denied' && <p className="note" role="status">Location is blocked for this site. Search for a place instead, or allow location in your browser settings.</p>}
      {locating === 'failed' && <p className="note" role="status">Your location could not be found. Search for a place instead.</p>}
      {shared === 'busy' && <p className="note" role="status">Rebuilding the shared loop…</p>}
      {shared === 'gone' && <p className="note" role="status">This shared loop can’t be rebuilt any more: the map data has been updated since.</p>}
      {/* making new loops is its own short flow; this opens it */}
      <button type="button" className="btn wide make" onClick={onOpenMake}>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14" /></svg>
        Make new loops</button>
      <h2 className="listhead">{head}{here && <button type="button" className="clear" onClick={onClear}>Clear</button>}</h2>
      {far && <RequestArea me={here?.mine ? here.at : null} far />}
      {list.length === 0 && <p className="note" role="status">No loops match these filters.</p>}
      <ol className="loops">{list.map(({ l, d }) => card(l, d))}</ol>
      {!far && <RequestArea me={here?.mine ? here.at : null} far={false} />}
      <p className="fine">Elevation: Environment Agency LIDAR and OS Terrain 50 (© Crown copyright) for the search; Mapzen terrain tiles for the map. Paths © OpenStreetMap contributors. Place search: Photon, OpenStreetMap data.</p>
    </>
  );
}

function LoopCard({ l, d, relief, hot, onPick, onHover }: { l: Loop; d: number | null; relief?: Relief; hot: boolean; onPick: (id: string) => void; onHover: (id: string | null) => void }) {
  return (
    <li>
      <button type="button" className={`card${hot ? ' hot' : ''}`} onClick={() => onPick(l.id)}
        onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(l.id)} onBlur={() => onHover(null)}>
        <span className="pvbox"><Preview loop={l} relief={relief} /><span className="tag">↑ {fmtUp(l.gain)}</span></span>
        <span className="body">
          <span className="name">{title(l)}</span>
          <span className="meta"><StartIcon kind={l.kind} />{'startKm' in l ? ((l as FoundLoop).startKm < 0.1 ? l.name : `${l.name} · ${fmtAway((l as FoundLoop).startKm)}`) : d !== null ? fmtAway(d) : l.name}</span>
          <span className="nums"><b>{fmtDist(l.km)}</b><b>{fmtRate(l.gain_per_km)}</b></span>
        </span>
      </button>
    </li>
  );
}

// Making new loops on this device: its own short flow. Where from, how long, how hilly, then the
// loops as they come. The choices start from the list's filters but never change them.
function MakeFlow({ origin, makeState, spec, onSpec, making, found, reliefs, hovered, onPick, onHover, onMake, onStop, onAgain, onBack, onShowWhere }: {
  origin: Here | null; makeState: 'wait' | 'ok' | 'outside'; spec: Spec; onSpec: (s: Spec) => void;
  making: (Progress & { from: string; kept: number }) | null; found: FoundLoop[]; reliefs?: Index['reliefs'];
  hovered: string | null; onPick: (id: string) => void; onHover: (id: string | null) => void;
  onMake: () => void; onStop: () => void; onAgain: () => void; onBack: () => void; onShowWhere?: () => void;
}) {
  useUnits();
  const made = found.filter(l => l.region !== 'Shared loop');
  const choice = <K extends keyof Spec>(k: K, opts: [Spec[K], string][], legend: string) => (
    <fieldset className="choice" disabled={!!making}>
      <legend>{legend}</legend>
      {opts.map(([v, t]) => (
        <label key={String(v) || 'any'}><input type="radio" name={k} value={String(v)} checked={spec[k] === v} onChange={() => onSpec({ ...spec, [k]: v })} /><span>{t}</span></label>
      ))}
    </fieldset>
  );
  const km = (k: Spec['len']) => `${roundDist(SPEC_KM[k][0])}–${roundDist(SPEC_KM[k][1])} ${unitDist()}`;
  const r = making?.rejected;
  const why = !r ? '' : r.paved > 0 && r.paved >= Math.max(r.length, r.reuse) ? 'No loop with under 10% tarmac from here. Try a spot nearer the hills.'
    : spec.climb && making && making.found > made.length ? 'Loops from here are flatter than that. Try less climbing or a spot nearer the hills.'
    : r.length > r.reuse ? 'No loop of this length from here. Try another length.' : 'No loop from here. Try a spot nearer the hills.';
  return (
    <article className="flow">
      <button type="button" className="back" onClick={onBack}>← All loops</button>
      <h1>Make new loops</h1>
      {choice('exact', [[false, origin ? `Around ${origin.mine ? 'you' : origin.label}` : 'Around here'], [true, 'Exact spot']], 'Start')}
      {spec.exact && !making && <p className="note small" id="make-pin">Tap or drag the pin on the map.</p>}
      {makeState === 'outside' && <p className="note small where" id="make-where">Not here yet: only inside the shaded area.
        {onShowWhere && <button type="button" className="linkish" onClick={onShowWhere}>Show where</button>}</p>}
      {choice('len', [['short', `Short · ${km('short')}`], ['mid', `Medium · ${km('mid')}`], ['long', `Long · ${km('long')}`]], 'Length')}
      {choice('climb', [['', 'Any'], ['30', fmtAtLeast(30)], ['40', fmtAtLeast(40)]], 'Climbing')}
      {!making && <button type="button" className="btn primary wide" onClick={onMake} disabled={makeState !== 'ok'} aria-describedby={makeState === 'outside' ? 'make-where' : undefined}>Make loops</button>}
      {making && <>
        <h2 className="listhead making" aria-live="polite">{making.done ? `${made.length} new loop${made.length === 1 ? '' : 's'}` : `Making loops… ${made.length} so far`}
          {making.done ? <button type="button" className="clear" onClick={onAgain}>Change</button> : <button type="button" className="clear" onClick={onStop}>Stop</button>}</h2>
        {making.fellBack && <p className="note small" role="status">Nothing from that exact spot. These start nearby.</p>}
        {making.done && !made.length && <p className="note" role="status">{why}</p>}
        {!!made.length && <ol className="loops">{made.map(l => <LoopCard key={l.id} l={l} d={null} relief={l.relief ? reliefs?.[l.relief] : undefined} hot={hovered === l.id} onPick={onPick} onHover={onHover} />)}</ol>}
      </>}
    </article>
  );
}

function UnitToggle() {
  const u = useUnits();
  return (
    <span className="units" role="group" aria-label="Units">
      <button type="button" aria-pressed={u === 'metric'} onClick={() => setUnits('metric')}>km</button>
      <button type="button" aria-pressed={u === 'imperial'} onClick={() => setUnits('imperial')}>mi</button>
    </span>
  );
}

function Detail({ loop, detail, away, reliefs, onBack }: { loop: Loop; detail: LoopDetail | null; away: number | null; reliefs?: Index['reliefs']; onBack: () => void }) {
  const [copied, setCopied] = useState(false);
  // a loop made on this device has no file on the server: build it here
  const gpx = useMemo(() => 'ele' in loop ? URL.createObjectURL(new Blob([toGpx(loop as FoundLoop)], { type: 'application/gpx+xml' }))
    : loop.gpx ? `/${loop.gpx}` : null, [loop]);
  useEffect(() => () => { if (gpx?.startsWith('blob:')) URL.revokeObjectURL(gpx); }, [gpx]);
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
      <span className="tag">↑ {fmtUp(loop.gain)} of climbing</span>
      <h1>{title(loop)}</h1>
      <p className="lede start"><StartIcon kind={loop.kind} />{loop.name}{away !== null ? ` · ${fmtAway(away)}` : ''}</p>
      <dl className="stats">
        <div><dt>Length</dt><dd>{fmtDist(loop.km)}</dd></div>
        <div><dt>Climbing</dt><dd>{fmtUp(loop.gain)}</dd></div>
        <div><dt>Steepness</dt><dd>{fmtRate(loop.gain_per_km)}</dd></div>
      </dl>
      <div className="actions">
        {gpx && <a className="btn primary wide" href={gpx} download={'ele' in loop ? `too-flat-${Math.round(loop.km)}km.gpx` : true}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg>
          Download GPX</a>}
        <a className="btn" href={`https://www.google.com/maps/dir/?api=1&destination=${loop.start[1]},${loop.start[0]}`} target="_blank" rel="noopener">Directions to start</a>
        <button type="button" className="btn" onClick={share}>{copied ? 'Link copied' : 'Share'}</button>
      </div>
      {/* the small map stays in the panel: it shows the whole loop at a glance beside the big map */}
      <div className="pvbox detail-pv"><Preview loop={loop} relief={loop.relief ? reliefs?.[loop.relief] : undefined} wide={560} /></div>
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
