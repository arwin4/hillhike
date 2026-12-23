import { useId } from 'react';
import { SLOPE_BANDS } from './slope';
import type { Layer } from './MapView';
import './LayerSwitch.css';

// One small control for the map's look: a button that opens three choices, and, while
// steepness is on, its legend underneath.
export default function LayerSwitch({ layer, satellite, note, onChange }: { layer: Layer; satellite: boolean; note?: string; onChange: (l: Layer) => void }) {
  const id = useId();
  const opts: [Layer, string][] = [['map', 'Map'], ...(satellite ? [['satellite', 'Satellite'] as [Layer, string]] : []), ['steep', 'Steepness']];
  return (
    <div className="layers">
      <button type="button" className="layers-btn" popoverTarget={`${id}-menu`} aria-label="Map layers">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
          <path d="M12 3l9 5-9 5-9-5 9-5z" /><path d="M3 13l9 5 9-5" /></svg>
      </button>
      <div className="layers-menu" id={`${id}-menu`} popover="auto" role="radiogroup" aria-label="Map layers">
        {opts.map(([v, t]) => (
          <label key={v}><input type="radio" name={`${id}-layer`} checked={layer === v} onChange={() => onChange(v)} /><span>{t}</span></label>
        ))}
      </div>
      {layer === 'steep' && note && <p className="legend legend-off" role="status">{note}</p>}
      {layer === 'steep' && !note && (
        <div className="legend" role="img" aria-label={`Steepness: ${SLOPE_BANDS.map(b => `${b.from}%`).join(', ')} and up`}>
          {SLOPE_BANDS.map(b => <span key={b.from}><i style={{ background: b.color }} />{b.from}%</span>)}
        </div>
      )}
    </div>
  );
}
