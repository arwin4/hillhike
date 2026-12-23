import { Button, Menu, MenuItem, MenuSection, MenuTrigger, Popover, Separator } from 'react-aria-components';
import { SLOPE_BANDS } from './slope';
import type { Layer } from './MapView';
import './LayerSwitch.css';

// One small control for the map's look: a button that opens a menu (React Aria):
// the base map, map or satellite, and steepness as an overlay on either; its legend underneath.
export default function LayerSwitch({ layer, steep, satellite, note, onLayer, onSteep }: {
  layer: Layer; steep: boolean; satellite: boolean; note?: string; onLayer: (l: Layer) => void; onSteep: (on: boolean) => void;
}) {
  return (
    <div className="layers">
      <MenuTrigger>
        <Button className={`layers-btn${steep ? ' on' : ''}`} aria-label="Map layers">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" aria-hidden="true">
            <path d="M12 3l9 5-9 5-9-5 9-5z" /><path d="M3 13l9 5 9-5" /></svg>
        </Button>
        <Popover className="layers-menu" placement="bottom end" offset={6}>
          <Menu aria-label="Map layers" shouldCloseOnSelect>
            {satellite && (
              <MenuSection selectionMode="single" selectedKeys={[layer]} disallowEmptySelection
                onSelectionChange={k => { const v = [...k][0] as Layer | undefined; if (v) onLayer(v); }}>
                <MenuItem id="map">Map</MenuItem>
                <MenuItem id="satellite">Satellite</MenuItem>
              </MenuSection>
            )}
            {satellite && <Separator />}
            {/* an overlay on either base map: on or off, with a tick */}
            <MenuSection selectionMode="multiple" selectedKeys={steep ? ['steep'] : []} onSelectionChange={k => onSteep([...k].includes('steep'))}>
              <MenuItem id="steep" textValue="Steepness">{({ isSelected }) => <><span>Steepness</span><span className="tick" aria-hidden="true">{isSelected ? '✓' : ''}</span></>}</MenuItem>
            </MenuSection>
          </Menu>
        </Popover>
      </MenuTrigger>
      {steep && note && <p className="legend legend-off" role="status">{note}</p>}
      {steep && !note && (
        <div className="legend" role="img" aria-label={`Steepness: ${SLOPE_BANDS.map(b => `${b.from}%`).join(', ')} and up`}>
          {SLOPE_BANDS.map(b => <span key={b.from}><i style={{ background: b.color }} />{b.from}%</span>)}
        </div>
      )}
    </div>
  );
}
