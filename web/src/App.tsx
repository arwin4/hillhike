import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MapView from './MapView';
import Profile from './Profile';
import Preview from './Preview';
import Logo from './Logo';
import StartIcon from './StartIcon';
import { ReportLoop, RequestArea } from './Feedback';
import { distanceKm, isSheet, fmtAway, fmtKm, loadIndex, loadLoop, type Index, type Loop, type LoopDetail, type LngLat } from './data';

type Locating = 'idle' | 'asking' | 'denied' | 'failed';

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
export type Sheet = 'full' | 'half' | 'closed';

const loopFromUrl = () => new URLSearchParams(location.search).get('loop');
const areaFromUrl = () => new URLSearchParams(location.search).get('area');
// the byline names the hill area; the start's own name (often a car park) says little
const title = (l: Loop) => l.region;
const FAR_KM = 80;

export default function App() {
  const [data, setData] = useState<Index | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(loopFromUrl);
  const [detail, setDetail] = useState<LoopDetail | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [me, setMe] = useState<LngLat | null>(null);
  const [locating, setLocating] = useState<Locating>('idle');
  const [areaId, setAreaId] = useState<string | null>(areaFromUrl);
  const [focus, setFocus] = useState<{ bounds: [LngLat, LngLat]; key: number } | null>(null);
  const [sheet, setSheet] = useState<Sheet>('half');
  const panelRef = useRef<HTMLElement>(null);
  useSheetTouch(panelRef, sheet, setSheet);
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => { scroller.current?.scrollTo({ top: 0 }); }, [selectedId]);
  // once located, bring the nearest loops into view in the panel
  // (scrolls the panel only: scrollIntoView would also scroll the page under a half-open sheet)
  useEffect(() => {
    const box = scroller.current, head = box?.querySelector<HTMLElement>('.listhead');
    if (me && box && head) box.scrollTo({ top: box.scrollTop + head.getBoundingClientRect().top - box.getBoundingClientRect().top - 8, behavior: 'smooth' });
  }, [me]);

  useEffect(() => { loadIndex().then(setData, e => setError(String(e))); }, []);
  // a shared area link (?area=london, where the old area pages now redirect) opens on that area
  useEffect(() => {
    const a = data?.areas.find(x => x.id === areaId);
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

  const list = useMemo(() => {
    const loops = (data?.loops ?? []).filter(l => !areaId || l.area === areaId);
    const withDist = loops.map(l => ({ l, d: me ? distanceKm(me, l.start) : null }));
    return withDist.sort((a, b) => (me ? a.d! - b.d! : b.l.gain_per_km - a.l.gain_per_km));
  }, [data, me, areaId]);

  const locate = () => {
    if (!('geolocation' in navigator)) { setLocating('failed'); return; }
    setLocating('asking');
    // asked only on this tap; the position stays in memory and is never sent anywhere
    navigator.geolocation.getCurrentPosition(p => {
      const here: LngLat = [p.coords.longitude, p.coords.latitude];
      setMe(here); setLocating('idle'); setAreaId(null);
      const near = [...(data?.loops ?? [])].sort((a, b) => distanceKm(here, a.start) - distanceKm(here, b.start)).slice(0, 3);
      const pts = [here, ...near.map(l => l.start)];
      setFocus({ key: Date.now(), bounds: [
        [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1]))],
        [Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))]] });
    }, e => setLocating(e.code === e.PERMISSION_DENIED ? 'denied' : 'failed'), { enableHighAccuracy: false, timeout: 10000, maximumAge: 600000 });
  };

  const showArea = (id: string) => {
    const a = data?.areas.find(x => x.id === id);
    if (!a) return;
    setAreaId(id); select(null); setFocus({ bounds: a.bounds, key: Date.now() });
  };

  if (error) return <main className="fatal"><h1>Too Flat</h1><p>The loops could not be loaded. Try again in a minute.</p></main>;

  return (
    <div className="app">
      <header className="bar">
        <a className="brand" href="/" aria-label="Too Flat, start again" onClick={e => { e.preventDefault(); select(null); setAreaId(null); }}>
          <Logo />
        </a>
      </header>
      {data && <MapView areas={data.areas} loops={data.loops} selected={selected} detail={detail} hovered={hovered}
        me={me} focus={focus} sheet={sheet} onSelect={select} onHover={setHovered} />}
      <section ref={panelRef} className={`panel ${sheet}`} aria-label={selected ? title(selected) : 'Find a loop'}>
        <Grip sheet={sheet} onChange={setSheet} />
        <div className="scroll" ref={scroller}>
          {selected
            ? <Detail loop={selected} detail={detail} away={me ? distanceKm(me, selected.start) : null} onBack={() => select(null)} />
            : <Finder data={data} list={list} me={me} locating={locating} areaId={areaId} hovered={hovered}
                onLocate={locate} onArea={showArea} onAll={() => setAreaId(null)} onPick={select} onHover={setHovered} />}
        </div>
      </section>
    </div>
  );
}

function Finder({ data, list, me, locating, areaId, hovered, onLocate, onArea, onAll, onPick, onHover }: {
  data: Index | null; list: { l: Loop; d: number | null }[]; me: LngLat | null; locating: Locating; areaId: string | null;
  hovered: string | null; onLocate: () => void; onArea: (id: string) => void; onAll: () => void;
  onPick: (id: string) => void; onHover: (id: string | null) => void;
}) {
  // more than about an hour's drive to the nearest loop: offer to ask for the area up front
  const far = !!me && (list[0]?.d ?? Infinity) > FAR_KM;
  return (
    <>
      <p className="eyebrow">Hilly loops · GPX · free</p>
      <h1>Let’s find a hilly hike near you</h1>
      <p className="lede">Every footpath around a city, searched for the walks with the most climbing. Loops only, almost no tarmac.</p>
      <div className="cta">
        <button type="button" className="btn primary" onClick={onLocate} disabled={locating === 'asking'}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
          {locating === 'asking' ? 'Finding you…' : me ? 'Update my location' : 'Use my location'}
        </button>
        {data?.areas.map(a => (
          <button key={a.id} type="button" className="btn" aria-pressed={areaId === a.id} onClick={() => areaId === a.id ? onAll() : onArea(a.id)}>
            {a.title} <span className="count">{a.loops}</span>
          </button>
        ))}
      </div>
      {locating === 'denied' && <p className="note" role="status">Location is blocked for this site. Pick an area instead, or allow location in your browser settings.</p>}
      {locating === 'failed' && <p className="note" role="status">Your location could not be found. Pick an area instead.</p>}
      <h2 className="listhead">{me ? 'Nearest to you' : areaId ? `Steepest near ${data?.areas.find(a => a.id === areaId)?.title}` : 'Steepest loops'}</h2>
      {far && <RequestArea me={me} far />}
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
      {!far && <RequestArea me={me} far={false} />}
      <p className="fine">Elevation: Environment Agency LIDAR and OS Terrain 50 (© Crown copyright) for the search; Mapzen terrain tiles for the map. Paths © OpenStreetMap contributors.</p>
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
      <p className="fine">A loop over paths with almost no tarmac, never out and back.</p>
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
