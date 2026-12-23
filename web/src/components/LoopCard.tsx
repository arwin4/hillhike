import Preview from './Preview';
import StartIcon from './StartIcon';
import { fmtAway, fmtDist, fmtUp } from '../units';
import Grade from './Grade';
import { title } from '../model';
import type { FoundLoop } from '../search';
import type { Loop, Relief } from '../data';
import './LoopCard.css';

export default function LoopCard({ l, d, relief, hot, onPick, onHover, style }: { l: Loop; d: number | null; relief?: Relief; hot: boolean; onPick: (id: string) => void; onHover: (id: string | null) => void; style?: React.CSSProperties }) {
  return (
    <li style={style}>
      <button type="button" className={`card${hot ? ' hot' : ''}`} onClick={() => onPick(l.id)}
        onMouseEnter={() => onHover(l.id)} onMouseLeave={() => onHover(null)} onFocus={() => onHover(l.id)} onBlur={() => onHover(null)}>
        {/* the climb flag on the left; length and grade on the map, bottom right (Arwin, 23 Dec) */}
        <span className="pvbox"><Preview loop={l} relief={relief} /><span className="tag">↑ {fmtUp(l.gain)}</span>
          <span className="facts">{fmtDist(l.km)}<Grade mPerKm={l.gain_per_km} /></span></span>
        <span className="body">
          <span className="name">{title(l)}</span>
          <span className="meta"><StartIcon kind={l.kind} />{'startKm' in l ? ((l as FoundLoop).startKm < 0.1 ? l.name : `${l.name} · ${fmtAway((l as FoundLoop).startKm)}`) : d !== null ? fmtAway(d) : l.name}</span>
        </span>
      </button>
    </li>
  );
}
