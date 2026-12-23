import Preview from './Preview';
import StartIcon from './StartIcon';
import { fmtAway, fmtDist, fmtUp } from '../units';
import Grade from './Grade';
import GenIcon from './GenIcon';
import { title } from '../model';
import type { FoundLoop } from '../search';
import type { Loop, Relief } from '../data';
import './LoopCard.css';

export default function LoopCard({ l, d, relief, hot, top = false, onPick, onHover, style }: { l: Loop; d: number | null; relief?: Relief; hot: boolean; top?: boolean; onPick: (id: string) => void; onHover: (id: string | null) => void; style?: React.CSSProperties }) {
  return (
    <li style={style}>
      <button type="button" className={`card${hot ? ' hot' : ''}${top ? ' top' : ''}`} onClick={() => onPick(l.id)}
        onPointerEnter={e => { if (e.pointerType === 'mouse') onHover(l.id); }} onPointerLeave={e => { if (e.pointerType === 'mouse') onHover(null); }}
        onFocus={e => { if (e.currentTarget.matches(':focus-visible')) onHover(l.id); }} onBlur={() => onHover(null)}>
        {/* the climb flag on the left; length and grade on the map, bottom right (Arwin, 23 Dec) */}
        <span className="pvbox"><Preview loop={l} relief={relief} aspect={top ? 1.7 : undefined} />{top && <span className="pick">Top pick</span>}<span className="tag">↑ {fmtUp(l.gain)}</span>
          <span className="facts">{fmtDist(l.km)}<Grade mPerKm={l.gain_per_km} /></span></span>
        <span className="body">
          <span className="name">{'recipe' in l && <><GenIcon size={16} /><span className="sr">Generated: </span></>}{title(l)}</span>
          {top && !!l.qwhy?.length && <span className="why">{l.qwhy.join(' · ')}</span>}
          <span className="meta"><StartIcon kind={l.kind} />{'startKm' in l ? ((l as FoundLoop).startKm < 0.1 ? l.name : `${l.name} · ${fmtAway((l as FoundLoop).startKm)}`) : d !== null ? fmtAway(d) : l.name}</span>
        </span>
      </button>
    </li>
  );
}
