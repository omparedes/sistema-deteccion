const assert = require('node:assert/strict');
const { mkdirSync, writeFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { after, before, test } = require('node:test');
const { chromium } = require('playwright-core');

const base = process.env.HU07_URL || 'http://127.0.0.1:4207';
const directory = process.env.HU07_EVIDENCE_DIR || resolve(__dirname, '../../../data/private/hu07-evidence');
const manifest = [];
let browser;
before(async () => {
  mkdirSync(directory, { recursive: true });
  const executablePath = process.env.HU07_CHROMIUM;
  browser = await chromium.launch(executablePath ? { executablePath } : { channel: 'msedge' });
});
after(async () => {
  writeFileSync(resolve(directory, 'manifest.json'), JSON.stringify({ origin: base, synthetic: true, captures: manifest }, null, 2));
  await browser?.close();
});

async function open(t) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 1 });
  page.setDefaultTimeout(12000);
  t.after(() => page.close());
  await page.goto(base);
  await page.getByRole('heading', { name: 'Registro de alertas' }).waitFor();
  return page;
}
async function navigate(page, name) {
  await page.getByRole('navigation', { name: 'Secciones principales' }).getByRole('button', { name, exact: false }).click();
  await page.waitForFunction(name => [...document.querySelectorAll('.section-nav button')].some(button => button.getAttribute('aria-current') === 'page' && button.textContent.includes(name)), name);
  await page.evaluate(() => window.scrollTo(0, 0));
}
async function capture(page, filename, target) {
  await page.screenshot({ path: resolve(directory, filename) });
  await (target || page).screenshot({ path: resolve(directory, filename.replace('.png', '.full.png')), ...(target ? {} : { fullPage: true }) });
  manifest.push({ file: filename, full: filename.replace('.png', '.full.png'), viewport: '1920x1080', verified: true });
}
async function infer(page, index) {
  const lab = page.getByRole('region', { name: 'Laboratorio de detección', exact: true });
  await lab.locator('.scenario').nth(index).click();
  const [response] = await Promise.all([
    page.waitForResponse(r => r.url().endsWith('/api/lab/analyze') && r.request().method() === 'POST'),
    lab.getByRole('button', { name: 'Analizar con Isolation Forest', exact: true }).click(),
  ]);
  assert.equal(response.status(), 200);
  await lab.locator('.classification').waitFor();
  return response.json();
}

