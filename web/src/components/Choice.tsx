import './Choice.css';

// A row of pill-shaped radio buttons under a small heading: one pick from a few.
export default function Choice<V extends string | boolean>({ name, legend, value, options, disabled, onChange }: {
  name: string; legend: string; value: V; options: [V, string][]; disabled?: boolean; onChange: (v: V) => void;
}) {
  return (
    <fieldset className="chips" disabled={disabled}>
      <legend>{legend}</legend>
      {options.map(([v, t]) => (
        <label key={String(v) || 'any'}>
          <input type="radio" name={name} value={String(v)} checked={value === v} onChange={() => onChange(v)} /><span>{t}</span>
        </label>
      ))}
    </fieldset>
  );
}
