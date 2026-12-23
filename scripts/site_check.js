// Measures the site against docs/site/SCORECARD.md (version 3) and saves screenshots.
// Usage: node scripts/site_check.js <base url, e.g. http://localhost:8000/> <out dir>
// Needs Playwright; axe-core is used for the contrast and ARIA checks when it can be required.
// Serve site/ over http (python3 -m http.server -d site) so the pages behave as on Render.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');
let axeSource = null;
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch {}

const [, , base = 'http://localhost:8000/', out = 'site-check'] = process.argv;
const LONDON = { latitude: 51.5072, longitude: -0.1276 };

async function axe(page) {
  if (!axeSource) return null;
  await page.addScriptTag({ content: axeSource });
  const r = await page.evaluate(() => window.axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] }, exclude: [['.maplibregl-canvas-container']] }));
  return r.violations.map(v => `${v.id} (${v.nodes.length})`);
}

async function smallTargets(page) {
  return page.evaluate(() => [...document.querySelectorAll('button, a[href], input, summary, select, [role=button], [tabindex="0"]')]
    .filter(e => { const b = e.getBoundingClientRect(), s = getComputedStyle(e);
      // map credits are inline text links, which WCAG 2.5.8 exempts from the target size
      if (e.closest('.maplibregl-ctrl-attrib-inner')) return false;
      return b.width > 0 && b.height > 0 && b.bottom > 0 && b.top < innerHeight && s.visibility !== 'hidden' && (b.height < 44 || b.width < 44); })
    .map(e => `${e.tagName.toLowerCase()}${e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : ''} "${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 24)}" ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`));
}

// controls and cards that are cut off: covered by something else at an edge, clipped by an
// ancestor that hides overflow, or with text that doesn't fit (Arwin's phone, 23 Dec: a Clear
// button cut flat, a preview half blank). Only what is on screen and not under the panel's edge.
// controls that act must show the hand cursor; plain text and panels must not (Arwin, 23 Dec)
async function cursors(page) {
  return page.evaluate(() => {
    const bad = [];
    for (const e of document.querySelectorAll('button:not(:disabled), a[href], select, summary, .chips label:not([data-disabled]), [role=option], [role=menuitemradio]')) {
      const r = e.getBoundingClientRect();
      if (!r.width || !r.height) continue;
      const c = getComputedStyle(e).cursor;
      if (c !== 'pointer' && !(c === 'grab' && e.matches('.grip, .maplibregl-ctrl-compass'))) bad.push(`${e.tagName.toLowerCase()}.${e.className} "${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 30)}" ${c}`);
    }
    for (const sel of ['.panel', '.scroll', 'h1', '.listhead']) {
      const e = document.querySelector(sel);
      if (e && getComputedStyle(e).cursor !== 'auto') bad.push(`${sel} ${getComputedStyle(e).cursor}`);
    }
    return bad;
  });
}

async function clipped(page) {
  return page.evaluate(() => {
    const out = [];
    const els = [...document.querySelectorAll('button, a[href], input, select, .card, .pvbox')];
    for (const e of els) {
      const b = e.getBoundingClientRect(), st = getComputedStyle(e);
      if (!b.width || !b.height || st.visibility === 'hidden' || b.top < 0 || b.bottom > innerHeight || b.left < 0 || b.right > innerWidth) continue;
      const name = `${e.tagName.toLowerCase()}${typeof e.className === 'string' && e.className ? '.' + e.className.split(' ')[0] : ''} "${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 20)}"`;
      // an ancestor that clips: only count it when the element sits inside that ancestor's box
      let clip = null;
      for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
        const s = getComputedStyle(a);
        if (/(hidden|clip|auto|scroll)/.test(s.overflow + s.overflowX + s.overflowY)) {
          const r = a.getBoundingClientRect();
          if (b.top < r.top - 1 || b.bottom > r.bottom + 1 || b.left < r.left - 1 || b.right > r.right + 1) {
            // partly scrolled out of a scroll box is normal; half in, half out of view is skipped
            if (b.top >= r.top - 1 || b.bottom <= r.bottom + 1) clip = a;
          }
          if (clip) break;
        }
      }
      if (clip && !(b.bottom <= clip.getBoundingClientRect().top || b.top >= clip.getBoundingClientRect().bottom)) {
        const r = clip.getBoundingClientRect();
        if (!(b.top < r.top && b.bottom > r.top) && !(b.top < r.bottom && b.bottom > r.bottom)) out.push(`${name}: clipped by ${clip.className || clip.tagName}`);
        continue;
      }
      if (/^(button|a|select)$/i.test(e.tagName) && e.scrollWidth > e.clientWidth + 2 && st.overflow !== 'visible') out.push(`${name}: text cut ${e.scrollWidth}>${e.clientWidth}`);
      // something else painted over an edge (corners skipped for rounded shapes)
      const pts = [[b.left + b.width / 2, b.top + 2], [b.left + b.width / 2, b.bottom - 2], [b.left + 2, b.top + b.height / 2], [b.right - 2, b.top + b.height / 2]];
      for (const [x, y] of pts) {
        const hit = document.elementFromPoint(x, y);
        if (hit && hit !== e && !e.contains(hit) && !hit.contains(e) && !(e.closest('label') && hit.closest('label') === e.closest('label')) && !hit.closest('.maplibregl-canvas-container, .grip, .bar')) { out.push(`${name}: covered by ${hit.tagName.toLowerCase()}.${hit.className && typeof hit.className === 'string' ? hit.className.split(' ')[0] : ''}`); break; }
      }
    }
    return [...new Set(out)];
  });
}

