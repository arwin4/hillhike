import './App.css';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MapView, { hasSatellite, STEEP_ZOOM, type Layer } from './components/MapView';
import LayerSwitch from './components/LayerSwitch';
import { hasLaser } from './components/slope';
import Logo from './components/Logo';
import Finder from './components/Finder';
import FilterTag from './components/FilterTag';
import MakeFlow from './components/MakeFlow';
import Detail from './components/Detail';
import UnitToggle from './components/UnitToggle';
import { Grip, useSheetTouch } from './components/Sheet';
import PlaceSearch, { placeNear, type Place } from './components/PlaceSearch';
import { fmtDist, useUnits } from './units';
import { loadMine, minePlaces, saveMine } from './mine';
import { SETS, coverageReady, covers, findLoops, loopFromShareId, shareId, type FoundLoop, type Progress } from './search';
import { areaCentre, distanceKm, isSheet, loadIndex, loadLoop, type Index, type Loop, type LoopDetail, type LngLat } from './data';
import { FAR_KM, LEN, REACH_KM, SPEC_KM, inGrades, areaFromUrl, boxAround, loopFromUrl, specFrom, startOf, title, type Filters, type Here, type Locating, type Sheet, type Spec, topPick, topPickOn } from './model';

export default function App() {
  useUnits(); // a unit switch redraws every number
  const [data, setData] = useState<Index | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(loopFromUrl);
  const [detail, setDetail] = useState<LoopDetail | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [here, setHere] = useState<Here | null>(null);
  const [locating, setLocating] = useState<Locating>('idle');
  const [filters, setFilters] = useState<Filters>({ len: '', climb: [] });
  const [view, setView] = useState<[number, number, number, number] | null>(null);
  const [focus, setFocus] = useState<{ bounds: [LngLat, LngLat]; key: number } | null>(null);
  const [sheet, setSheet] = useState<Sheet>('half');
  // on wide screens the panel can be put away for the whole map (a button, or P); remembered
  // the base map (map or satellite) and the steepness overlay on top of either, both remembered
  const [layer, setLayer] = useState<Layer>(() => (localStorage.getItem('tf-layer') === 'satellite' && hasSatellite ? 'satellite' : 'map'));
  const [steep, setSteep] = useState(() => localStorage.getItem('tf-steep') === '1' || localStorage.getItem('tf-layer') === 'steep');
  useEffect(() => { localStorage.setItem('tf-layer', layer); localStorage.setItem('tf-steep', steep ? '1' : '0'); }, [layer, steep]);
  // steepness is drawn only over laser data; say so where the map's centre has none
  const [coarse, setCoarse] = useState(false);
  const [zoom, setZoom] = useState(0);
  useEffect(() => {
    if (!steep || !view || zoom < STEEP_ZOOM) return;
    let live = true;
    hasLaser([(view[0] + view[2]) / 2, (view[1] + view[3]) / 2]).then(ok => { if (live) setCoarse(!ok); });
    return () => { live = false; };
  }, [steep, view, zoom]);
  const steepNote = zoom < STEEP_ZOOM ? 'Zoom in to see steepness' : coarse ? 'No steepness data here yet' : undefined;
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('tf-panel') === 'hidden');
  useEffect(() => { localStorage.setItem('tf-panel', collapsed ? 'hidden' : 'shown'); }, [collapsed]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key.toLowerCase() !== 'p' || e.ctrlKey || e.metaKey || e.altKey || e.repeat || isSheet()) return;
      const t = e.target as HTMLElement | null;
      if (t?.closest('input, textarea, select, [contenteditable]:not([contenteditable=false])')) return; // typing, not a shortcut
      setCollapsed(c => !c);
    };
    addEventListener('keydown', onKey);
    return () => removeEventListener('keydown', onKey);
  }, []);
  // loops made on this device from a chosen spot, where the map data for that is published
  const [found, setFound] = useState<FoundLoop[]>([]);
  // every hike generated here, kept on the device (Your hikes)
  const [mine, setMine] = useState<FoundLoop[]>(loadMine);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } saveMine(mine); }, [mine]);
  const forget = (id: string) => setMine(m => m.filter(l => l.id !== id));
  const [ping, setPing] = useState(0);
  // loops being made wait here, drawn only as trails on the map, until the search is done
  // (Arwin, 23 Dec: no cards while they are still being made); then they become cards together
  const [drafts, setDrafts] = useState<FoundLoop[]>([]);
  const [making, setMaking] = useState<(Progress & { from: string; kept: number; max: number; at: LngLat }) | null>(null);
  useEffect(() => {
    if (!making?.done || !drafts.length) return;
    setFound(f => [...f, ...drafts]);
    setMine(m => [...m.filter(x => !drafts.some(d => d.id === x.id)), ...drafts]);
    setDrafts([]);
  }, [making?.done, drafts]);
  const [flow, setFlow] = useState<'find' | 'make'>('find');
  const [spec, setSpec] = useState<Spec>({ len: 'mid', climb: [], exact: false });
  const [shared, setShared] = useState<'idle' | 'busy' | 'gone' | 'removed'>('idle');
  const [coverReady, setCoverReady] = useState(false);
  const makeAbort = useRef<AbortController | null>(null);
  useEffect(() => { coverageReady.then(() => setCoverReady(true)); }, []);
  // one box per region where new loops can be made (its offered tiles, else all of them);
  // "Show where" goes to the one nearest the visitor's spot
  const [coverBoxes, setCoverBoxes] = useState<[LngLat, LngLat][]>([]);
  useEffect(() => {
    Promise.all(SETS.map(n => fetch(`/tiles/${n}/index.json`).then(r => (r.ok ? r.json() : null), () => null))).then(all => {
      setCoverBoxes(all.filter(Boolean).map(j => {
        const t = (j.offer ?? j.tiles) as number[][];
        return boxAround(t.flatMap(([i, k]) => [[k * j.tile_dlon, i * j.tile_dlat], [(k + 1) * j.tile_dlon, (i + 1) * j.tile_dlat]] as LngLat[]));
      }));
    });
  }, []);
  const panelRef = useRef<HTMLElement>(null);
  useSheetTouch(panelRef, sheet, setSheet);
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => { scroller.current?.scrollTo({ top: 0 }); }, [selectedId]);
  // once located or searched, bring the nearest loops into view in the panel
  // (scrolls the panel only: scrollIntoView would also scroll the page under a half-open sheet)
  useEffect(() => {
    const box = scroller.current, head = box?.querySelector<HTMLElement>('.listhead'), first = box?.querySelector<HTMLElement>('.card');
    if (!here || !box || !head) return;
    // the heading at the top, unless that leaves the nearest loop cut off: then just enough to show it whole
    const r = box.getBoundingClientRect(), shown = Math.min(r.bottom, innerHeight) - r.top;
    let top = head.getBoundingClientRect().top - r.top - 8;
    if (first) top = Math.max(top, first.getBoundingClientRect().bottom - r.top - shown + 12);
    box.scrollTo({ top: box.scrollTop + top, behavior: 'smooth' });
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

  // published hikes, then yours, then this visit's results that aren't yours (shared links)
  const listed = useMemo(() => [...(data?.loops ?? []), ...mine], [data, mine]);
  const allLoops = useMemo(() => [...listed, ...found.filter(f => !mine.some(m => m.id === f.id))], [listed, found, mine]);
  const byId = useMemo(() => new Map<string, Loop>(allLoops.map(l => [l.id, l])), [allLoops]);
  const selected = (selectedId && byId.get(selectedId)) || null;
  // a link to a hike that has since been taken off the list: say so and show its area instead
  useEffect(() => {
    if (!data || !selectedId || selectedId.startsWith('r-') || byId.has(selectedId)) return;
    const area = data.areas.find(a => selectedId.startsWith(`${a.id}-`));
    setShared('removed'); setSelectedId(null);
    history.replaceState(null, '', area ? `/?area=${area.id}` : '/');
    if (area) setFocus({ bounds: area.bounds, key: Date.now() });
  }, [data, byId, selectedId]);

  useEffect(() => {
    setDetail(null);
    if (!selected) return;
    let live = true;
    if ('ele' in selected) { const f = selected as FoundLoop; setDetail({ id: f.id, line: f.line, ele: f.ele, ...(f.surface ? { surface: f.surface } : {}) }); }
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
  const passes = useCallback((l: Loop) => {
    const [lo, hi] = LEN[filters.len];
    return l.km >= lo && l.km < hi && inGrades(l.gain_per_km, filters.climb);
  }, [filters]);
  const matching = useMemo(() => listed.filter(passes), [listed, passes]);
  // one filter for list and map (Arwin, 24 Dec): published and saved hikes that don't match leave the
  // map too; an opened hike and the results of a search running now stay
  const onMap = useMemo(() => {
    const ids = new Set(listed.map(l => l.id));
    return allLoops.filter(l => l.id === selectedId || !ids.has(l.id) || passes(l));
  }, [allLoops, listed, passes, selectedId]);
  const filterOn = !!(filters.len || filters.climb.length);
  // the pane is out of the way: a small tag on the map says a filter is on; tap it to change it
  const paneAway = isSheet() ? sheet === 'closed' : collapsed;
  const openFilter = () => {
    if (isSheet()) setSheet('half'); else setCollapsed(false);
    setTimeout(() => document.getElementById('filter-pop')?.showPopover(), 320);
  };
  const { list: plain, mode } = useMemo(() => {
    const near = (p: LngLat) => matching.map(l => ({ l, d: distanceKm(p, l.start) })).filter(x => x.d <= REACH_KM).sort((a, b) => a.d - b.d);
    if (here) return { list: near(here.at), mode: 'near' as const };
    if (view) {
      const [w, s, e, n] = view;
      const inView = matching.filter(l => l.start[0] >= w && l.start[0] <= e && l.start[1] >= s && l.start[1] <= n);
      if (inView.length) return { list: inView.sort((a, b) => b.gain_per_km - a.gain_per_km).map(l => ({ l, d: null })), mode: 'view' as const };
      return { list: near([(w + e) / 2, (s + n) / 2]).map(x => ({ l: x.l, d: null })), mode: 'centre' as const };
    }
    return { list: [...matching].sort((a, b) => b.gain_per_km - a.gain_per_km).map(l => ({ l, d: null })), mode: 'all' as const };
  }, [matching, here, view]);
  // trial: with the flag on, the visible list goes by quality score and its Top pick (if any) leads
  const { list, pick } = useMemo(() => {
    if (!topPickOn) return { list: plain, pick: null };
    const ranked = mode === 'view' || mode === 'all' ? [...plain].sort((a, b) => (b.l.q ?? 0) - (a.l.q ?? 0)) : plain;
    // in a nearest list, distance leads and a top pick may only come from hikes close by
    const reach = Math.min(FAR_KM, Math.max(25, 1.5 * (ranked[0]?.d ?? 0)));
    const pool = mode === 'near' ? ranked.filter(x => (x.d ?? Infinity) <= reach) : ranked;
    const id = topPick(pool.map(x => x.l), data?.top_pick_margin ?? 2);
    return { list: id ? [...ranked.filter(x => x.l.id === id), ...ranked.filter(x => x.l.id !== id)] : ranked, pick: id };
  }, [plain, mode, data]);

  // new loops start from the picked place or your location, else from the middle of the visible map
  const origin: Here | null = here ?? (view ? { at: [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2], label: 'the map’s centre', mine: false } : null);
  // an exact start is a pin on the map: it starts on the origin, and a tap or a drag moves it
  const [pin, setPin] = useState<LngLat | null>(null);
  const exactOn = flow === 'make' && spec.exact && !selected;
  useEffect(() => { if (exactOn && !pin && origin) setPin(origin.at); }, [exactOn]); // eslint-disable-line react-hooks/exhaustive-deps
  // once the pin has been moved, name the nearest place, so the chosen spot reads as a place
  const [pinLabel, setPinLabel] = useState<string | null>(null);
  const movePin = useCallback((p: LngLat) => setPin(p), []);
  const pinMoved = useRef(false);
  useEffect(() => {
    setPinLabel(null);
    if (!pin || !pinMoved.current) return;
    const ctl = new AbortController();
    const t = setTimeout(() => placeNear(pin, ctl.signal).then(setPinLabel, () => {}), 350);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [pin]);
  const start: Here | null = exactOn && pin ? { at: pin, label: 'your start point', mine: false } : origin;
  const makeState = !coverReady || !start ? 'wait' : covers(start.at[1], start.at[0]) ? 'ok' : 'outside';
  const make = () => {
    if (!start || makeState !== 'ok') return;
    const here = start, exact = exactOn; // fixed for this run, even if the map moves
    makeAbort.current?.abort();
    const ctl = new AbortController(), from = here.mine ? 'you' : here.label, [minKm, maxKm] = SPEC_KM[spec.len], picked = spec.climb, picky = picked.length > 0 && picked.length < 4;
    makeAbort.current = ctl;
    const max = picky ? 80 : 40;
    if (isSheet() && sheet === 'full') setSheet('half'); // the map shows the search at work
    setFound([]); setDrafts([]);
    setMaking({ tried: 0, found: 0, rejected: { paved: 0, length: 0, reuse: 0, 'no route': 0 }, done: false, from, kept: 0, max, at: here.at });
    // the search has no climbing target: loops below the chosen climbing are skipped, and the search
    // keeps going until five pass or it runs out of tries or time
    let kept = 0;
    const listed = new Set<string>();
    findLoops({ lat: here.at[1], lon: here.at[0], minKm, maxKm, exact, want: picky ? 40 : 5, maxTries: max }, (l, replaces) => {
      if (!inGrades(l.gain_per_km, picked)) return;
      // a better look-alike of an earlier loop takes its place, under the same name
      const old = replaces && shareId(replaces);
      if (old && listed.has(old)) {
        listed.delete(old); listed.add(shareId(l));
        const swap = (f: FoundLoop[]) => f.map(x => (x.id === old ? { ...l, id: shareId(l), region: x.region, ...startOf(l) } : x));
        setDrafts(swap);
        return;
      }
      kept++;
      listed.add(shareId(l));
      const name = here.mine ? `New loop ${kept} near you` : exact || here.label.startsWith('the map') ? `New loop ${kept}` : `New loop ${kept} near ${here.label}`;
      setDrafts(f => [...f, { ...l, id: shareId(l), region: name, ...startOf(l) }]);
      if (kept >= 5) ctl.abort();
    }, ctl.signal, p => { if (makeAbort.current === ctl) setMaking({ ...p, from, kept, max, at: here.at, done: p.done || kept >= 5 }); })
      .then(() => { if (makeAbort.current === ctl) setMaking(m => m && { ...m, kept, done: true }); },
        () => { if (makeAbort.current === ctl) setMaking(m => m && { ...m, kept, done: true }); });
  };
  const stopMaking = () => { makeAbort.current?.abort(); makeAbort.current = null; setMaking(null); setDrafts([]); setFound(f => f.filter(l => l.id === selectedId)); };

  // a new place starts its list from the top (the search row stays in view on wide screens, so a
  // list left half-scrolled would hide the nearest hikes under it)
  const listTop = () => { if (!isSheet()) requestAnimationFrame(() => scroller.current?.scrollTo({ top: 0 })); }; // the phone sheet scrolls to the list itself
  const goTo = (h: Here) => {
    stopMaking();
    setHere(h); select(null); listTop();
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

  const openMake = () => { setSpec(specFrom(filters)); setFlow('make'); scroller.current?.scrollTo({ top: 0 }); };
  const pickPlace = (p: Place) => {
    if (isSheet()) setSheet('half'); // show the map and the nearest loops together
    if (p.area) { setHere(null); select(null); listTop(); setFocus({ bounds: p.area.bounds, key: Date.now() }); return; }
    goTo({ at: p.at, label: p.label, mine: false });
    // nothing near it yet, but loops can be made there: go straight to making them
    if (p.make) openMake();
  };

  // "Generate your own hikes" placement (Arwin, 23 Dec, on trial: keep this block easy to revert).
  // It names the place when the map is on an area where generating works (searched, located, or
  // zoomed in by hand); see Finder for where it goes in the list.
  const GEN_ZOOM = 10;
  const [centreName, setCentreName] = useState<string | null>(null);
  const centre: LngLat | null = view ? [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2] : null;
  const genAt = here?.at ?? (zoom >= GEN_ZOOM ? centre : null);
  const genOk = !!genAt && coverReady && covers(genAt[1], genAt[0]);
  useEffect(() => {
    setCentreName(null);
    if (here || !genOk || !centre) return;
    const ctl = new AbortController(), t = setTimeout(() => placeNear(centre, ctl.signal).then(setCentreName, () => {}), 700);
    return () => { clearTimeout(t); ctl.abort(); };
  }, [here, genOk, centre?.[0], centre?.[1]]); // eslint-disable-line react-hooks/exhaustive-deps
  // does the visible area already have hikes? Then those come first (Arwin: they're vetted)
  const hasHikes = mode === 'view' || mode === 'all' || (mode === 'near' && (list[0]?.d ?? Infinity) <= 30);
  const gen = !genOk ? null : here ? (here.mine ? 'near you' : `around ${here.label}`) : centreName ? `around ${centreName}` : 'around here';
  // where generating works, as places to tap in the generate step when the map is elsewhere
  // (Arwin, 23 Dec: from Cologne the old "pick a place first" just sent them back to the search)
  const mid = (b: [LngLat, LngLat]): LngLat => [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2];
  const [regionPick, setRegionPick] = useState(false);
  const regions = useMemo(() => coverBoxes.map(box => {
    const at = mid(box), a = data && [...data.areas].sort((x, y) => distanceKm(at, areaCentre(x)) - distanceKm(at, areaCentre(y)))[0];
    const label = a ? a.title : 'Here';
    return { label, box, go: () => {
      setRegionPick(false); goTo({ at, label, mine: false });
      setFocus({ key: Date.now(), bounds: box }); if (isSheet()) setSheet('half');
    } };
  }), [coverBoxes, data]); // eslint-disable-line react-hooks/exhaustive-deps
  // back from the regions returns to the view the visitor left
  const beforeRegions = useRef<[LngLat, LngLat] | null>(null);
  const endRegions = () => {
    setRegionPick(false);
    if (beforeRegions.current) setFocus({ key: Date.now(), bounds: beforeRegions.current });
  };
  const showRegions = () => {
    beforeRegions.current = view ? [[view[0], view[1]], [view[2], view[3]]] : null;
    setRegionPick(true); if (isSheet()) setSheet('half');
    setFocus({ key: Date.now(), bounds: boxAround(coverBoxes.flat()) });
  };
  useEffect(() => { if (flow !== 'make') setRegionPick(false); }, [flow]);

  // nothing made from a covered place (mostly tarmac, as in the Ruhr valley): the nearest hill areas
  // that have published hikes, to try instead
  const hillier = useMemo(() => {
    if (!making?.done || found.length || !data) return [];
    const out: { label: string; go: () => void }[] = [], seen = new Set<string>();
    for (const l of [...data.loops].sort((a, b) => distanceKm(making.at, a.start) - distanceKm(making.at, b.start))) {
      if (distanceKm(making.at, l.start) > 40 || out.length === 2) break;
      const place = title(l);
      if (seen.has(place)) continue;
      seen.add(place);
      out.push({ label: `Try ${place}`, go: () => { stopMaking(); goTo({ at: l.start, label: place, mine: false }); } });
    }
    return out;
  }, [making?.done, found.length, data]); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <main className="fatal"><h1>Too Flat</h1><p>The loops could not be loaded. Try again in a minute.</p></main>;

  return (
    <div className="app">
      <header className="bar">
        <a className="brand" href="/" aria-label="Too Flat, start again" onClick={e => { e.preventDefault(); select(null); setHere(null); }}>
          <Logo />
        </a>
        <UnitToggle />
        <button type="button" className="side-toggle" aria-controls="panel" aria-expanded={!collapsed} aria-keyshortcuts="P"
          title={collapsed ? 'Show the list (P)' : 'Hide the list (P)'} onClick={() => setCollapsed(c => !c)}>
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
            <rect x="3" y="4" width="18" height="16" rx="3" /><path d="M9 4v16" />{collapsed ? <path d="M13 10l2 2-2 2" /> : <path d="M15 10l-2 2 2 2" />}</svg>
          <span className="sr">{collapsed ? 'Show the list' : 'Hide the list'}</span>
        </button>
      </header>
      {data && <MapView areas={data.areas} loops={regionPick ? [] : onMap} regionPick={regionPick ? regions : null} selected={selected} detail={detail} hovered={hovered}
        me={here?.at ?? null} focus={focus} sheet={sheet /* putting the desktop panel away leaves the map where it is (Arwin, 23 Dec) */} onSelect={select} onHover={setHovered} onView={(b, z) => { setView(b); setZoom(z); }}
        layer={layer} steep={steep} ping={ping} trails={making && !making.done ? drafts.map(l => l.line) : null} seeking={making && !making.done ? making.at : null} pin={exactOn ? pin : null} onPin={exactOn && !making ? (p => { pinMoved.current = true; movePin(p); }) : undefined} />}
      {filterOn && paneAway && !selected && <FilterTag filters={filters} onOpen={openFilter} onClear={() => setFilters({ len: '', climb: [] })} />}
      {data && <LayerSwitch layer={layer} steep={steep} satellite={hasSatellite} note={steepNote} onLayer={setLayer} onSteep={setSteep} />}
      <section ref={panelRef} id="panel" className={`panel ${sheet}${collapsed ? ' aside' : ''}`} inert={collapsed && !isSheet() ? true : undefined} aria-label={selected ? title(selected) : 'Find a loop'}>
        <Grip sheet={sheet} onChange={setSheet} />
        <div className="scroll" ref={scroller}>
          {selected
            ? <Detail loop={selected} detail={detail} away={here ? distanceKm(here.at, selected.start) : null} reliefs={data?.reliefs} onBack={() => select(null)} onShowStart={() => setPing(n => n + 1)}
                onForget={mine.some(l => l.id === selected.id) ? () => { forget(selected.id); select(null); } : undefined} />
            : flow === 'make'
            ? <MakeFlow pinLabel={pinLabel} origin={origin} makeState={makeState} spec={spec} onSpec={s => { if (s.exact && !spec.exact && isSheet()) setSheet('half'); setSpec(s); }} making={making} found={found} reliefs={data?.reliefs}
                hovered={hovered} onPick={select} onHover={setHovered} onMake={make} onStop={() => { makeAbort.current?.abort(); makeAbort.current = null; setMaking(m => m && { ...m, done: true }); }}
                onAgain={() => { stopMaking(); }} onBack={() => { stopMaking(); setFlow('find'); }}
                onShowRegions={showRegions} regionPick={regionPick} onEndRegions={endRegions} hillier={hillier}
                search={data && <PlaceSearch areas={data.areas} loops={data.loops} bias={centre} canMake={coverReady ? at => covers(at[1], at[0]) : undefined}
                  onFocus={() => { if (isSheet()) setSheet('full'); }} onPick={p => { goTo({ at: p.at, label: p.label, mine: false }); if (isSheet()) setSheet('half'); }} />} />
            : <Finder data={data} list={list} mode={mode} here={here} locating={locating} filters={filters} bias={view ? [(view[0] + view[2]) / 2, (view[1] + view[3]) / 2] : null}
                hovered={hovered} onLocate={locate} onPlace={pickPlace} onSearchFocus={() => { if (isSheet()) setSheet('full'); }} onFilters={setFilters} onClear={() => { stopMaking(); setHere(null); listTop(); }}
                onOpenMake={openMake} gen={gen} hasHikes={hasHikes} shared={shared} pick={pick} counted={matching} mine={minePlaces(mine)}
                canMake={coverReady ? at => covers(at[1], at[0]) : undefined}
                onPick={select} onHover={setHovered} />}
        </div>
      </section>
    </div>
  );
}
