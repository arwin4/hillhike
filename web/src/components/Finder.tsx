import { Fragment } from 'react';
import PlaceSearch, { type Place } from './PlaceSearch';
import LoopCard from './LoopCard';
import GenIcon from './GenIcon';
import { Hint, Warning } from './Note';
import { RequestArea } from './Feedback';
import { FAR_KM, type Filters, type Here, type Locating } from '../model';
import type { Index, Loop, LngLat } from '../data';
import FilterMenu from './FilterMenu';
import './Finder.css';

export default function Finder({ data, list, mode, here, locating, filters, bias, hovered, onLocate, onPlace, onSearchFocus, onFilters, onClear, onPick, onHover,
  onOpenMake, gen, hasHikes, shared, pick, counted, mine, canMake }: {
  data: Index | null; list: { l: Loop; d: number | null }[]; mode: 'near' | 'view' | 'centre' | 'all'; here: Here | null;
  locating: Locating; filters: Filters; bias: LngLat | null; hovered: string | null;
  onLocate: () => void; onPlace: (p: Place) => void; onSearchFocus: () => void; onFilters: (f: Filters) => void; onClear: () => void;
  onPick: (id: string) => void; onHover: (id: string | null) => void;
  onOpenMake: () => void; gen: string | null; hasHikes: boolean; shared: 'idle' | 'busy' | 'gone' | 'removed'; canMake?: (at: LngLat) => boolean; pick?: string | null; counted?: Loop[]; mine?: { label: string; at: LngLat; n: number }[];
}) {
  const genLine = <li><button type="button" className="genline" onClick={onOpenMake}><GenIcon />Generate your own hikes{gen ? ` ${gen}` : ''}</button></li>;
  const card = (l: Loop, d: number | null) => <LoopCard key={l.id} l={l} d={d} relief={l.relief ? data?.reliefs[l.relief] : undefined} hot={hovered === l.id} top={pick === l.id} onPick={onPick} onHover={onHover} />;
  // more than about an hour's drive to the nearest loop: offer to ask for the area up front
  const far = !!here && (list[0]?.d ?? Infinity) > FAR_KM;
  const head = mode === 'near' ? (here?.mine ? 'Nearest to you' : `Nearest to ${here?.label}`)
    : mode === 'view' ? `${list.length} on this map` : mode === 'centre' ? 'Nearest to this map' : 'Steepest loops';
  return (
    <>
      <h1>Let’s find a hilly hike near you</h1>
      {/* one control for where: type a place, or tap Near me */}
      {/* search and the one filter for list and map, side by side (Arwin, 24 Dec) */}
      {/* on wide screens the search and the list's heading stay in view while the list scrolls
          (Arwin, 25 Dec); the headline scrolls away */}
      <div className="findtop"><div className="findtop-in">
      <div className="searchrow">
      {data && <PlaceSearch areas={data.areas} loops={counted ?? data.loops} mine={mine} bias={bias} canMake={canMake} onPick={onPlace} onFocus={onSearchFocus}>
        <button type="button" className="near" onClick={onLocate} disabled={locating === 'asking'} aria-label={locating === 'asking' ? 'Finding you' : 'Near me'} title="Near me">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><circle cx="12" cy="12" r="4" /><path d="M12 2v3M12 19v3M2 12h3M19 12h3" /></svg>
        </button>
      </PlaceSearch>}
        <FilterMenu data={data} filters={filters} onFilters={onFilters} />
      </div>
      {locating === 'denied' && <Warning>Location is blocked for this site. Search for a place instead, or allow location in your browser settings.</Warning>}
      {locating === 'failed' && <Warning>Your location could not be found. Search for a place instead.</Warning>}
      {shared === 'busy' && <Hint live>Rebuilding the shared loop…</Hint>}
      {shared === 'removed' && <Warning>That hike is no longer listed. These are the hikes nearby.</Warning>}
      {shared === 'gone' && <Warning>This shared loop can’t be rebuilt any more: the map data has been updated since.</Warning>}
      {/* one line over the list: what it shows, then Clear and the filters (Arwin, 23 Dec: three blocks, not five) */}
      <div className="listhead">
        <h2>{head}</h2>
        {here && <button type="button" className="clear" onClick={onClear}>Clear</button>}
      </div>
      </div></div>
      {far && <RequestArea me={here?.mine ? here.at : null} far />}
      {list.length === 0 && (filters.len || filters.climb.length
        ? <Hint live>No hikes nearby with these filters. <button type="button" className="linkish" onClick={() => onFilters({ len: '', climb: [] })}>Reset filters</button></Hint>
        : <Hint live>No hikes nearby yet.</Hint>)}
      {/* "Generate your own hikes" (Arwin, 23 Dec, on trial): where the visible area has hikes they come
          first and generating is an extra option after the third; where it has none but generating works
          there, it is the first card. Where generating doesn't work, the option asks for a place first. */}
      <ol className="loops">
        {gen && !hasHikes && <li><button type="button" className="gencard" onClick={onOpenMake}><GenIcon /><span>Generate your own hikes {gen}</span><span className="go" aria-hidden="true">→</span></button></li>}
        {list.map(({ l, d }, i) => <Fragment key={l.id}>{card(l, d)}
          {(!gen || hasHikes) && i === Math.min(2, list.length - 1) && genLine}
        </Fragment>)}
        {(!gen || hasHikes) && list.length === 0 && genLine}
      </ol>
      {!far && <RequestArea me={here?.mine ? here.at : null} far={false} />}
      <p className="fine">Elevation: Environment Agency LIDAR and OS Terrain 50 (© Crown copyright) for the search; Mapterhorn for the map. Paths © OpenStreetMap contributors. Place search: Photon, OpenStreetMap data.</p>
    </>
  );
}
