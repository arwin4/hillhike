// Runs the site's checks on every Storybook story, at a phone's width and the desktop panel's:
// accessibility (axe), cut-off controls, cursors and small targets.
// Usage: (cd web && npm run build-storybook) && python3 -m http.server 6007 -d web/storybook-static
//        node scripts/story_check.js http://localhost:6007/ <out dir>
// Local only: it needs no CI minutes, and Storybook never ships with the site.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
const { axe, clipped, cursors, smallTargets } = require('./site_check');

const [, , base = 'http://localhost:6007/', out = 'story-check'] = process.argv;

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const index = await (await fetch(new URL('index.json', base))).json();
  const stories = Object.values(index.entries).filter(e => e.type === 'story');
  const browser = await chromium.launch();
  const result = {};
  let faults = 0;
  for (const [label, viewport] of [['phone', { width: 390, height: 844 }], ['desktop', { width: 1440, height: 900 }]]) {
    const page = await browser.newPage({ viewport });
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    for (const s of stories) {
      errors.length = 0;
      await page.goto(new URL(`iframe.html?id=${s.id}&viewMode=story`, base).href);
      await page.locator('#storybook-root > *').first().waitFor({ timeout: 10000 }).catch(() => {});
      await page.waitForTimeout(300);
      const r = { axe: await axe(page), clipped: await clipped(page), cursors: await cursors(page), small: await smallTargets(page), errors: [...errors] };
      const bad = (r.axe?.length ?? 0) + r.clipped.length + r.cursors.length + r.errors.length;
      faults += bad;
      (result[s.id] ??= {})[label] = r;
      await page.screenshot({ path: path.join(out, `${s.id}-${label}.png`), fullPage: true });
      if (bad) console.log(`${label} ${s.id}:`, JSON.stringify({ axe: r.axe, clipped: r.clipped, cursors: r.cursors, errors: r.errors }));
    }
    await page.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(result, null, 1));
  console.log(`${stories.length} stories, ${faults} faults`);
  process.exitCode = faults ? 1 : 0;
})();
