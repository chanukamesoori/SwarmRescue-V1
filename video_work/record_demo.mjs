import { chromium, request } from '../frontend/node_modules/playwright/index.mjs';
import fs from 'node:fs/promises';
import path from 'node:path';

const root = path.resolve('video_work');
const baseURL = process.env.SWARM_RECORD_URL || 'http://127.0.0.1:5173';
const browser = await chromium.launch({ executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE || '/home/chanuka/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell' });
const api = await request.newContext({ baseURL });
const manifest = [];
const only = process.argv[2];
const sleep = ms => new Promise(r => setTimeout(r, ms));
const state = async () => (await api.get('/api/simulation/snapshot')).json();
const reset = async () => {
  const response = await api.post('/api/simulation/reset', { data: { strategy: 'fixed', seed: 42 } });
  if (!response.ok()) throw new Error('Reset failed');
};
async function until(check, timeout = 10000) {
  const deadline = Date.now() + timeout;
  while (Date.now() < deadline) { if (await check()) return; await sleep(100); }
  throw new Error('Authoritative state condition timed out');
}
async function step(page, count = 1) {
  const before = (await state()).tick;
  await page.getByLabel(count === 1 ? 'Step one tick' : 'Step ten ticks', { exact: true }).click();
  await until(async () => (await state()).tick > before || (await state()).terminal);
}
async function topMap(page) { await page.evaluate(() => window.scrollTo({ top: 270, behavior: 'smooth' })); await sleep(900); }
async function trace(page) { await page.locator('.communication-panel').scrollIntoViewIfNeeded(); await sleep(700); }
async function screenshot(page, name) { await page.screenshot({ path: path.join(root, 'screenshots', `${name}.png`) }); }
async function capture(name, minimum, action) {
  if (only && only !== name) return;
  console.log(`Recording ${name}`);
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: path.join(root, 'raw'), size: { width: 1920, height: 1080 } }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(baseURL);
  await page.getByText('Engine connected').waitFor();
  // Presentation zoom changes browser layout only. All state is still served by the app.
  await page.evaluate(() => { document.documentElement.style.zoom = '1.1'; });
  await sleep(1200);
  const began = Date.now();
  const evidence = await action(page);
  await screenshot(page, name);
  await sleep(Math.max(0, minimum * 1000 - (Date.now() - began)));
  const end = await state();
  await fs.writeFile(path.join(root, `${name}_state.json`), JSON.stringify(end, null, 2));
  const video = page.video();
  await context.close();
  await video.saveAs(path.join(root, 'raw', `${name}.webm`));
  const item = { name, seed: 42, strategy: 'fixed', viewport: [1920, 1080],
    minimum_seconds: minimum, final_tick: end.tick, evidence, browser_errors: errors };
  if (errors.length) throw new Error(JSON.stringify(item));
  manifest.push(item);
  await fs.writeFile(path.join(root, only ? `manifest_${only}.json` : 'CAPTURE_MANIFEST.json'), JSON.stringify(manifest, null, 2));
  console.log(`Finished ${name}, tick ${end.tick}`);
}
try {
  await reset();
  await capture('environment', 27, async page => {
    const initial = await state();
    if (initial.survivors.length || initial.truth) throw new Error('Initial normal view leaked survivors');
    await topMap(page);
    await page.mouse.move(820, 390, { steps: 28 }); await sleep(6000);
    await page.mouse.move(1240, 600, { steps: 35 }); await sleep(5000);
    await page.getByRole('button', { name: 'Zoom in', exact: true }).click(); await sleep(3000);
    await page.getByRole('button', { name: 'Center map', exact: true }).click();
    return { initial_coverage: initial.metrics.coverage, initial_survivors: initial.survivors.length,
      grid: initial.config.size, drones: initial.drones.length, sectors: initial.sectors.length };
  });
  await reset();
  await capture('exploration', 35, async page => {
    await page.getByRole('button', { name: 'Start simulation', exact: true }).click();
    await until(async () => (await state()).tick >= 2);
    await topMap(page);
    await sleep(22000);
    await page.mouse.move(1040, 450, { steps: 35 });
    await page.evaluate(() => window.scrollTo({ top: 500, behavior: 'smooth' }));
    await sleep(5000);
    await page.getByRole('button', { name: 'Pause', exact: true }).click();
    const end = await state();
    if (end.metrics.coverage < 10 || end.metrics.distance < 20 || end.metrics.survivors_found === 0) throw new Error('Exploration evidence absent');
    await topMap(page);
    return { metrics: end.metrics, positions: end.drones.map(d => ({ id: d.id, position: d.position })) };
  });
  await reset();
  await capture('communication', 37, async page => {
    await step(page);
    const snapshot = await state();
    const award = snapshot.messages.find(m => m.performative === 'ACCEPT_PROPOSAL');
    const call = snapshot.messages.find(m => m.performative === 'CFP' && m.auction_id === award.auction_id);
    const bid = snapshot.messages.find(m => m.performative === 'PROPOSE' && m.auction_id === award.auction_id && m.sender === award.recipient);
    if (!(call.id < bid.id && bid.id < award.id)) throw new Error('Missing actual CNP chain');
    await topMap(page); await sleep(5000);
    await trace(page);
    await page.getByLabel('Filter messages by agent').selectOption(award.sender);
    for (const kind of ['CFP', 'PROPOSE', 'ACCEPT_PROPOSAL']) {
      await page.getByLabel('Filter message type').selectOption(kind);
      const row = page.locator('.message-row').filter({ hasText: award.auction_id }).first();
      await row.locator('summary').click();
      await sleep(6500);
      await screenshot(page, `cnp_${kind}`);
    }
    return { cfp: call, proposal: bid, award, owner: snapshot.sectors.find(s => s.id === award.sender).owner };
  });
  await reset();
  await capture('failure', 38, async page => {
    await step(page);
    const before = await state();
    const failed = before.drones.find(d => d.assigned_sector);
    const sector = failed.assigned_sector;
    await page.getByLabel(`Select ${failed.id}`, { exact: true }).click();
    await topMap(page); await sleep(5000);
    await page.getByRole('button', { name: `Disable ${failed.id}`, exact: true }).click();
    await until(async () => !(await state()).drones.find(d => d.id === failed.id).active);
    const released = await state();
    if (released.sectors.find(s => s.id === sector).owner) throw new Error('Task was not released');
    await sleep(4000);
    await step(page);
    for (let i = 0; i < 30 && !(await state()).metrics.recoveries.some(r => r.sector === sector); i++) await step(page, 10);
    const after = await state();
    const recovery = after.metrics.recoveries.find(r => r.sector === sector);
    if (!recovery || recovery.replacement === failed.id) throw new Error('No actual replacement');
    if (JSON.stringify(after.drones.find(d => d.id === failed.id).position) !== JSON.stringify(failed.position)) throw new Error('Failed drone moved');
    await topMap(page); await sleep(5000);
    await page.getByRole('button', { name: 'Observed', exact: true }).click();
    await trace(page);
    await page.getByLabel('Filter message type').selectOption('FAILURE');
    await page.locator('.message-row summary').first().click(); await sleep(5000);
    await screenshot(page, 'failure_message');
    await page.getByLabel('Filter message type').selectOption('ACCEPT_PROPOSAL');
    await page.getByLabel('Filter messages by agent').selectOption(sector);
    await page.locator('.message-row summary').first().click(); await sleep(5000);
    await screenshot(page, 'replacement_award');
    return { failed_drone: failed.id, sector, stopped_position: failed.position,
      released_owner: released.sectors.find(s => s.id === sector).owner, recovery,
      replacement_award: after.messages.filter(m => m.performative === 'ACCEPT_PROPOSAL' && m.sender === sector).at(-1) };
  });
  await reset();
  await capture('inspector', 27, async page => {
    await step(page, 10);
    const snapshot = await state();
    const selected = snapshot.drones.find(d => d.assigned_sector);
    await page.getByLabel(`Select ${selected.id}`, { exact: true }).click();
    await topMap(page); await sleep(6000);
    await page.getByRole('region', { name: 'BDI reasoning' }).scrollIntoViewIfNeeded();
    await sleep(5000);
    await page.getByText('Reasoning cycle', { exact: true }).click();
    await sleep(5000);
    await page.getByText('Received messages', { exact: false }).last().click();
    await sleep(3000);
    return { id: selected.id, assignment: selected.assigned_sector, known_cells: selected.known_map.length,
      directly_sensed: selected.direct_observations, bdi: selected.bdi };
  });
  await reset();
  await capture('metrics', 32, async page => {
    await page.getByLabel('Speed 4x').click();
    await page.getByRole('button', { name: 'Start simulation', exact: true }).click();
    await topMap(page);
    await sleep(3000);
    await page.locator('.metrics-grid').scrollIntoViewIfNeeded();
    await until(async () => (await state()).terminal, 25000);
    const snapshot = await state();
    if (snapshot.metrics.coverage !== 100 || snapshot.metrics.survivors_found !== 8 || snapshot.metrics.sectors_complete !== 9) throw new Error('Incomplete measured run');
    await screenshot(page, 'completed_metrics');
    await sleep(5000);
    await page.evaluate(() => window.scrollTo({ top: 620, behavior: 'smooth' }));
    return { metrics: snapshot.metrics, completion_tick: snapshot.tick };
  });
} finally {
  try { await api.post('/api/simulation/pause', { timeout: 5000 }); } catch {}
  await api.dispose();
  await browser.close();
}
