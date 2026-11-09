const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { after, before, test } = require('node:test');
const { chromium } = require('playwright-core');

const base = process.env.HU07_URL || 'http://127.0.0.1:4207';
const snapshot = JSON.parse(readFileSync(resolve(__dirname, '../public/dashboard-snapshot.json'), 'utf8'));
const formatScore = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 6, maximumFractionDigits: 6 }).format;
let browser;

before(async () => {
  const executablePath = process.env.HU07_CHROMIUM;
  browser = await chromium.launch(executablePath ? { executablePath } : { channel: 'msedge' });
});
after(async () => { await browser?.close(); });

async function openDashboard(t) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, deviceScaleFactor: 1 });
  t.after(() => page.close());
  await page.goto(base);
  await page.getByRole('heading', { name: 'Registro de alertas' }).waitFor();
  return page;
}

test('muestra los 21 registros y gráficos derivados de las 281 predicciones de prueba', async (t) => {
  const page = await openDashboard(t);
  assert.match(await page.locator('.source-chip').innerText(), /Snapshot local/);
  const values = await page.locator('.metric strong').allTextContents();
  assert.deepEqual(values, [new Intl.NumberFormat('es-PE').format(2102), '281', '21', 'Isolation Forest']);
  assert.match(await page.locator('.metric').nth(2).innerText(), /21 abiertas · 0 en revisión · 0 cerradas/);
  assert.deepEqual(await page.locator('.alert-link').evaluateAll((nodes) => nodes.map((node) => node.title)),
    snapshot.alerts.map((alert) => alert.id));
  assert.equal(await page.locator('.result-count').innerText(), '21 de 21');
  assert.deepEqual(await page.locator('.priority-list strong').allTextContents(), ['0', '8', '13']);
  assert.equal(await page.locator('.donut').getAttribute('aria-label'), '260 normales y 21 anómalas');
  const titles = await page.locator('app-dashboard-charts:visible .histogram g title').allTextContents();
  const totals = titles.reduce(([normal, anomalous], title) => {
    const [, n, a] = title.match(/(\d+) normales, (\d+) anómalas/);
    return [normal + Number(n), anomalous + Number(a)];
  }, [0, 0]);
  assert.deepEqual(totals, [260, 21]);
});

test('filtra por prioridad, estado y búsqueda; limpiar restaura la lista', async (t) => {
  const page = await openDashboard(t);
  const count = (n) => page.locator('.result-count').filter({ hasText: new RegExp(`^${n} de 21$`) }).waitFor();
  await page.getByLabel('Prioridad', { exact: true }).selectOption('medium');
  await count(8);
  await page.getByLabel('Estado', { exact: true }).selectOption('closed');
  await count(0);
  assert.match(await page.locator('.empty-results').innerText(), /Ninguna alerta/);
  await page.getByRole('button', { name: 'Limpiar' }).click();
  await page.getByLabel('Estado', { exact: true }).selectOption('open');
  await count(21);
  const alert = snapshot.alerts[0];
  await page.getByRole('searchbox').fill(alert.worker.toLowerCase());
  await count(snapshot.alerts.filter((row) => row.worker === alert.worker).length);
  await page.getByRole('searchbox').fill(alert.id);
  await count(1);
  await page.getByRole('button', { name: 'Limpiar' }).click();
  await count(21);
});

test('el detalle y la precisión de puntuación corresponden al registro elegido', async (t) => {
  const page = await openDashboard(t);
  const alert = snapshot.alerts.find((row) => row.worker !== snapshot.alerts[0].worker);
  const button = page.getByRole('button', { name: `Ver alerta ${alert.id}`, exact: true });
  await button.focus();
  await button.press('Enter');
  await page.getByRole('button', { name: `Ver alerta ${alert.id}`, exact: true, pressed: true }).waitFor();
  const detail = page.getByRole('complementary', { name: 'Detalle de alerta' });
  assert.equal(await detail.locator('h3').innerText(), alert.worker);
  assert.equal(await detail.locator('code').innerText(), alert.id);
  assert.equal(await detail.locator('.numeric').innerText(), formatScore(alert.score));
  assert.equal(await detail.locator('.numeric').getAttribute('title'), String(alert.score));
  assert.equal(await detail.locator('.explanation p').innerText(), alert.explanation);
  assert.equal(await detail.locator('.facts dd').first().innerText(), String(alert.facts.operation_count));
});

test('el escritorio se ajusta al ancho y solo solicita recursos locales', async (t) => {
  const page = await openDashboard(t);
  const origins = new Set();
  const errors = [];
  page.on('request', (request) => origins.add(new URL(request.url()).origin));
  page.on('pageerror', (error) => errors.push(error.message));
  await page.reload({ waitUntil: 'networkidle' });
  assert.deepEqual([...origins], [new URL(base).origin]);
  assert.deepEqual(errors, []);
  for (const [width, height] of [[1440, 1050], [1280, 800], [390, 844]]) {
    await page.setViewportSize({ width, height });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  }
  const evidence = process.env.HU07_SCREENSHOT_PATH;
  if (evidence) {
    await page.setViewportSize({ width: 1440, height: 1050 });
    await page.screenshot({ path: evidence, fullPage: true });
  }
});

test('si falta el snapshot, muestra el error y permite reintentar', async (t) => {
  const page = await browser.newPage();
  t.after(() => page.close());
  await page.route('**/dashboard-snapshot.json', (route) => route.fulfill({ status: 404 }), { times: 1 });
  await page.goto(base);
  await page.getByRole('heading', { name: 'No se pudo cargar el snapshot' }).waitFor();
  assert.equal(await page.locator('.metric').count(), 0);
  await page.getByRole('button', { name: 'Reintentar' }).click();
  await page.getByRole('heading', { name: 'Registro de alertas' }).waitFor();
  assert.equal(await page.locator('.result-count').innerText(), '21 de 21');
});
