import LoopCard from './LoopCard';
import { Hint } from './Note';
import Choice from './Choice';
import { fmtAtLeast, roundDist, unitDist, useUnits } from '../units';
import { SPEC_KM, type Here, type Spec } from '../model';
import type { FoundLoop, Progress } from '../search';
import type { Index } from '../data';
import './MakeFlow.css';

// Making new loops on this device: its own short flow. Where from, how long, how hilly, then the
// loops as they come. The choices start from the list's filters but never change them.
export default function MakeFlow({ origin, makeState, spec, onSpec, making, found, reliefs, hovered, onPick, onHover, onMake, onStop, onAgain, onBack, onShowWhere, pinLabel }: {
  pinLabel?: string | null;
  origin: Here | null; makeState: 'wait' | 'ok' | 'outside'; spec: Spec; onSpec: (s: Spec) => void;
  making: (Progress & { from: string; kept: number }) | null; found: FoundLoop[]; reliefs?: Index['reliefs'];
  hovered: string | null; onPick: (id: string) => void; onHover: (id: string | null) => void;
  onMake: () => void; onStop: () => void; onAgain: () => void; onBack: () => void; onShowWhere?: () => void;
}) {
  useUnits();
  const made = found.filter(l => l.region !== 'Shared loop');
  const choice = <K extends keyof Spec>(k: K, opts: [Spec[K], string][], legend: string) => (
    <Choice<Spec[K]> name={k} legend={legend} value={spec[k]} options={opts} disabled={!!making} onChange={v => onSpec({ ...spec, [k]: v })} />
  );
  const km = (k: Spec['len']) => `${roundDist(SPEC_KM[k][0])}–${roundDist(SPEC_KM[k][1])} ${unitDist()}`;
  const r = making?.rejected;
  const why = !r ? '' : r.paved > 0 && r.paved >= Math.max(r.length, r.reuse) ? 'No loop with under 10% tarmac from here. Try a spot nearer the hills.'
    : spec.climb && making && making.found > made.length ? 'Loops from here are flatter than that. Try less climbing or a spot nearer the hills.'
    : r.length > r.reuse ? 'No loop of this length from here. Try another length.' : 'No loop from here. Try a spot nearer the hills.';
  return (
    <article className="flow">
      <button type="button" className="back" onClick={onBack}>← All loops</button>
      <h1>Make new loops</h1>
      {choice('exact', [[false, origin ? `Around ${origin.mine ? 'you' : origin.label}` : 'Around here'], [true, 'Exact spot']], 'Start')}
      {spec.exact && <Hint id="make-pin">{pinLabel ? <>Start near <b>{pinLabel}</b></> : 'Tap or drag the pin on the map.'}</Hint>}
      {makeState === 'outside' && <p className="note small where" id="make-where">Not here yet: only inside the shaded area.
        {onShowWhere && <button type="button" className="linkish" onClick={onShowWhere}>Show where</button>}</p>}
      {choice('len', [['short', `Short · ${km('short')}`], ['mid', `Medium · ${km('mid')}`], ['long', `Long · ${km('long')}`]], 'Length')}
      {choice('climb', [['', 'Any'], ['30', fmtAtLeast(30)], ['40', fmtAtLeast(40)]], 'Climbing')}
      {!making && <button type="button" className="btn primary wide" onClick={onMake} disabled={makeState !== 'ok'} aria-describedby={makeState === 'outside' ? 'make-where' : undefined}>Make loops</button>}
      {making && <>
        <h2 className="listhead making" aria-live="polite">{making.done ? `${made.length} new loop${made.length === 1 ? '' : 's'}` : `Making loops… ${made.length} so far`}
          {making.done ? <button type="button" className="clear" onClick={onAgain}>Change</button> : <button type="button" className="clear" onClick={onStop}>Stop</button>}</h2>
        {making.fellBack && <Hint live>Nothing from that exact spot. These start nearby.</Hint>}
        {making.done && !made.length && <p className="note" role="status">{why}</p>}
        {!!made.length && <ol className="loops">{made.map(l => <LoopCard key={l.id} l={l} d={null} relief={l.relief ? reliefs?.[l.relief] : undefined} hot={hovered === l.id} onPick={onPick} onHover={onHover} />)}</ol>}
      </>}
    </article>
  );
}
