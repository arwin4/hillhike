import { useEffect, useRef } from 'react';
import { isSheet } from '../data';
import type { Sheet } from '../model';
import './Sheet.css';

// Dragging the phone sheet. The stops match the CSS: full at 0, half leaves 52dvh showing,
// closed leaves just the tab. The sheet follows the finger and settles on the nearest stop, or
// carries on to the next one when flicked.
type Drag = { y: number; t: number; base: number; stops: Record<Sheet, number>; panel: HTMLElement };
const ORDER: Sheet[] = ['full', 'half', 'closed'];

function startDrag(panel: HTMLElement, sheet: Sheet, y: number, t: number): Drag {
  const h = panel.offsetHeight, tab = panel.querySelector<HTMLElement>('.grip')?.offsetHeight ?? 44;
  const stops = { full: 0, half: Math.max(0, h - innerHeight * 0.52), closed: h - tab - 8 };
  return { y, t, base: stops[sheet], stops, panel };
}
function moveDrag(d: Drag, y: number) {
  d.panel.style.transition = 'none';
  d.panel.style.translate = `0 ${Math.min(d.stops.closed, Math.max(0, d.base + y - d.y))}px`;
}
function endDrag(d: Drag, y: number, t: number): Sheet {
  const dy = y - d.y, v = dy / Math.max(1, t - d.t), pos = d.base + dy;
  d.panel.style.transition = '';
  d.panel.style.translate = '';
  const nearest = (c: Sheet[]) => c.reduce((a, b) => (Math.abs(d.stops[b] - pos) < Math.abs(d.stops[a] - pos) ? b : a));
  const ahead = ORDER.filter(k => (v < 0 ? d.stops[k] < pos : d.stops[k] > pos));
  return Math.abs(v) > 0.5 && ahead.length ? nearest(ahead) : nearest(ORDER);
}

// Touch anywhere on the sheet drags it (Arwin, 23 Dec), except where the list should scroll:
// when the sheet is full, a drag scrolls the list, and only pulls the sheet down from the top.
// Touch events, because only a non-passive touchmove can stop the browser's own scrolling.
export function useSheetTouch(panel: React.RefObject<HTMLElement | null>, sheet: Sheet, onChange: (s: Sheet) => void) {
  const live = useRef({ sheet, onChange });
  live.current = { sheet, onChange };
  useEffect(() => {
    const el = panel.current;
    if (!el) return;
    let start: { y: number; t: number; scroll: HTMLElement | null } | null = null;
    let drag: Drag | null = null;
    const onStart = (e: TouchEvent) => {
      if (e.touches.length !== 1 || !isSheet()) { start = null; return; }
      start = { y: e.touches[0].clientY, t: e.timeStamp, scroll: el.querySelector('.scroll') };
      drag = null;
    };
    const onMove = (e: TouchEvent) => {
      if (!start) return;
      const y = e.touches[0].clientY, dy = y - start.y;
      if (!drag) {
        if (Math.abs(dy) < 8) return;
        const atTop = (start.scroll?.scrollTop ?? 0) <= 0;
        if (live.current.sheet === 'full' && !(atTop && dy > 0)) { start = null; return; } // let the list scroll
        drag = startDrag(el, live.current.sheet, start.y, start.t);
      }
      e.preventDefault();
      moveDrag(drag, y);
    };
    const onEnd = (e: TouchEvent) => {
      if (drag) live.current.onChange(endDrag(drag, e.changedTouches[0].clientY, e.timeStamp));
      start = null; drag = null;
    };
    el.addEventListener('touchstart', onStart, { passive: true });
    el.addEventListener('touchmove', onMove, { passive: false });
    el.addEventListener('touchend', onEnd);
    el.addEventListener('touchcancel', onEnd);
    return () => {
      el.removeEventListener('touchstart', onStart);
      el.removeEventListener('touchmove', onMove);
      el.removeEventListener('touchend', onEnd);
      el.removeEventListener('touchcancel', onEnd);
    };
  }, [panel]);
}

// The pull tab: a tap toggles the sheet; with a mouse it can be dragged too (touch is handled
// for the whole sheet above).
export function Grip({ sheet, onChange }: { sheet: Sheet; onChange: (s: Sheet) => void }) {
  const drag = useRef<Drag | null>(null);
  const dragged = useRef(false);
  const down = (e: React.PointerEvent<HTMLButtonElement>) => {
    const panel = e.currentTarget.closest<HTMLElement>('.panel');
    dragged.current = false; // a drag swallows only its own click, never the next tap
    if (!panel || e.pointerType !== 'mouse' || e.button > 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    drag.current = startDrag(panel, sheet, e.clientY, e.timeStamp);
  };
  const move = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d || (!dragged.current && Math.abs(e.clientY - d.y) < 6)) return;
    dragged.current = true;
    moveDrag(d, e.clientY);
  };
  const up = (e: React.PointerEvent) => {
    const d = drag.current;
    drag.current = null;
    if (d && dragged.current) onChange(endDrag(d, e.clientY, e.timeStamp));
  };
  const label = sheet === 'closed' ? 'Show the list' : sheet === 'half' ? 'Hide the list' : 'Show more map';
  return (
    <button type="button" className="grip" aria-expanded={sheet !== 'closed'}
      onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
      onClick={() => { if (dragged.current) dragged.current = false; else onChange(sheet === 'closed' ? 'half' : sheet === 'half' ? 'closed' : 'half'); }}>
      <span aria-hidden="true" /><span className="sr">{label}</span>
    </button>
  );
}
