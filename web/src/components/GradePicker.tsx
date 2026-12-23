import { ToggleButton, ToggleButtonGroup } from 'react-aria-components';
import { GRADES } from '../model';
import Grade from './Grade';
import './Choice.css';

/** Any mix of the four steepness grades, as one joined row of toggles, with "Any" first and on
 *  when no level is picked, so "nothing picked means all" is visible (Arwin, 23 Dec). */
export default function GradePicker({ id, value, disabled, onChange }: { id: string; value: number[]; disabled?: boolean; onChange: (v: number[]) => void }) {
  return (
    <div className="chips grades">
      <span className="chips-label" id={`${id}-label`}>Steepness</span>
      <ToggleButtonGroup className="chips-row" selectionMode="multiple" aria-labelledby={`${id}-label`} isDisabled={disabled}
        selectedKeys={value.length ? value.map(String) : ['any']}
        onSelectionChange={k => {
          // "Any" and the levels exclude each other: picking Any clears the levels, picking a level
          // turns Any off, and clearing the last level brings Any back
          const keys = [...k].map(String);
          if (keys.includes('any') && value.length) return onChange([]);
          onChange(keys.filter(x => x !== 'any').map(Number).sort());
        }}>
        <ToggleButton id="any" className="react-aria-Radio">Any</ToggleButton>
        {GRADES.map((g, i) => <ToggleButton key={i} id={String(i)} className="react-aria-Radio" aria-label={g.name}><Grade level={i} /></ToggleButton>)}
      </ToggleButtonGroup>
    </div>
  );
}
