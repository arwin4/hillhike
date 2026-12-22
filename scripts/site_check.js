// Measures the hosted pages against docs/site/SCORECARD.md and saves screenshots.
// Usage: node scripts/site_check.js <base url, e.g. http://localhost:8000/> <out dir>
// Needs Playwright; axe-core is used for the contrast and ARIA checks when it can be required.
// Serve site/ over http (python3 -m http.server -d site) so the page behaves as on Render.
const { chromium, devices } = require('playwright');
const fs = require('fs');
const path = require('path');
let axeSource = null;
try { axeSource = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8'); } catch {}

const [, , base = 'http://localhost:8000/', out = 'site-check'] = process.argv;
const ROUTE = '[data-route], .r';
const DOWNLOAD = '[data-action=download], .dlg, .dl';

async function axe(page) {
  if (!axeSource) return null;
  await page.addScriptTag({ content: axeSource });
  const r = await page.evaluate(() => window.axe.run(document, {
    runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] },
    // Leaflet's own map panes are drawn content, not page UI
    exclude: [['.leaflet-map-pane']] }));
  return r.violations.map(v => `${v.id} (${v.nodes.length})`);
}

async function smallTargets(page) {
  return page.evaluate(() => [...document.querySelectorAll('button, a[href], input, summary, select, [role=button], [tabindex="0"]')]
    .filter(e => { const b = e.getBoundingClientRect(), s = getComputedStyle(e);
      return b.width > 0 && b.height > 0 && s.visibility !== 'hidden' && (b.height < 44 || b.width < 44)
        && !e.closest('.leaflet-control-attribution') && e.type !== 'range'; })
    .map(e => `${e.tagName.toLowerCase()}${e.className && typeof e.className === 'string' ? '.' + e.className.split(' ')[0] : ''} "${(e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 24)}" ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`));
}

