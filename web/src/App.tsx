import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import MapView from './MapView';
import Profile from './Profile';
import { distanceKm, fmtAway, fmtKm, loadIndex, loadLoop, type Index, type Loop, type LoopDetail, type LngLat } from './data';

type Locating = 'idle' | 'asking' | 'denied' | 'failed';

// the selected loop lives in the URL (?loop=london-3), so it can be shared and Back works
const loopFromUrl = () => new URLSearchParams(location.search).get('loop');

export default function App() {
  const [data, setData] = useState<Index | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(loopFromUrl);
  const [detail, setDetail] = useState<LoopDetail | null>(null);
  const [hovered, setHovered] = useState<string | null>(null);
  const [me, setMe] = useState<LngLat | null>(null);
  const [locating, setLocating] = useState<Locating>('idle');
  const [areaId, setAreaId] = useState<string | null>(null);
  const [focus, setFocus] = useState<{ bounds: [LngLat, LngLat]; key: number } | null>(null);
  const [open, setOpen] = useState(true);
  const scroller = useRef<HTMLDivElement>(null);
  useEffect(() => { scroller.current?.scrollTo({ top: 0 }); }, [selectedId]);
  // once located, bring the nearest loops into view in the panel
  useEffect(() => { if (me) scroller.current?.querySelector('.listhead')?.scrollIntoView({ block: 'start', behavior: 'smooth' }); }, [me]);

  useEffect(() => { loadIndex().then(setData, e => setError(String(e))); }, []);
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
    document.title = `${selected.name} loop, ${fmtKm(selected.km)} · Too Flat`;
    return () => { live = false; };
  }, [selected]);
  useEffect(() => { if (!selected) document.title = 'Too Flat · find a hilly hike near you'; }, [selected]);

  const select = useCallback((id: string | null) => {
    setSelectedId(id);
    setOpen(true);
    const url = new URL(location.href);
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
        <a className="brand" href="/" onClick={e => { e.preventDefault(); select(null); setAreaId(null); }}>
          <svg width="24" height="24" viewBox="0 0 28 28" aria-hidden="true"><path d="M2 22 L10 10 L15 17 L19 12 L26 22 Z" fill="#1E2B22" /><circle cx="21" cy="7" r="3" fill="#E9A23B" /></svg>
          Too Flat
        </a>
      </header>
      {data && <MapView areas={data.areas} loops={data.loops} selected={selected} detail={detail} hovered={hovered}
        me={me} focus={focus} onSelect={select} onHover={setHovered} />}
      <section className={`panel${open ? '' : ' closed'}`} aria-label={selected ? `Loop from ${selected.name}` : 'Find a loop'}>
        <button type="button" className="grip" aria-expanded={open} onClick={() => setOpen(!open)}>
          <span aria-hidden="true" /><span className="sr">{open ? 'Hide panel' : 'Show panel'}</span>
        </button>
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
      <ol className="loops">
        {list.map(({ l, d }) => (
          <li key={l.id}>
            <button type="button" className={`card${hovered === l.id ? ' hot' : ''}`} onClick={() => onPick(l.id)}
              onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(l.id)} onBlur={() => onHover(null)}>
              <span className="tag">↑ {l.gain} m</span>
              <span className="name">{l.name}</span>
              <span className="meta">{l.region}{d !== null ? ` · ${fmtAway(d)}` : ''}</span>
              <span className="nums"><b>{fmtKm(l.km)}</b><b>{Math.round(l.gain_per_km)} m/km</b><b>{Math.round(l.paved * 100)}% paved</b></span>
            </button>
          </li>
        ))}
      </ol>
      <p className="fine">Elevation: Environment Agency LIDAR and OS Terrain 50 (© Crown copyright) for the search; Mapzen terrain tiles for the map. Paths © OpenStreetMap contributors.</p>
    </>
  );
}

function Detail({ loop, detail, away, onBack }: { loop: Loop; detail: LoopDetail | null; away: number | null; onBack: () => void }) {
  const [copied, setCopied] = useState(false);
  const share = async () => {
    const url = location.href;
    try {
      if (navigator.share) await navigator.share({ title: `${loop.name} loop · Too Flat`, url });
      else { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 2000); }
    } catch { /* the share sheet was closed */ }
  };
  return (
    <article className="detail">
      <button type="button" className="back" onClick={onBack}>← All loops</button>
      <p className="eyebrow">{loop.region}{loop.kind ? ` · start at a ${loop.kind}` : ''}</p>
      <h1>{loop.name}</h1>
      {away !== null && <p className="lede">{fmtAway(away)} as the crow flies</p>}
      <dl className="stats">
        <div><dt>Length</dt><dd>{fmtKm(loop.km)}</dd></div>
        <div><dt>Climbing</dt><dd>{loop.gain} m</dd></div>
        <div><dt>Per km</dt><dd>{Math.round(loop.gain_per_km)} m</dd></div>
        <div><dt>Paved</dt><dd>{Math.round(loop.paved * 100)}%</dd></div>
      </dl>
      <div className="actions">
        {loop.gpx && <a className="btn primary wide" href={`/${loop.gpx}`} download>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg>
          Download GPX</a>}
        <a className="btn" href={`https://www.google.com/maps/dir/?api=1&destination=${loop.start[1]},${loop.start[0]}`} target="_blank" rel="noopener">Directions to start</a>
        <button type="button" className="btn" onClick={share}>{copied ? 'Link copied' : 'Share'}</button>
      </div>
      {detail ? <Profile ele={detail.ele} km={loop.km} /> : <div className="profile placeholder" aria-hidden="true" />}
      <p className="fine">A loop over paths, never out and back. <a href={loop.page}>Open the loop page</a>.</p>
    </article>
  );
}
