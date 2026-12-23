import Choice from './Choice';
import GradePicker from './GradePicker';
import { LEN, LENS, lenShort, type Filters } from '../model';
import { unitDist, useUnits } from '../units';
import type { Index } from '../data';
import './FilterMenu.css';

// Length and climbing behind one "Filter" button at the end of the list heading, instead of a row
// of controls above the list. It shows a count once something is set.
// The panel is the browser's own popover (popovertarget: top layer, light dismiss, Esc, no script),
// tethered to the button with CSS anchor positioning and grown out of it with a CSS transition
// (Arwin, 23 Dec: "this can very easily be done without JavaScript these days"). React Aria stays
// for the controls inside.
export default function FilterMenu({ data, filters, onFilters }: { data: Index | null; filters: Filters; onFilters: (f: Filters) => void }) {
  useUnits();
  const set = (filters.len ? 1 : 0) + (filters.climb.length ? 1 : 0);
  // only the lengths some loop has, so no choice leads to an empty list
  const lens = LENS.filter(k => data?.loops.some(l => l.km >= LEN[k][0] && l.km < LEN[k][1]));
  return (
    <div className="filter">
      <button type="button" className={`filter-btn${set ? ' on' : ''}`} popoverTarget="filter-pop" aria-label={set ? `Filter, ${set} set` : 'Filter'}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4" /></svg>
        Filter{set > 0 && <span className="count" aria-hidden="true">{set}</span>}
      </button>
      <div id="filter-pop" className="filter-pop" popover="auto" role="dialog" aria-label="Filter">
        <Choice name="f-len" legend={`Length, ${unitDist()}`} value={filters.len} onChange={len => onFilters({ ...filters, len })}
          options={[['', 'Any'], ...lens.map(k => [k, lenShort(k)] as [Filters['len'], string])]} />
        <GradePicker id="f-climb" value={filters.climb} onChange={climb => onFilters({ ...filters, climb })} />
        {set > 0 && <button type="button" className="clear" onClick={() => onFilters({ len: '', climb: [] })}>Reset</button>}
      </div>
    </div>
  );
}