test('navegación, persistencia del formulario, comparación de orígenes y perfil real', async t => {
  const page = await open(t);
  const historical = await page.locator('.metric strong').allTextContents();
  assert.equal(await page.locator('.section-nav button').count(), 6);
  await capture(page, '01-monitoreo.png');
  await navigate(page, 'Laboratorio de detección');
  await page.getByLabel('Operaciones', { exact: true }).fill('10');
  await navigate(page, 'Modelo y evaluación');
  await navigate(page, 'Laboratorio de detección');
  assert.equal(await page.getByLabel('Operaciones', { exact: true }).inputValue(), '10');
  await page.getByRole('button', { name: 'Reiniciar formulario' }).click();
  await capture(page, '02-laboratorio.png', page.locator('app-laboratory'));
  for (let i = 0; i < 3; i++) {
    const result = await infer(page, i);
    assert.ok(Math.abs(result.score - [0.3722844823266079, 0.717799396921058, 0.8463144030314408][i]) < 1e-12);
    if (i === 0) await capture(page, '03-habitual.png', page.locator('app-laboratory'));
    if (i === 2) {
      assert.equal(result.priority, 'high');
      await capture(page, '04-anomala-alta.png', page.locator('app-laboratory'));
    }
  }
  const histogram = page.locator('app-dashboard-charts:visible');
  assert.match(await histogram.innerText(), /Última simulación 0.846314/);
  assert.equal(await histogram.locator('.high-line').count(), 1);
  await histogram.scrollIntoViewIfNeeded();
  await capture(page, '09-histograma.png', histogram);
  await navigate(page, 'Comparador');
  await page.getByRole('button', { name: 'Analizar los tres escenarios' }).click();
  await page.locator('.comparison-score strong').filter({ hasText: '0.372284' }).waitFor();
  assert.deepEqual(await page.locator('.comparison-score strong').allTextContents(), ['0.372284', '0.717799']);
  assert.equal(await page.locator('.comparison-table tbody tr').count(), 11);
  await capture(page, '05-comparador.png', page.locator('app-activity-comparison section:visible'));
  const windows = await (await page.request.get(base + '/api/demo/windows')).json();
  await page.getByRole('combobox', { name: 'Actividad B', exact: true }).selectOption(windows[0].id);
  await page.getByText('Histórica · prueba / run-02', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Perfil del trabajador', exact: true }).click();
  await page.getByRole('heading', { name: 'Perfil descriptivo del trabajador sintético' }).waitFor();
  const profile = await (await page.request.get(base + '/api/demo/profile/EMP009')).json();
  assert.deepEqual(await page.locator('app-activity-comparison .evaluation-metrics strong').allTextContents(), ['72', '14', String(profile.anomaly_count)]);
  assert.equal(await page.locator('.profile-bars button').count(), 72);
  await capture(page, '14-perfil.png', page.locator('app-activity-comparison section:visible'));
  await page.route('**/api/demo/profile/EMP002', route => route.abort(), { times: 1 });
  await page.getByLabel('Trabajador del perfil', { exact: true }).selectOption('EMP002');
  await page.getByRole('status').filter({ hasText: 'El perfil seleccionado no está disponible.' }).waitFor();
  await navigate(page, 'Monitoreo de anomalías');
  assert.deepEqual(await page.locator('.metric strong').allTextContents(), historical);
  for (const section of ['Comparador', 'Modelo y evaluación', 'Evidencias y capacitación', 'Laboratorio de detección', 'Trazabilidad de actividades', 'Monitoreo de anomalías']) {
    await navigate(page, section);
    await page.setViewportSize({ width: 390, height: 844 });
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true, section);
    await page.setViewportSize({ width: 1920, height: 1080 });
  }
});

test('trazabilidad EMP009, eventos reales, reproducción y vector original', async t => {
  const page = await open(t);
  await page.getByRole('button', { name: 'Ver trazabilidad de EMP009', exact: true }).click();
  await page.getByText('Pertenencia de 12 eventos verificada', { exact: true }).waitFor();
  assert.match(await page.locator('app-trace-view').innerText(), /20:00–21:00 Lima/);
  assert.equal(await page.locator('.event-table tbody tr').count(), 12);
  const trace = await (await page.request.get(base + '/api/demo/trace/3be686b1-fe7e-5196-9aad-014e32ff0bec')).json();
  assert.equal(trace.membership_verified, true);
  assert.equal(trace.raw_available, true);
  assert.equal(trace.events.reduce((sum, e) => sum + e.bytes, 0), 213116071);
  await capture(page, '06-trazabilidad.png', page.locator('app-trace-view section').first());
  await page.getByRole('button', { name: 'Siguiente', exact: true }).click();
  await page.waitForFunction(() => document.querySelectorAll('app-trace-view details')[1].open);
  assert.equal(await page.locator('app-trace-view details').nth(1).getAttribute('open'), '');
  await page.getByRole('button', { name: 'Ver explicación', exact: true }).click();
  await page.locator('app-trace-view .interpretation').waitFor();
  assert.match(await page.locator('app-trace-view .interpretation').innerText(), /enlace RAW/);
  const event = trace.events.at(-1);
  await page.getByRole('button', { name: event.source_id, exact: true }).click();
  await page.waitForFunction(() => document.querySelectorAll('app-trace-view details')[2].open);
  assert.match(await page.locator('app-trace-view details').nth(2).innerText(), new RegExp(event.source_id));
  await page.getByRole('heading', { name: 'Línea de tiempo de operaciones' }).scrollIntoViewIfNeeded();
  await capture(page, '07-linea-tiempo.png', page.locator('app-trace-view section').nth(1));
  await page.locator('.steps button').nth(4).click();
  await page.waitForFunction(() => document.querySelectorAll('app-trace-view details')[4].open);
  await page.evaluate(() => window.scrollTo(0, 0));
  assert.equal(await page.locator('app-trace-view details').nth(4).locator('.feature-grid > div').count(), 11);
  await capture(page, '08-vector.png', page.locator('app-trace-view details').nth(4));
  await page.getByRole('button', { name: 'Reiniciar recorrido' }).click();
  await page.locator('.steps button[aria-pressed="true"]').filter({ hasText: 'Fuente' }).waitFor();
  assert.equal(await page.locator('.steps button').first().getAttribute('aria-pressed'), 'true');
});

