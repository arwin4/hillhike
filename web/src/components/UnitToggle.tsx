import { setUnits, useUnits } from '../units';
import './UnitToggle.css';

export default function UnitToggle() {
  const u = useUnits();
  return (
    <span className="units" role="group" aria-label="Units">
      <button type="button" aria-pressed={u === 'metric'} onClick={() => setUnits('metric')}>km</button>
      <button type="button" aria-pressed={u === 'imperial'} onClick={() => setUnits('imperial')}>mi</button>
    </span>
  );
}
