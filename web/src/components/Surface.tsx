import { fmtDist, useUnits } from '../units';
import type { SurfaceRun } from '../data';
import './Surface.css';

const NAMES = { paved: 'Tarmac', gravel: 'Gravel', earth: 'Path' } as const;

/** What underfoot, along the same distance axis as the profile above it. Guessed stretches (no
 *  surface tag in OpenStreetMap) are drawn lighter and hatched. */
export default function Surface({ runs, km }: { runs?: SurfaceRun[]; km: number }) {
  useUnits();
  if (!runs?.length) return null;
  const total = km * 1000, W = 400;
  const parts = runs.map(([from, kind, src], i) => ({ from, to: i + 1 < runs.length ? runs[i + 1][0] : total, kind, src }));
  const sum = (k: SurfaceRun[1]) => parts.filter(p => p.kind === k).reduce((s, p) => s + p.to - p.from, 0) / 1000;
  const kinds = (['earth', 'gravel', 'paved'] as const).filter(k => sum(k) > 0);
  return (
    <figure className="surface">
      <svg viewBox={`0 0 ${W} 10`} preserveAspectRatio="none" aria-hidden="true">
        <defs><pattern id="sf-hatch" width="4" height="4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="2" height="4" fill="rgb(255 255 255 / .55)" /></pattern></defs>
        {parts.map((p, i) => {
          const x = (p.from / total) * W, w = Math.max(((p.to - p.from) / total) * W, 0.6);
          return <g key={i}><rect className={p.kind} x={x} y="0" width={w} height="10" />{p.src === 'guess' && <rect x={x} y="0" width={w} height="10" fill="url(#sf-hatch)" />}</g>;
        })}
      </svg>
      <figcaption>
        {kinds.map(k => <span key={k}><i className={k} aria-hidden="true" />{NAMES[k]} {fmtDist(sum(k))}</span>)}
        {parts.some(p => p.src === 'guess') && <span className="guess"><i aria-hidden="true" />guessed</span>}
      </figcaption>
    </figure>
  );
}