// the automated part of the scorecard (80 of 100 points; the other 20 are judged by eye)
function score(R) {
  const p = R.phone, d = R.desktop, s = {};
  s.T1_phone_first_route = p.first_route_visible ? 10 : 0;
  s.T1_desktop_first_route = d.first_route_visible ? 5 : 0;
  s.T2_download_works = (p.download_works ? 8 : 0) + (d.download_works ? 7 : 0);
  s.T3_download_on_screen = p.download_on_screen_after_pick ? 10 : 0;
  const axeTypes = new Set([p, d].flatMap(x => [...(x.landing_axe || []), ...(x.list_axe || []), ...(x.picked_axe || [])]).map(v => v.split(' ')[0]));
  s.A1_axe = Math.max(0, 10 - 3 * axeTypes.size);
  s.A2_targets = Math.max(0, 10 - p.small_targets.length);
  s.R1_no_js_errors = p.js_errors.length + d.js_errors.length ? 0 : 5;
  s.R2_no_overflow = p.horizontal_overflow ? 0 : 5;
  s.R3_load = p.load_ms < 1500 ? 5 : p.load_ms < 3000 ? 2 : 0;
  s.R4_offline = 'manual, 5';
  if (R.app_phone) {
    const ap = R.app_phone, ad = R.app_desktop;
    s.H1_locate_and_list = (ap.locate_on_screen && ap.nearest_listed ? 5 : 0) + (ad.nearest_listed ? 2 : 0);
    s.H2_loop_link = ap.url_has_loop ? 3 : 0;
    s.H3_app_download = (ap.download_works ? 4 : 0) + (ad.download_works ? 3 : 0) + (ap.download_on_screen ? 3 : 0);
    const appAxe = new Set([ap, ad].flatMap(x => [...(x.home_axe || []), ...(x.loop_axe || [])]).map(v => v.split(' ')[0]));
    s.H4_app_axe = Math.max(0, 5 - 2 * appAxe.size);
    s.H5_app_targets = Math.max(0, 5 - ap.small_targets.length);
    s.H6_app_no_errors = ap.js_errors.length + ad.js_errors.length ? 0 : 5;
  }
  s.total_auto = Object.values(s).filter(v => typeof v === 'number').reduce((a, b) => a + b, 0);
  return s;
}

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const result = {};
  for (const [name, opts] of [['phone', { ...devices['iPhone 13'] }],
                              ['desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }]]) {
    const ctx = await browser.newContext(opts);
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    const r = result[name] = {};

    await page.goto(base);
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(out, `${name}-landing.png`) });
    r.landing_axe = await axe(page);

    const t0 = Date.now();
    await page.goto(base + 'london/', { waitUntil: 'load' });
    r.load_ms = Date.now() - t0;
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(out, `${name}-list.png`) });
    const vh = page.viewportSize().height;
    // T1: is the first loop's name on screen without scrolling?
    r.first_route_top_px = await page.evaluate(sel => {
      const e = [...document.querySelectorAll(sel)].find(x => !x.hidden);
      return e ? Math.round(e.getBoundingClientRect().top + 40) : null; }, ROUTE);
    r.first_route_visible = r.first_route_top_px !== null && r.first_route_top_px <= vh;
    r.horizontal_overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
    r.small_targets = await smallTargets(page);
    r.list_axe = await axe(page);

    // T2: pick the first loop, then is a download button visible and on screen?
    const first = page.locator(ROUTE).first();
    await first.scrollIntoViewIfNeeded();
    await first.click({ position: { x: 120, y: 16 } });
    await page.waitForTimeout(1200);
    await page.screenshot({ path: path.join(out, `${name}-picked.png`) });
    const dl = page.locator(DOWNLOAD).filter({ visible: true }).first();
    r.download_present = await dl.count() > 0;
    if (r.download_present) {
      const b = await dl.boundingBox();
      r.download_on_screen_after_pick = !!b && b.y >= 0 && b.y + b.height <= vh;
      await dl.scrollIntoViewIfNeeded();
      const dlEvent = page.waitForEvent('download', { timeout: 5000 }).catch(() => null);
      await dl.click();
      let d = await dlEvent;
      if (!d) { await page.waitForTimeout(800); const again = page.waitForEvent('download', { timeout: 4000 }).catch(() => null); await dl.click(); d = await again; }
      r.download_works = !!d;
      if (d) r.download_name = d.suggestedFilename();
      await page.screenshot({ path: path.join(out, `${name}-download.png`) });
    }
    r.picked_small_targets = (await smallTargets(page)).length;
    r.picked_axe = await axe(page);
    r.js_errors = errors;
    await ctx.close();
  }
  // the map app on the home page: find a loop near a London visitor, open it, get the GPX
  for (const [name, opts] of [['app_phone', { ...devices['iPhone 13'] }], ['app_desktop', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 }]]) {
    const ctx = await browser.newContext({ ...opts, geolocation: { latitude: 51.5072, longitude: -0.1276 }, permissions: ['geolocation'] });
    const page = await ctx.newPage();
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
    const r = result[name] = {};
    await page.goto(base, { waitUntil: 'load' });
    await page.waitForTimeout(2500);
    await page.screenshot({ path: path.join(out, `${name}-home.png`) });
    const vh = page.viewportSize().height;
    const cta = page.getByRole('button', { name: /use my location/i });
    const cb = await cta.boundingBox();
    r.locate_on_screen = !!cb && cb.y + cb.height <= vh;
    await cta.click();
    await page.waitForTimeout(2500);
    r.nearest_listed = await page.getByText('Nearest to you').isVisible();
    r.small_targets = await smallTargets(page);
    r.home_axe = await axe(page);
    await page.locator('.card').first().click();
    await page.waitForTimeout(3000);
    await page.screenshot({ path: path.join(out, `${name}-loop.png`) });
    r.url_has_loop = /[?&]loop=/.test(page.url());
    const dl = page.getByRole('link', { name: /download gpx/i });
    const db = await dl.boundingBox();
    r.download_on_screen = !!db && db.y + db.height <= vh;
    const ev = page.waitForEvent('download', { timeout: 5000 }).catch(() => null);
    await dl.click();
    const d = await ev;
    r.download_works = !!d && /\.gpx$/.test(d.suggestedFilename());
    r.loop_axe = await axe(page);
    r.js_errors = errors;
    await ctx.close();
  }
  await browser.close();
  result.auto_score = score(result);
  console.log(JSON.stringify(result, null, 1));
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(result, null, 1));
})();
