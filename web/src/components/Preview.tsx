import { useEffect, useRef, useState } from 'react';
import type { Loop, Relief } from '../data';

// A small map of one loop: the Mapbox outdoors tiles the big map uses when there is a token,
// otherwise the hill area's relief image. Plain SVG in Web Mercator, so it lines up with the big
// map, shows before the big map has loaded, and costs no map instance per card.
declare const __MAPBOX_TOKEN__: string;
const TOKEN = __MAPBOX_TOKEN__;
const A = 2.2; // width to height

// Web Mercator in world units (0–1); drawn relative to the loop's start and scaled up, since a
// loop spans only about 1e-4 of the world and SVG works in single precision
const wx = (lng: number) => (lng + 180) / 360;
const wy = (lat: number) => { const s = Math.sin((lat * Math.PI) / 180); return 0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI); };
const S = 1e6;

/** true once the element has come near the screen: cards far down a long list fetch nothing */
function useNear<T extends Element>() {
  const ref = useRef<T>(null);
  const [near, setNear] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || near) return;
    if (!('IntersectionObserver' in window)) { setNear(true); return; }
    const io = new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { setNear(true); io.disconnect(); } }, { rootMargin: '400px' });
    io.observe(el);
    return () => io.disconnect();
  }, [near]);
  return [ref, near] as const;
}

export default function Preview({ loop, relief, wide = 480, aspect = A, tag = true }: { loop: Loop; relief?: Relief; wide?: number; aspect?: number; tag?: boolean }) {
  const [ref, near] = useNear<SVGSVGElement>();
  const ox = wx(loop.start[0]), oy = wy(loop.start[1]);
  const mx = (lng: number) => (wx(lng) - ox) * S, my = (lat: number) => (wy(lat) - oy) * S;
  const [w, s, e, n] = loop.bbox;
  const lx0 = mx(w), lx1 = mx(e), ly0 = my(n), ly1 = my(s);
  let x0 = lx0, x1 = lx1, y0 = ly0, y1 = ly1;
  const pad = Math.max(x1 - x0, y1 - y0) * 0.1;
  x0 -= pad; x1 += pad; y0 -= pad;
  // extra room at the bottom: the climbing tag sits in the bottom-left corner, clear of the loop
  y1 += pad + (tag ? (ly1 - ly0) * 0.32 : 0);
  // grow the box to the preview's shape so the whole loop shows
  const bw = x1 - x0, bh = y1 - y0;
  if (bw / bh < aspect) { const g = (bh * aspect - bw) / 2; x0 -= g; x1 += g; } else { const g = (bw / aspect - bh) / 2; y0 -= g; y1 += g; }
  const W = x1 - x0, H = y1 - y0;

  // tiles: the zoom that gives about `wide` CSS pixels across, at 512 px a tile
  let tiles: { href: string; x: number; y: number; size: number }[] = [];
  if (TOKEN && near) {
    const z = Math.max(5, Math.min(16, Math.ceil(Math.log2((wide * S) / (W * 512))))); // never below the card's resolution
    const k = 2 ** z, a0 = x0 / S + ox, a1 = x1 / S + ox, b0 = y0 / S + oy, b1 = y1 / S + oy;
    for (let tx = Math.floor(a0 * k); tx <= Math.floor(a1 * k); tx++)
      for (let ty = Math.floor(b0 * k); ty <= Math.floor(b1 * k); ty++)
        tiles.push({ href: `https://api.mapbox.com/styles/v1/mapbox/outdoors-v12/tiles/512/${z}/${tx}/${ty}@2x?access_token=${TOKEN}`,
          x: (tx / k - ox) * S, y: (ty / k - oy) * S, size: S / k });
  } else tiles = [];

  const pts = loop.line.map(([lng, lat]) => `${mx(lng).toFixed(1)},${my(lat).toFixed(1)}`).join(' ');
  const r = W * 0.02;
  return (
    <svg ref={ref} className="pv" viewBox={`${x0} ${y0} ${W} ${H}`} preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {tiles.map(t => <image key={t.href} href={t.href} x={t.x} y={t.y} width={t.size} height={t.size} />)}
      {!TOKEN && relief && near && <image href={`/${relief.img}`} x={mx(relief.bounds[0][0])} y={my(relief.bounds[1][1])}
        width={mx(relief.bounds[1][0]) - mx(relief.bounds[0][0])} height={my(relief.bounds[0][1]) - my(relief.bounds[1][1])} preserveAspectRatio="none" />}
      <polyline className="rc" points={pts} />
      <polyline className="rl" points={pts} />
      <circle cx={mx(loop.start[0])} cy={my(loop.start[1])} r={r} className="st" style={{ strokeWidth: r * 0.55 }} />
    </svg>
  );
}
