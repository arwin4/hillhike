import { GRADES, lenShort, type Filters } from '../model';
import { unitDist, useUnits } from '../units';
import './FilterTag.css';

// With the pane or sheet out of the way, the map still says a filter is on, e.g. "Steep · 10–15 km".
// Tap it to change the filter, × to clear it. Nothing shows without a filter.
export function filterText(f: Filters) {
  const parts: string[] = [];
  if (f.climb.length && f.climb.length < GRADES.length) parts.push([...f.climb].sort().map(i => GRADES[i].name).join(', '));
  if (f.len) parts.push(`${lenShort(f.len)} ${unitDist()}`);
  return parts.join(' · ');
}

export default function FilterTag({ filters, onOpen, onClear }: { filters: Filters; onOpen: () => void; onClear: () => void }) {
  useUnits();
  const text = filterText(filters);
  if (!text) return null;
  return (
    <div className="filter-tag" role="group" aria-label="Filter on">
      <button type="button" className="filter-tag-open" onClick={onOpen} title="Change the filter">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4" /></svg>
        {text}
      </button>
      <button type="button" className="filter-tag-x" onClick={onClear} aria-label="Clear the filter">
        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18" /></svg>
      </button>
    </div>
  );
}
