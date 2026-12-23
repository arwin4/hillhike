import { Button, Dialog, DialogTrigger, Heading, Popover } from 'react-aria-components';
import Choice from './Choice';
import { LEN, LENS, lenShort, type Filters } from '../model';
import { unitDist, useUnits } from '../units';
import type { Index } from '../data';
import './FilterMenu.css';

// Length and climbing behind one "Filter" button at the end of the list heading, instead of a row
// of controls above the list. It shows a count once something is set.
export default function FilterMenu({ data, filters, onFilters }: { data: Index | null; filters: Filters; onFilters: (f: Filters) => void }) {
  useUnits();
  const set = (filters.len ? 1 : 0) + (filters.climb ? 1 : 0);
  // only the lengths some loop has, so no choice leads to an empty list
  const lens = LENS.filter(k => data?.loops.some(l => l.km >= LEN[k][0] && l.km < LEN[k][1]));
  return (
    <DialogTrigger>
      <Button className={`filter-btn${set ? ' on' : ''}`} aria-label={set ? `Filter, ${set} set` : 'Filter'}>
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4" /></svg>
        Filter{set > 0 && <span className="count" aria-hidden="true">{set}</span>}
      </Button>
      <Popover className="filter-pop" placement="bottom end" offset={6}>
        <Dialog className="filter-dlg" aria-label="Filter">
          <Heading slot="title" className="sr">Filter</Heading>
          <Choice name="f-len" legend={`Length, ${unitDist()}`} value={filters.len} onChange={len => onFilters({ ...filters, len })}
            options={[['', 'Any'], ...lens.map(k => [k, lenShort(k)] as [Filters['len'], string])]} />
          <Choice name="f-climb" legend="Climbing" value={filters.climb} onChange={climb => onFilters({ ...filters, climb })}
            options={[['', 'Any'], ['25', 'Hilly+'], ['35', 'Steep+']]} />
          {set > 0 && <button type="button" className="clear" onClick={() => onFilters({ len: '', climb: '' })}>Reset</button>}
        </Dialog>
      </Popover>
    </DialogTrigger>
  );
}