// how much of the picked loop is on screen and clear of the panel (0..1)
async function loopInView(page) {
  return page.evaluate(async () => {
    const m = window.__tfMap, id = new URLSearchParams(location.search).get('loop');
    if (!m || !id) return 0;
    const d = await (await fetch(`/data/loops/${id}.json`)).json();
    const p = document.querySelector('.panel').getBoundingClientRect(), phone = innerWidth < 760;
    const ok = d.line.filter((_, i) => i % 5 === 0).map(c => m.project(c)).filter(q =>
      q.x >= 0 && q.x <= innerWidth && q.y >= 0 && q.y <= innerHeight && (phone ? q.y < p.top : q.x > p.right));
    return Math.round(100 * ok.length / Math.ceil(d.line.length / 5)) / 100;
  });
}

// a real touch drag (CDP touch events, not a mouse), as on a phone
async function touchDrag(page, x, y0, y1) {
  const cdp = await page.context().newCDPSession(page);
  const t = y => [{ x, y, id: 1 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: t(y0) });
  for (let i = 1; i <= 10; i++) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: t(y0 + (y1 - y0) * i / 10) });
    await page.waitForTimeout(30);
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await page.waitForTimeout(700);
}

const rendered = (page, layer) => page.evaluate(l => window.__tfMap?.getLayer(l) ? window.__tfMap.queryRenderedFeatures({ layers: [l] }).length : 0, layer);

function score(R) {
  const p = R.phone, d = R.desktop, s = {};
  // tasks (35)
  s.F1_find = (p.locate_on_screen && p.nearest_listed ? 2 : 0) + (d.nearest_listed ? 1 : 0) + (p.place_search && p.dropdown_on_tap > 0 && /loop/.test(p.dropdown_status) ? 2 : 0);
  s.F2_first_card_whole = p.first_card_whole ? 5 : 0;
  s.F3_loop_url = (p.url_has_loop ? 2 : 0) + (p.reload_same_loop ? 3 : 0);
  s.F4_old_links = (p.old_loop_link ? 3 : 0) + (p.old_area_link ? 2 : 0);
  s.F5_download = (p.download_works ? 4 : 0) + (d.download_works ? 3 : 0) + (p.download_on_screen ? 3 : 0);
  s.F6_sheet = (p.drag_closes ? 1 : 0) + (p.drag_up_full ? 2 : 0) + (p.tap_opens ? 1 : 0) + (R.desktop_site_phone?.sheet ? 1 : 0);
  // quality (20)
  const axeTypes = new Set([p, d].flatMap(x => [...(x.home_axe || []), ...(x.loop_axe || [])]).map(v => v.split(' ')[0]));
  s.Q1_axe = Math.max(0, 8 - 3 * axeTypes.size);
  const cut = ['clipped', 'place_clipped', 'located_clipped', 'loop_clipped'].reduce((n, k) => n + (p[k]?.length ?? 0) + (d[k]?.length ?? 0), 0);
  s.Q2_targets = Math.max(0, 4 - p.small_targets.length - p.loop_small_targets.length - cut - (d.cursors?.length ?? 0) - (d.loop_cursors?.length ?? 0));
  s.Q3_no_errors = p.js_errors.length + d.js_errors.length ? 0 : 4;
  s.Q4_overflow_load = (p.horizontal_overflow ? 0 : 2) + (p.load_ms < 2000 ? 2 : 0);
  // maps (25 by script; M6 is judged by eye)
  s.M1_card_previews = p.cards && p.cards === p.cards_with_preview ? 5 : 0;
  s.M2_loop_in_view = Math.round(5 * Math.min(p.loop_in_view, d.loop_in_view) ** 2);
  s.M3_start_and_direction = (Math.min(p.direction_marks, d.direction_marks) > 0 ? 3 : 0) + (p.start_marked ? 2 : 0);
  s.M4_profile_linked = p.profile_linked ? 5 : 0;
  s.M5_steepness_shown = p.steep_shown ? 5 : 0;
  s.total_auto = Object.values(s).reduce((a, b) => a + b, 0);
  return s;
}