test('evaluación científica, parámetros, ficha imprimible, capacitación y capturas', async t => {
  const page = await open(t);
  await navigate(page, 'Modelo y evaluación');
  await page.getByRole('heading', { name: 'Del registro al resultado' }).waitFor();
  assert.equal(await page.locator('.experiment-flow article').count(), 7);
  await capture(page, '12-experimento.png', page.locator('app-model-evaluation section:visible'));
  await page.getByRole('button', { name: 'Comparación de modelos', exact: true }).click();
  await page.getByRole('heading', { name: 'Comparación de configuraciones' }).waitFor();
  assert.equal(await page.locator('app-model-evaluation section:visible table tbody tr').count(), 2);
  assert.match(await page.locator('app-model-evaluation section:visible').innerText(), /33.33%/);
  await capture(page, '11-modelos.png', page.locator('app-model-evaluation section:visible'));
  await page.getByRole('button', { name: 'Evaluación de prueba', exact: true }).click();
  await page.getByRole('heading', { name: 'Evaluación final en prueba' }).waitFor();
  assert.deepEqual(await page.locator('.confusion td strong').allTextContents(), ['258', '17', '2', '4']);
  assert.deepEqual(await page.locator('app-model-evaluation .evaluation-metrics strong').allTextContents(), ['19.05%', '66.67%', '29.63%']);
  await capture(page, '10-matriz.png', page.locator('app-model-evaluation section:visible'));
  await page.getByRole('button', { name: 'Parámetros', exact: true }).click();
  await page.getByRole('heading', { name: 'Comprender los parámetros' }).waitFor();
  assert.equal(await page.locator('app-model-evaluation section:visible details').count(), 5);
  await navigate(page, 'Evidencias y capacitación');
  await page.getByRole('article', { name: 'Ficha imprimible de alerta' }).waitFor();
  assert.match(await page.locator('.print-sheet').innerText(), /EMP009/);
  assert.equal(await page.locator('.sheet-features > div').count(), 11);
  await capture(page, '13-ficha.png', page.locator('.print-sheet'));
  await page.emulateMedia({ media: 'print' });
  assert.equal(await page.locator('.print-sheet').isVisible(), true);
  assert.equal(await page.locator('.topbar').isVisible(), false);
  await page.pdf({ path: resolve(directory, 'ficha-EMP009.pdf'), printBackground: true, preferCSSPageSize: true });
  await page.emulateMedia({ media: 'screen' });
  await page.getByRole('button', { name: 'Capacitación y glosario' }).click();
  assert.equal(await page.locator('.glossary details').count(), 16);
  await page.getByRole('button', { name: 'Recorrido guiado de 3 minutos' }).click();
  assert.match(await page.locator('.tour-bar').innerText(), /1\/4/);
  await page.locator('.tour-bar').getByRole('button', { name: 'Siguiente', exact: true }).click();
  await page.getByRole('heading', { level: 1, name: 'Laboratorio de detección', exact: true }).waitFor();
  assert.match(await page.getByRole('heading', { level: 1 }).innerText(), /Laboratorio/);
  await page.getByRole('button', { name: 'Finalizar recorrido' }).click();
  await navigate(page, 'Evidencias y capacitación');
  await page.getByRole('button', { name: 'Recorrido guiado de 10 minutos' }).click();
  await page.locator('.tour-bar').filter({ hasText: '1/7' }).waitFor();
  await page.locator('.tour-bar').getByRole('button', { name: 'Siguiente', exact: true }).click();
  await page.locator('.tour-bar').filter({ hasText: '2/7' }).waitFor();
  await page.getByRole('button', { name: 'Finalizar recorrido' }).click();
});
