// Too Flat feedback: visitors report a bad loop or ask for loops near them. Stored in D1 and
// reviewed once a day (see README "Visitor feedback"). No accounts, no email addresses.
const REASONS = ['closed', 'unwalkable', 'not-hilly', 'start', 'other'];
const ORIGINS = ['https://too-flat-london.onrender.com', 'http://localhost:5173', 'http://localhost:4173'];
const PER_DAY = 20; // submissions per sender per day

const clean = (v, max) => (typeof v === 'string' ? v.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, '').trim().slice(0, max) : '');
const round = v => (typeof v === 'number' && Number.isFinite(v) ? Math.round(v * 10) / 10 : null);

function cors(origin) {
  return {
    'Access-Control-Allow-Origin': ORIGINS.includes(origin) ? origin : ORIGINS[0],
    'Access-Control-Allow-Methods': 'POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
    Vary: 'Origin',
  };
}

async function sender(request, salt) {
  const ip = request.headers.get('CF-Connecting-IP') ?? '';
  const day = new Date().toISOString().slice(0, 10);
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(`${salt}|${day}|${ip}`));
  return [...new Uint8Array(buf).slice(0, 12)].map(b => b.toString(16).padStart(2, '0')).join('');
}

export default {
  async fetch(request, env) {
    const origin = request.headers.get('Origin') ?? '';
    const head = cors(origin);
    const reply = (status, body) => new Response(JSON.stringify(body), { status, headers: { ...head, 'Content-Type': 'application/json' } });
    if (request.method === 'OPTIONS') return new Response(null, { status: 204, headers: head });
    const { pathname } = new URL(request.url);
    if (request.method === 'GET' && pathname === '/') return reply(200, { ok: true });
    if (request.method !== 'POST' || !['/report', '/area'].includes(pathname)) return reply(404, { error: 'not found' });
    if (origin && !ORIGINS.includes(origin)) return reply(403, { error: 'origin' });
    if (Number(request.headers.get('Content-Length') ?? 0) > 4000) return reply(413, { error: 'too large' });

    let b;
    try { b = await request.json(); } catch { return reply(400, { error: 'json' }); }
    if (!b || typeof b !== 'object') return reply(400, { error: 'json' });
    if (clean(b.website, 200)) return reply(200, { ok: true }); // honeypot: bots fill every field

    const who = await sender(request, env.SALT ?? 'too-flat');
    const { n } = await env.DB.prepare("SELECT count(*) AS n FROM submissions WHERE sender = ? AND created >= strftime('%Y-%m-%dT00:00:00Z', 'now')").bind(who).first();
    if (n >= PER_DAY) return reply(429, { error: 'slow down' });

    const note = clean(b.note, 500) || null;
    if (pathname === '/report') {
      const loop = clean(b.loop, 60);
      if (!/^[a-z0-9-]{1,60}$/.test(loop) || !REASONS.includes(b.reason)) return reply(400, { error: 'fields' });
      await env.DB.prepare('INSERT INTO submissions (kind, loop, reason, note, sender) VALUES (?, ?, ?, ?, ?)')
        .bind('report', loop, b.reason, note, who).run();
    } else {
      const place = clean(b.place, 100);
      const lat = round(b.lat), lng = round(b.lng);
      const hasPoint = lat !== null && lng !== null && Math.abs(lat) <= 90 && Math.abs(lng) <= 180;
      if (!place && !hasPoint) return reply(400, { error: 'fields' });
      await env.DB.prepare('INSERT INTO submissions (kind, place, lat, lng, note, sender) VALUES (?, ?, ?, ?, ?, ?)')
        .bind('area', place || null, hasPoint ? lat : null, hasPoint ? lng : null, note, who).run();
    }
    return reply(200, { ok: true });
  },
};
