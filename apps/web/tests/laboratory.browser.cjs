const assert = require('node:assert/strict');
const { resolve } = require('node:path');
const { after, before, test } = require('node:test');
const { chromium } = require('playwright-core');

const base = process.env.HU07_URL || 'http://127.0.0.1:4207';
const formatScore = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 6, maximumFractionDigits: 6 }).format;
let browser;
before(async () => {
  const executablePath = process.env.HU07_CHROMIUM;
  browser = await chromium.launch(executablePath ? { executablePath } : { channel: 'msedge' });
});
after(async () => { await browser?.close(); });

async function openLab(t) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, deviceScaleFactor: 1 });
  t.after(() => page.close());
  await page.goto(base);
  await page.getByRole('navigation', { name: 'Secciones principales' }).getByRole('button', { name: 'Laboratorio de detección' }).click();
  const lab = page.getByRole('region', { name: 'Laboratorio de detección', exact: true });
  await lab.waitFor();
  return { page, lab };
}

async function analyze(lab, page) {
  const [response] = await Promise.all([
    page.waitForResponse((response) => response.url().endsWith('/api/lab/analyze') && response.request().method() === 'POST'),
    lab.getByRole('button', { name: 'Analizar con Isolation Forest', exact: true }).click(),
  ]);
  assert.equal(response.status(), 200);
  await lab.locator('.classification').waitFor();
  return response.json();
}

test('los tres escenarios consultan la API real y conservan los indicadores históricos', async (t) => {
  const { page, lab } = await openLab(t);
  const historical = await page.locator('.metric strong').allTextContents();
  const evidence = process.env.HU07_LAB_EVIDENCE;
  if (evidence) await lab.screenshot({ path: resolve(evidence, 'hu07-lab-form.png') });
  let anomalousCaptured = false;
  for (let i = 0; i < 3; i++) {
    await lab.locator('.scenario').nth(i).click();
    const result = await analyze(lab, page);
    assert.equal(await lab.getByLabel('Trabajador sintético', { exact: true }).inputValue(), result.worker);
    assert.equal(await lab.locator('.score-cards strong').nth(0).innerText(), formatScore(result.score));
    assert.equal(await lab.locator('.score-cards strong').nth(1).innerText(), formatScore(result.threshold));
    assert.equal(await lab.locator('.feature-vector dl > div').count(), 11);
    assert.equal(await lab.locator('.classification').innerText(), result.classification === 'normal' ? 'Normal' : 'Anómala');
    assert.equal(result.saved, false);
    assert.equal(result.run, 'run-02');
    if (i === 0) assert.equal(result.classification, 'normal');
    if (evidence && result.classification === 'normal') {
      await lab.screenshot({ path: resolve(evidence, 'hu07-lab-normal.png') });
    }
    if (evidence && result.classification === 'anomalous' && !anomalousCaptured) {
      await lab.screenshot({ path: resolve(evidence, 'hu07-lab-anomalous.png') });
      anomalousCaptured = true;
    }
    if (evidence && result.priority === 'high') {
      await lab.screenshot({ path: resolve(evidence, 'hu07-lab-high.png') });
    }
    assert.deepEqual(await page.locator('.metric strong').allTextContents(), historical);
    assert.equal(await page.locator('.result-count').innerText(), '21 de 21');
    console.log('Inferencia de navegador', i + 1, JSON.stringify({
      score: result.score, threshold: result.threshold, classification: result.classification, priority: result.priority,
    }));
  }
  for (const [width, height] of [[1440, 1050], [390, 844]]) {
    await page.setViewportSize({ width, height });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  }
});

test('muestra errores de relaciones inválidas y de conexión con la API', async (t) => {
  const { page, lab } = await openLab(t);
  await lab.getByLabel('Descargas', { exact: true }).fill('9');
  await lab.getByLabel('Subidas web', { exact: true }).fill('1');
  await lab.getByRole('button', { name: 'Analizar con Isolation Forest', exact: true }).click();
  await lab.getByRole('alert').waitFor();
  assert.match(await lab.getByRole('alert').innerText(), /suma de descargas/);
  await lab.locator('.scenario').first().click();
  await page.route('**/api/lab/analyze', (route) => route.abort(), { times: 1 });
  await lab.getByRole('button', { name: 'Analizar con Isolation Forest', exact: true }).click();
  await lab.getByRole('alert').waitFor();
  assert.match(await lab.getByRole('alert').innerText(), /API local está en ejecución/);
  assert.equal(await lab.locator('.classification').count(), 0);
});
