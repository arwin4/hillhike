import './Feedback.css';
import { useId, useState } from 'react';
import type { LngLat } from '../data';

declare const __FEEDBACK_URL__: string;

// Visitors can report a bad loop or ask for loops near them. Both go to a small Cloudflare Worker
// (feedback/ in the repo) and are reviewed once a day. No accounts and no email addresses.
// Empty until the Worker is live; the forms stay hidden until then.
export const FEEDBACK_URL: string = __FEEDBACK_URL__;

type State = 'idle' | 'sending' | 'sent' | 'failed' | 'busy';

async function send(path: string, body: object): Promise<State> {
  try {
    const res = await fetch(`${FEEDBACK_URL}${path}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), keepalive: true,
    });
    return res.ok ? 'sent' : res.status === 429 ? 'busy' : 'failed';
  } catch { return 'failed'; }
}

const failure = (s: State) => s === 'busy'
  ? <p className="note" role="alert">Too many messages today. Try again tomorrow.</p>
  : s === 'failed' ? <p className="note" role="alert">Not sent. Try again.</p> : null;

// The honeypot: hidden from people, filled in by bots, ignored by the Worker when set.
const Trap = () => <input className="trap" type="text" name="website" tabIndex={-1} autoComplete="off" aria-hidden="true" />;

const REASONS: [string, string][] = [
  ['closed', 'A path is closed or blocked'],
  ['unwalkable', 'Private, overgrown or unsafe'],
  ['not-hilly', 'Not hilly or not good'],
  ['start', 'Start is wrong'],
  ['other', 'Something else'],
];

export function ReportLoop({ loopId }: { loopId: string }) {
  const [state, setState] = useState<State>('idle');
  const id = useId();
  if (!FEEDBACK_URL) return null;
  if (state === 'sent') return <p className="note ok" role="status">Thanks, report sent.</p>;
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    setState('sending');
    setState(await send('/report', { loop: loopId, reason: f.get('reason'), note: f.get('note'), website: f.get('website') }));
  };
  return (
    <details className="ask">
      <summary>Report a problem</summary>
      <form onSubmit={submit} method="post">
        <fieldset>
          <legend>What’s wrong?</legend>
          {REASONS.map(([value, label], i) => (
            <label key={value} className="choice"><input type="radio" name="reason" value={value} required defaultChecked={i === 0} />{label}</label>
          ))}
        </fieldset>
        <label htmlFor={`${id}-note`}>Details <span className="opt">(optional)</span></label>
        <textarea id={`${id}-note`} name="note" rows={3} maxLength={500} />
        <Trap />
        {failure(state)}
        <button type="submit" className="btn" disabled={state === 'sending'}>{state === 'sending' ? 'Sending…' : 'Send report'}</button>
      </form>
    </details>
  );
}

export function RequestArea({ me, far }: { me: LngLat | null; far: boolean }) {
  const [state, setState] = useState<State>('idle');
  const id = useId();
  if (!FEEDBACK_URL) return null;
  if (state === 'sent') return <p className="note ok" role="status">Thanks, request sent.</p>;
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    // only ever a rough point (rounded to about 10 km), and only when they tick the box
    const point = me && f.get('near') ? { lat: Math.round(me[1] * 10) / 10, lng: Math.round(me[0] * 10) / 10 } : {};
    setState('sending');
    setState(await send('/area', { place: f.get('place'), note: f.get('note'), website: f.get('website'), ...point }));
  };
  return (
    <details className={`ask${far ? ' far' : ''}`} open={far || undefined}>
      <summary>{far ? 'No loops near you yet' : 'Request loops near you'}</summary>
      <form onSubmit={submit} method="post">
        <label htmlFor={`${id}-place`}>Town or city <span aria-hidden="true">*</span></label>
        <input id={`${id}-place`} name="place" type="text" required maxLength={100} autoComplete="address-level2" enterKeyHint="send" />
        {me && <label className="choice"><input type="checkbox" name="near" defaultChecked />Include my rough location</label>}
        <label htmlFor={`${id}-note`}>Notes <span className="opt">(optional)</span></label>
        <textarea id={`${id}-note`} name="note" rows={2} maxLength={500} />
        <Trap />
        {failure(state)}
        <button type="submit" className="btn" disabled={state === 'sending'}>{state === 'sending' ? 'Sending…' : 'Send request'}</button>
      </form>
    </details>
  );
}
