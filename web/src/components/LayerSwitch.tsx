import { Button, Menu, MenuItem, MenuTrigger, Popover } from 'react-aria-components';
import { SLOPE_BANDS } from './slope';
import type { Layer } from './MapView';
import './LayerSwitch.css';

// One small control for the map's look: a button that opens a menu of three choices (React Aria),
// and, while steepness is on, its legend underneath.
export default function LayerSwitch({ layer, satellite, note, onChange }: { layer: Layer; satellite: boolean; note?: string; onChange: (l: Layer) => void }) {
  const opts: [Layer, string][] = [['map', 'Map'], ...(satellite ? [['satellite', 'Satellite'] as [Layer, string]] : []), ['steep', 'Steepness']];
  return (
    <div className="layers">
      <MenuTrigger>
        <Button className="layers-btn" aria-label="Map layers">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 3l9 5-9 5-9-5 9-5z" /><path d="M3 13l9 5 9-5" /></svg>
        </Button>
        <Popover className="layers-menu" placement="bottom end" offset={6}>
          <Menu aria-label="Map layers" selectionMode="single" selectedKeys={[layer]} disallowEmptySelection
            onSelectionChange={k => { const v = [...k][0] as Layer | undefined; if (v) onChange(v); }}>
            {opts.map(([v, t]) => <MenuItem key={v} id={v}>{t}</MenuItem>)}
          </Menu>
        </Popover>
      </MenuTrigger>
      {layer === 'steep' && note && <p className="legend legend-off" role="status">{note}</p>}
      {layer === 'steep' && !note && (
        <div className="legend" role="img" aria-label={`Steepness: ${SLOPE_BANDS.map(b => `${b.from}%`).join(', ')} and up`}>
          {SLOPE_BANDS.map(b => <span key={b.from}><i style={{ background: b.color }} />{b.from}%</span>)}
        </div>
      )}
    </div>
  );
}
