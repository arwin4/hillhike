import LoopCard from './LoopCard';
import GenIcon from './GenIcon';
import { Hint, Warning } from './Note';
import Choice from './Choice';
import { roundDist, unitDist, useUnits } from '../units';
import { SPEC_KM, gradesText, type Here, type Spec } from '../model';
import GradePicker from './GradePicker';
import type { FoundLoop, Progress } from '../search';
import type { Index } from '../data';
import './MakeFlow.css';

// Making new loops on this device: its own short flow. Where from, how long, how hilly, then the
// loops as they come. The choices start from the list's filters but never change them.
export default function MakeFlow({ origin, makeState, spec, onSpec, making, found, reliefs, hovered, onPick, onHover, onMake, onStop, onAgain, onBack, onShowRegions, regionPick, onEndRegions, hillier = [], search, pinLabel }: {
  pinLabel?: string | null;
  origin: Here | null; makeState: 'wait' | 'ok' | 'outside'; spec: Spec; onSpec: (s: Spec) => void;
  making: (Progress & { from: string; kept: number; max: number }) | null; found: FoundLoop[]; reliefs?: Index['reliefs'];
  hovered: string | null; onPick: (id: string) => void; onHover: (id: string | null) => void;
  onMake: () => void; onStop: () => void; onAgain: () => void; onBack: () => void; onShowRegions?: () => void; regionPick?: boolean; onEndRegions?: () => void; hillier?: { label: string; go: () => void }[]; search?: React.ReactNode;
}) {
  useUnits();
  const made = found.filter(l => l.region !== 'Shared loop');
  const choice = <K extends 'len' | 'exact'>(k: K, opts: [Spec[K], string][], legend: string) => (
    <Choice<Spec[K]> name={k} legend={legend} value={spec[k]} options={opts} disabled={!!making} onChange={v => onSpec({ ...spec, [k]: v })} />
  );
  const km = (k: Spec['len']) => `${roundDist(SPEC_KM[k][0])}–${roundDist(SPEC_KM[k][1])}`;
  const startLabel = origin ? (origin.mine ? 'Near you' : origin.label.startsWith('the map') ? 'Map centre' : origin.label) : 'Map centre';
  const r = making?.rejected;
  const why = !r ? '' : r.paved > 0 && r.paved >= Math.max(r.length, r.reuse) ? 'No loop with under 10% tarmac from here. Try a spot nearer the hills.'
    : spec.climb.length && making && making.found > made.length ? 'Loops from here are flatter than that. Try less climbing or a spot nearer the hills.'
    : r.length > r.reuse ? 'No loop of this length from here. Try another length.' : 'No loop from here. Try a spot nearer the hills.';
  return (
    <article className="flow">
      <button type="button" className="back" onClick={onBack}>← All loops</button>
      <h1>Generate your own hikes</h1>
      {/* while making and after, the choices fold into one line, so the map gets the room */}
      {making && <p className="spec-line">{spec.exact ? 'Exact spot' : startLabel} · {km(spec.len)} {unitDist()} · {gradesText(spec.climb)}</p>}
      {/* picking a region: the map has the job, so the step shows only how to get back */}
      {!making && regionPick && <div className="where-box">
        <Hint id="make-where" live>Tap a region on the map.</Hint>
        <button type="button" className="btn" onClick={onEndRegions}>Back to the hikes</button>
      </div>}
      {!making && !regionPick && <>
      {choice('exact', [[false, startLabel], [true, 'Exact spot']], 'Start')}
      {spec.exact && <Hint id="make-pin">{pinLabel ? <>Start near <b>{pinLabel}</b></> : 'Tap or drag the pin on the map.'}</Hint>}
      {makeState === 'outside' && <div className="where-box">
        <Warning id="make-where" live={false} className="small">Generating doesn’t work here yet.</Warning>
        {/* one button shows every region on the map, hikes hidden (Arwin, 24 Dec) */}
        <button type="button" className="btn" onClick={onShowRegions}>Show where it works</button>
        {search}
      </div>}
      {choice('len', [['short', km('short')], ['mid', km('mid')], ['long', km('long')]], `Length, ${unitDist()}`)}
      <GradePicker id="m-climb" value={spec.climb} disabled={!!making} onChange={climb => onSpec({ ...spec, climb })} />
      <button type="button" className="btn primary wide" onClick={onMake} disabled={makeState !== 'ok'} aria-describedby={makeState === 'outside' ? 'make-where' : undefined}>Generate hikes</button>
      </>}
      {making && !making.done && (
        <section className="seeking" aria-labelledby="seek-head">
          <h2 className="listhead making" id="seek-head"><span className="seek-title"><GenIcon live />Generating</span>
            <button type="button" className="clear" onClick={onStop}>Stop</button></h2>
          {/* one pip per loop wanted; each fills as the search keeps a loop. The bar is the tries. */}
          <ol className="pips" aria-label={`${making.kept} of 5 loops found`}>
            {[0, 1, 2, 3, 4].map(i => <li key={i} className={i < making.kept ? 'on' : ''} />)}
          </ol>
          <div className="seek-bar" role="progressbar" aria-label="Routes tried" aria-valuemin={0} aria-valuemax={making.max} aria-valuenow={Math.min(making.tried, making.max)}>
            <i style={{ inlineSize: `${Math.max(4, Math.min(100, (100 * making.tried) / making.max))}%` }} />
          </div>
          <Hint live>{making.kept ? `${making.kept} loop${making.kept === 1 ? '' : 's'} so far` : 'Trying routes'} · {making.tried} tried</Hint>
          {making.fellBack && <Hint live>Nothing from that exact spot. Trying starts nearby.</Hint>}
        </section>
      )}
      {making?.done && <>
        <h2 className="listhead making" aria-live="polite">{`${made.length} new hike${made.length === 1 ? '' : 's'}`}
          <button type="button" className="clear" onClick={onAgain}>Change</button></h2>
        {making.fellBack && !!made.length && <Hint>Nothing from that exact spot. These start nearby.</Hint>}
        {!made.length && <Warning>{why}</Warning>}
        {!made.length && !!hillier.length && <div className="regions">{hillier.map(h => <button key={h.label} type="button" className="btn" onClick={h.go}>{h.label}</button>)}</div>}
        {!!made.length && <ol className="loops arrive">{made.map((l, i) => <LoopCard key={l.id} l={l} d={null} relief={l.relief ? reliefs?.[l.relief] : undefined} hot={hovered === l.id} onPick={onPick} onHover={onHover} style={{ '--i': i } as React.CSSProperties} />)}</ol>}
      </>}
    </article>
  );
}
