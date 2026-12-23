import PlaceSearch, { type Place } from './PlaceSearch';
import LoopCard from './LoopCard';
import { RequestArea } from './Feedback';
import { fmtAtLeast } from '../units';
import { FAR_KM, LEN, LENS, lenLabel, type Filters, type Here, type Locating } from '../model';
import type { Index, Loop, LngLat } from '../data';
import './Finder.css';

export default function Finder({ data, list, mode, here, locating, filters, bias, hovered, onLocate, onPlace, onSearchFocus, onFilters, onClear, onPick, onHover,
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
