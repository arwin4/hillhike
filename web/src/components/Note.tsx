import type { ReactNode } from 'react';
import './Note.css';

// Two kinds of message, kept apart so neutral text never looks like a problem (Arwin, 23 Dec):
// a Hint is quiet text (what to do next, what is happening); a Warning is the tinted box, only
// for something that went wrong or can't be done.
type Props = { children: ReactNode; id?: string; live?: boolean; className?: string };

export function Hint({ children, id, live, className }: Props) {
  return <p className={`hint${className ? ` ${className}` : ''}`} id={id} role={live ? 'status' : undefined}>{children}</p>;
}

export function Warning({ children, id, live = true, className }: Props) {
  return <p className={`note${className ? ` ${className}` : ''}`} id={id} role={live ? 'status' : undefined}>{children}</p>;
}
