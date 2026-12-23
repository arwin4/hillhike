import './GenIcon.css';

// "Generate your own hikes": a loop half walked, half still to come (Arwin's pick, 23 Dec).
// While hikes are being generated (`live`), the dotted half keeps drawing itself in, anticlockwise
// (Arwin, 23 Dec: the clockwise first version was "the wrong way round").
export default function GenIcon({ size = 18, live = false }: { size?: number; live?: boolean }) {
  return (
    <svg className={`gen-icon${live ? ' live' : ''}`} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M12 20c4.6 0 8-2.9 8-7.2C20 8.4 16.8 4.6 13 4.2" />
      <path className="todo" d="M9.8 4.4c-3.4.7-5.8 3.8-5.8 7.8 0 4.4 3 7.2 6.2 7.7" pathLength="20" />
      <circle cx="12" cy="20" r="2.6" fill="currentColor" stroke="none" />
    </svg>
  );
}
