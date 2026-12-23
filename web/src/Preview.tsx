import type { Loop, Relief } from './data';

// A small map of one loop on its hill area's relief image, like the cards on the old loop pages.
// Plain SVG: no map instance per card, and it shows before the big map has loaded its tiles.
const A = 2.2; // width to height

export default function Preview({ loop, relief }: { loop: Loop; relief?: Relief }) {
  const kx = Math.cos((loop.start[1] * Math.PI) / 180);
  const X = (lng: number) => lng * kx, Y = (lat: number) => -lat;
  const [w, s, e, n] = loop.bbox;
  const lx0 = X(w), lx1 = X(e), ly0 = Y(n), ly1 = Y(s);
  let x0 = lx0, x1 = lx1, y0 = ly0, y1 = ly1;
  const pad = Math.max(x1 - x0, y1 - y0) * 0.12;
  x0 -= pad; x1 += pad; y0 -= pad; y1 += pad;
  // grow the box to the preview's shape so the whole loop shows
  const bw = x1 - x0, bh = y1 - y0;
  if (bw / bh < A) { const g = (bh * A - bw) / 2; x0 -= g; x1 += g; } else { const g = (bw / A - bh) / 2; y0 -= g; y1 += g; }
  // slide the box over the relief image where it overhangs, as far as the loop stays inside,
  // so the card shows terrain edge to edge instead of a blank strip
  if (relief) {
    const shift = (a0: number, a1: number, r0: number, r1: number, l0: number, l1: number) => {
      const want = a0 < r0 ? r0 - a0 : a1 > r1 ? r1 - a1 : 0;
      return Math.min(Math.max(want, l1 - a1), l0 - a0);
    };
    const dx = shift(x0, x1, X(relief.bounds[0][0]), X(relief.bounds[1][0]), lx0, lx1);
    const dy = shift(y0, y1, Y(relief.bounds[1][1]), Y(relief.bounds[0][1]), ly0, ly1);
    x0 += dx; x1 += dx; y0 += dy; y1 += dy;
  }
  const pts = loop.line.map(([lng, lat]) => `${X(lng).toFixed(5)},${Y(lat).toFixed(5)}`).join(' ');
  const r = (x1 - x0) * 0.02;
  return (
    <svg className="pv" viewBox={`${x0} ${y0} ${x1 - x0} ${y1 - y0}`} preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {relief && <image href={`/${relief.img}`} x={X(relief.bounds[0][0])} y={Y(relief.bounds[1][1])}
        width={X(relief.bounds[1][0]) - X(relief.bounds[0][0])} height={relief.bounds[1][1] - relief.bounds[0][1]} preserveAspectRatio="none" />}
      <polyline className="rc" points={pts} />
      <polyline className="rl" points={pts} />
      <circle cx={X(loop.start[0])} cy={Y(loop.start[1])} r={r} className="st" style={{ strokeWidth: r * 0.55 }} />
    </svg>
  );
}
