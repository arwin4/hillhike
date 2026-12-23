import { ToggleButton, ToggleButtonGroup } from 'react-aria-components';
import { GRADES } from '../model';
import './Choice.css';

/** Any mix of the four steepness grades, as one joined row of toggles; none picked means any
 *  (Arwin, 23 Dec: steeper isn't always better, so an easy hike must be findable too). */
export default function GradePicker({ id, value, disabled, onChange }: { id: string; value: number[]; disabled?: boolean; onChange: (v: number[]) => void }) {
  return (
    <div className="chips grades">
      <span className="chips-label" id={`${id}-label`}>Steepness</span>
      <ToggleButtonGroup className="chips-row" selectionMode="multiple" aria-labelledby={`${id}-label`} isDisabled={disabled}
        selectedKeys={value.map(String)} onSelectionChange={k => onChange([...k].map(Number).sort())}>
        {GRADES.map((g, i) => <ToggleButton key={i} id={String(i)} className="react-aria-Radio">{g.name}</ToggleButton>)}
      </ToggleButtonGroup>
    </div>
  );
}
