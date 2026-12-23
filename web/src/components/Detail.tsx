import { useEffect, useMemo, useState } from 'react';
import Preview from './Preview';
import Profile from './Profile';
import Surface from './Surface';
import StartIcon from './StartIcon';
import { ReportLoop } from './Feedback';
import { fmtAway, fmtDist, fmtUp } from '../units';
import Grade from './Grade';
import { title } from '../model';
import { toGpx, type FoundLoop } from '../search';
import copy from '../copy.json';

// the GPX made on the device carries the same line as the page, as the published files do
const esc = (t: string) => t.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const withDisclaimer = (g: string) => g.replace(/(<gpx[^>]*>)/, `$1\n<metadata><desc>${esc(copy.disclaimer)}</desc></metadata>`);
import { isSheet, type Index, type Loop, type LoopDetail } from '../data';
import './Detail.css';

export default function Detail({ loop, detail, away, reliefs, onBack, onShowStart, onForget }: { loop: Loop; detail: LoopDetail | null; away: number | null; reliefs?: Index['reliefs']; onBack: () => void; onShowStart?: () => void; onForget?: () => void }) {
  const [copied, setCopied] = useState(false);
  // a loop made on this device has no file on the server: build it here
  const gpx = useMemo(() => 'ele' in loop ? URL.createObjectURL(new Blob([withDisclaimer(toGpx(loop as FoundLoop))], { type: 'application/gpx+xml' }))
    : loop.gpx ? `/${loop.gpx}` : null, [loop]);
  useEffect(() => () => { if (gpx?.startsWith('blob:')) URL.revokeObjectURL(gpx); }, [gpx]);
  const share = async () => {
    const url = location.href;
    try {
      if (navigator.share) await navigator.share({ title: `${title(loop)} · Too Flat`, url });
      else { await navigator.clipboard.writeText(url); setCopied(true); setTimeout(() => setCopied(false), 2000); }
    } catch { /* the share sheet was closed */ }
  };
  return (
    <article className="detail">
      {/* stays at the top while the panel scrolls (Arwin, 23 Dec) */}
      <div className="backbar"><button type="button" className="back" onClick={onBack}>← All loops</button></div>
      <h1>{title(loop)}</h1>
      <p className="lede start"><StartIcon kind={loop.kind} />
        {/* plain text to the eye; a tap brings the loop back into view and pings its start */}
        {onShowStart ? <button type="button" className="startlink" onClick={onShowStart} aria-label={`${loop.name}: show the start on the map`}>{loop.name}</button> : loop.name}
        {away !== null ? ` · ${fmtAway(away)}` : ''}</p>
      <dl className="stats">
        <div><dt>Length</dt><dd>{fmtDist(loop.km)}</dd></div>
        <div><dt>Climbing</dt><dd>{fmtUp(loop.gain)}</dd></div>
        <div><dt>Steepness</dt><dd><Grade mPerKm={loop.gain_per_km} /></dd></div>
      </dl>
      {/* the small map stays in the panel: it shows the whole loop at a glance beside the big map */}
      <div className="pvbox detail-pv"><Preview loop={detail ? { ...loop, line: detail.line } /* the full route, not the list's simplified one */ : loop} relief={loop.relief ? reliefs?.[loop.relief] : undefined} wide={560} tag={false} aspect={isSheet() ? 3 : 2.2} /></div>
      {detail ? <Profile ele={detail.ele} km={loop.km} /> : <div className="profile placeholder" aria-hidden="true" />}
      {detail && <Surface runs={detail.surface} km={loop.km} />}
      <div className="actions">
        {gpx && <a className="btn primary wide" href={gpx} download={'ele' in loop ? `too-flat-${Math.round(loop.km)}km.gpx` : true}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14" /></svg>
          Download GPX</a>}
        <a className="btn" href={`https://www.google.com/maps/dir/?api=1&destination=${loop.start[1]},${loop.start[0]}`} target="_blank" rel="noopener">Directions to start</a>
        <button type="button" className="btn" onClick={share}>{copied ? 'Link copied' : 'Share'}</button>
      </div>
      <p className="disclaimer">{copy.disclaimer}</p>
      {onForget && <button type="button" className="linkish forget" onClick={onForget}>Remove from your hikes</button>}
      <ReportLoop key={loop.id} loopId={loop.id} />
    </article>
  );
}
