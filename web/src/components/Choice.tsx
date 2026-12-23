import { Label, Radio, RadioGroup } from 'react-aria-components';
import './Choice.css';

// A segmented control under a small heading: one pick from a few. React Aria
// handles the keyboard (arrow keys move the pick) and the radio-group semantics.
export default function Choice<V extends string | boolean>({ name, legend, value, options, disabled, onChange }: {
  name: string; legend: string; value: V; options: [V, string][]; disabled?: boolean; onChange: (v: V) => void;
}) {
  const key = (v: V) => String(v);
  return (
    <RadioGroup className="chips" name={name} value={key(value)} isDisabled={disabled} orientation="horizontal"
      onChange={k => { const o = options.find(([v]) => key(v) === k); if (o) onChange(o[0]); }}>
      <Label className="chips-label">{legend}</Label>
      <div className="chips-row">
        {options.map(([v, t]) => <Radio key={key(v) || 'any'} value={key(v)}>{t}</Radio>)}
      </div>
    </RadioGroup>
  );
}