// Where tiles.mapterhorn.com is blocked (the sandbox), MAPTERHORN_MIRROR=http://localhost:8002 serves
// the same tiles from the source.coop archives (a small local server).
async function viaMirror(ctx) {
  const m = process.env.MAPTERHORN_MIRROR;
  if (!m) return;
  await ctx.route('https://tiles.mapterhorn.com/**', async r => {
    const res = await fetch(r.request().url().replace('https://tiles.mapterhorn.com', m));
    await r.fulfill({ status: res.status, headers: { 'access-control-allow-origin': '*', 'content-type': 'image/webp' }, body: Buffer.from(await res.arrayBuffer()) });
  });
}

// shared with scripts/story_check.js
module.exports = { axe, smallTargets, clipped, cursors };
if (require.main === module) (async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const result = {};
  for (const [name, opts] of [['phone', { ...devices['iPhone 13'] }], ['desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }]]) {
    const ctx = await browser.newContext({ ...opts, geolocation: LONDON, permissions: ['geolocation'] });
    await viaMirror(ctx);
    const page = await ctx.newPage();
    // the place search's geocoder, answered locally so the check needs no network
    await page.route('https://photon.komoot.io/**', r => r.fulfill({ contentType: 'application/json', body: JSON.stringify({
      features: [{ geometry: { type: 'Point', coordinates: [-0.3330, 51.2320] }, properties: { name: 'Dorking', county: 'Surrey', country: 'United Kingdom', osm_id: 1 } }] }) }));
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push(m.text()); });
    const r = result[name] = {};
    const vh = page.viewportSize().height;
    const t0 = Date.now();
    await page.goto(base, { waitUntil: 'load' });
    await page.locator('.card').first().waitFor();
    r.load_ms = Date.now() - t0;
    await page.waitForTimeout(2500);
    await page.screenshot({ path: path.join(out, `${name}-home.png`) });
    r.horizontal_overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    r.cards = await page.locator('.card').count();
    // previews load their background as they come near the screen: every card has its loop, the first its map
    r.cards_with_preview = (await page.locator('.card svg.pv:has(polyline)').count()) === r.cards && await page.locator('.card').first().locator('svg.pv image').count() > 0 ? r.cards : 0;

    // a place search lists the loops nearest to that place
    // a tap opens a dropdown of the places we have; typing suggests any place, with its loops nearby
    const box = page.getByRole('combobox', { name: 'Town or city' });
    await box.click();
    r.dropdown_on_tap = await page.getByRole('listbox', { name: 'Places' }).getByRole('option').count();
    await box.fill('Dorking');
    await page.getByRole('option', { name: /Dorking/ }).waitFor({ timeout: 4000 }).catch(() => {});
    r.dropdown_status = await page.getByRole('option', { name: /Dorking/ }).first().innerText().catch(() => '');
    await page.screenshot({ path: path.join(out, `${name}-dropdown.png`) });
    await box.press('Enter');
    await page.waitForTimeout(2500);
    const firstAway = await page.locator('.card:not(.top) .meta').first()  // the top pick leads by quality, not distance
     .innerText().catch(() => '');
    r.place_search = await page.getByText('Nearest to Dorking').isVisible() && parseFloat(firstAway) < 15;
    await page.screenshot({ path: path.join(out, `${name}-place.png`) });
    r.place_clipped = await clipped(page);
    await page.getByRole('button', { name: 'Clear' }).click();
    await page.waitForTimeout(800);

    const cta = page.getByRole('button', { name: /near me|use my location/i });
    const cb = await cta.boundingBox();
    r.locate_on_screen = !!cb && cb.y + cb.height <= vh;
    await cta.click();
    await page.waitForTimeout(2500);
    r.nearest_listed = await page.getByText('Nearest to you').isVisible();
    const fc = await page.locator('.card').first().boundingBox();
    r.first_card_whole = !!fc && fc.y >= 0 && fc.y + fc.height <= vh;
    await page.screenshot({ path: path.join(out, `${name}-located.png`) });
    r.located_clipped = await clipped(page);
    r.small_targets = await smallTargets(page);
    r.clipped = await clipped(page);
    r.cursors = await cursors(page);
    r.home_axe = await axe(page);

    await page.locator('.card').first().click();
    await page.waitForTimeout(3500);
    await page.screenshot({ path: path.join(out, `${name}-loop.png`) });
    r.url_has_loop = /[?&]loop=/.test(page.url());
    r.loop_in_view = await loopInView(page);
    r.direction_marks = await rendered(page, 'picked-dir');
    r.start_marked = (await rendered(page, 'picked-start')) > 0;
    // the profile is linked when hovering it marks the spot on the map
    const prof = page.locator('.profile svg');
    if (await prof.count()) {
      const pb = await prof.boundingBox();
      await page.mouse.move(pb.x + pb.width * 0.4, pb.y + pb.height / 2);
      await page.waitForTimeout(400);
      r.profile_linked = (await rendered(page, 'cursor')) > 0;
    }
    r.steep_shown = (await page.locator('.profile .steep').count()) > 0;
    const dl = page.getByRole('link', { name: /download gpx/i });
    const db = await dl.boundingBox();
    // on screen or one short scroll away: Arwin put the preview and profile above the buttons (23 Dec)
    r.download_on_screen = !!db && db.y >= 0 && db.y + db.height <= vh * 1.5;
    const ev = page.waitForEvent('download', { timeout: 5000 }).catch(() => null);
    await dl.click();
    const d = await ev;
    r.download_works = !!d && /\.gpx$/.test(d.suggestedFilename());
    r.loop_small_targets = await smallTargets(page);
    r.loop_clipped = await clipped(page);
    r.loop_cursors = await cursors(page);
    r.loop_axe = await axe(page);
    const h1 = await page.locator('h1').innerText();
    await page.reload({ waitUntil: 'load' });
    await page.waitForTimeout(2500);
    r.reload_same_loop = (await page.locator('h1').innerText()) === h1;

    if (name === 'phone') {
      // the sheet, with touch: drag the tab down to close, tap it to open, then drag the sheet's
      // own text (not the tab) up to full height
      const g = await page.locator('.grip').boundingBox();
      await touchDrag(page, g.x + g.width / 2, g.y + g.height / 2, g.y + 300);
      r.drag_closes = await page.locator('.panel.closed').count() === 1;
      await page.screenshot({ path: path.join(out, `${name}-closed.png`) });
      await page.locator('.grip').tap();
      await page.waitForTimeout(600);
      r.tap_opens = await page.locator('.panel.half').count() === 1;
      const h = await page.locator('.panel h1').boundingBox();
      await touchDrag(page, h.x + 40, h.y + h.height / 2, 80);
      r.drag_up_full = await page.locator('.panel.full').count() === 1;
      await page.screenshot({ path: path.join(out, `${name}-full.png`) });
      // links shared before the area pages were retired
      await page.goto(base + 'london/#loop-3', { waitUntil: 'load' });
      await page.waitForTimeout(2000);
      r.old_loop_link = /[?&]loop=london-3\b/.test(page.url()) && await page.locator('.detail').isVisible();
      await page.goto(base + 'london/', { waitUntil: 'load' });
      await page.waitForTimeout(1500);
      r.old_area_link = /[?&]area=london\b/.test(page.url()) && (await page.locator('.card').count()) > 0;
    }
    r.js_errors = errors;
    await ctx.close();
  }
  // Chrome's "desktop site" mode on a portrait Android phone: a desktop-wide viewport, touch only
  {
    const ctx = await browser.newContext({ viewport: { width: 980, height: 2180 }, deviceScaleFactor: 1.2, isMobile: true, hasTouch: true });
    const page = await ctx.newPage();
    await page.goto(base, { waitUntil: 'load' });
    await page.locator('.card').first().waitFor();
    await page.waitForTimeout(1500);
    result.desktop_site_phone = { sheet: await page.locator('.grip').isVisible() };
    await page.screenshot({ path: path.join(out, 'desktop-site-phone.png') });
    await ctx.close();
  }
  await browser.close();
  result.auto_score = score(result);
  console.log(JSON.stringify(result, null, 1));
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(result, null, 1));
})();
