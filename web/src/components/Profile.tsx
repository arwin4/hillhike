import './Profile.css';
import { fmtDist, fmtUp, unitUp, useUnits } from '../units';

// Elevation profile: filled area under an ink line, with the distance and height range labelled.
export default function Profile({ ele, km, height = 96 }: { ele: number[]; km: number; height?: number }) {
  useUnits();
  if (ele.length < 2) return null;
  const W = 400, H = height, lo = Math.min(...ele), hi = Math.max(...ele), n = ele.length - 1;
  const y = (v: number) => H - 4 - ((v - lo) / Math.max(hi - lo, 1)) * (H - 12);
  const d = ele.map((v, i) => `${i ? 'L' : 'M'}${((i / n) * W).toFixed(1)} ${y(v).toFixed(1)}`).join('');
  return (
    <figure className="profile">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`Elevation profile over ${fmtDist(km)}, from ${fmtUp(lo)} to ${fmtUp(hi)}`}>
        <path className="area" d={`${d}L${W} ${H}L0 ${H}Z`} />
        <path className="line" d={d} />
      </svg>
      <figcaption><span>0</span><span>{fmtUp(lo).replace(` ${unitUp()}`, '')}–{fmtUp(hi)}</span><span>{fmtDist(km)}</span></figcaption>
    </figure>
  );
}
