// Run from a directory with Playwright available (NODE_PATH may be used).
const { chromium, firefox } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
(async () => {
  const url = process.argv[2];
  const out = process.argv[3];
  assert.ok(url && out, 'usage: node smoke.cjs URL SCREENSHOT_DIR');
  await fs.mkdir(out, { recursive: true });
  for (const [name, engine] of [['chromium', chromium], ['firefox', firefox]]) {
    const browser = await engine.launch({ headless: true });
    try {
      const page = await browser.newPage({ viewport: { width: 1200, height: 920 } });
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.goto(url);
      await page.locator('body[data-ready=true]').waitFor({ timeout: 30000 });
      assert.match(await page.locator('#status').innerText(), /263169 samples/);
      const canvas = page.locator('#map');
      await canvas.click({ position: { x: 100, y: 100 } });
      assert.match(await page.locator('#info').innerText(), /Elevation:.* m/);
      const first = await canvas.evaluate(c => c.toDataURL());
      await page.locator('#layer').selectOption('water');
      const second = await canvas.evaluate(c => c.toDataURL());
      assert.notEqual(first, second, 'switching layers must change canvas');
      await page.screenshot({ path: path.join(out, name + '-water.png'), fullPage: true });
      await page.locator('#layer').selectOption('suitability');
      await canvas.focus();
      await canvas.press('+');
      await page.screenshot({ path: path.join(out, name + '-suitability.png'), fullPage: true });
      const data = await page.evaluate(async () => {
        const r = await fetch('./terrain.bin');
        return { ok: r.ok, bytes: (await r.arrayBuffer()).byteLength };
      });
      assert.deepEqual(data, { ok: true, bytes: 36 + 513 * 513 * 24 });
      const engineering = page.getByRole('link', { name: /S1 engineered terrain/ });
      if (await engineering.count()) {
        await engineering.click();
        await page.locator('body[data-ready=true]').waitFor({ timeout: 30000 });
        assert.match(await page.locator('#status').innerText(), /6400 tiles/);
        await page.locator('#map').click({ position: { x: 100, y: 100 } });
        assert.match(await page.locator('#info').innerText(), /Source hash [a-f0-9]{64}/);
        const delta = await page.locator('#map').evaluate(c => c.toDataURL());
        await page.locator('#layer').selectOption('surface');
        assert.notEqual(delta, await page.locator('#map').evaluate(c => c.toDataURL()));
        await page.screenshot({ path: path.join(out, name + '-engineering.png'), fullPage: true });
      }
      assert.deepEqual(errors, []);
      console.log(name + ' atlas smoke passed');
    } finally {
      await browser.close();
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
