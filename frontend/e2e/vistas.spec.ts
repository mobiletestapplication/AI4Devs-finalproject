import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { expect, type Page, test } from '@playwright/test';

import { DIRECTORIO_XLSX } from './preparar';

/**
 * Vistas del dashboard (fe-03-estrategias): pestañas, Estrategias y Rentabilidad contra nginx
 * y su CSP reales. Cada título empieza por el identificador del escenario que cubre.
 *
 * Leen la cartera de demo que deja el recorrido de carga; si se ejecutan solas, la importan.
 */

const PESTANAS = ['Cartera', 'Rentabilidad', 'Estrategias', 'Backtesting', 'Recomendaciones'];
const TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const AVISO = 'Las señales son orientativas y no constituyen asesoramiento financiero';

test.beforeAll(async ({ request }) => {
  const actuales = await request.get('/api/cartera/posiciones');
  const posiciones = (await actuales.json()) as unknown[];
  if (posiciones.length > 0) return;
  const respuesta = await request.post('/api/cartera/importacion', {
    multipart: {
      fichero: {
        name: 'cartera-valida.xlsx',
        mimeType: TIPO_XLSX,
        buffer: readFileSync(join(DIRECTORIO_XLSX, 'cartera-valida.xlsx')),
      },
    },
  });
  expect(respuesta.status()).toBe(201);
});

/** Registra las violaciones de la CSP de nginx: ninguna vista puede provocarlas. */
async function vigilarCsp(pagina: Page): Promise<() => string[]> {
  const mensajes: string[] = [];
  pagina.on('console', (m) => {
    if (/Content Security Policy|Refused to/i.test(m.text())) mensajes.push(m.text());
  });
  await pagina.addInitScript(() => {
    document.addEventListener('securitypolicyviolation', (e) => {
      const lista = ((window as unknown as { __csp?: string[] }).__csp ??= []);
      lista.push(`${e.violatedDirective}: ${e.blockedURI}`);
    });
  });
  return () => mensajes;
}

async function violacionesDeCsp(pagina: Page, consola: () => string[]): Promise<string[]> {
  const delNavegador = await pagina.evaluate(
    () => (window as unknown as { __csp?: string[] }).__csp ?? [],
  );
  return [...consola(), ...delNavegador];
}

const pestana = (pagina: Page, nombre: string) => pagina.getByRole('tab', { name: nombre });

test('navegacion-dashboard::Pestañas del dashboard::Pestañas bajo el aviso legal', async ({ page }) => {
  await page.goto('/');

  const aviso = page.getByRole('note');
  const lista = page.getByRole('tablist');
  await expect(aviso).toHaveText(`${AVISO}.`);
  await expect(page.getByRole('tab')).toHaveText(PESTANAS);
  const cajaAviso = await aviso.boundingBox();
  const cajaLista = await lista.boundingBox();
  expect(cajaAviso && cajaLista && cajaLista.y > cajaAviso.y + cajaAviso.height - 1).toBe(true);
  await expect(pestana(page, 'Cartera')).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByLabel('Seleccionar fichero')).toBeAttached();
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toBeVisible();
});

test('navegacion-dashboard::Pestañas del dashboard::Una vista por pestaña', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toBeVisible();

  await pestana(page, 'Rentabilidad').click();

  await expect(page.getByRole('heading', { level: 2, name: 'Rentabilidad' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toHaveCount(0);
  await expect(page.getByLabel('Seleccionar fichero')).toHaveCount(0);
  await expect(pestana(page, 'Rentabilidad')).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByRole('note')).toBeVisible();
});

test('navegacion-dashboard::Cambio de pestaña::Navegación con el teclado', async ({ page }) => {
  await page.goto('/');
  await pestana(page, 'Cartera').focus();

  await page.keyboard.press('ArrowRight');
  await expect(pestana(page, 'Rentabilidad')).toBeFocused();
  await expect(pestana(page, 'Rentabilidad')).toHaveAttribute('aria-selected', 'true');
  await page.keyboard.press('End');
  await expect(pestana(page, 'Recomendaciones')).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(pestana(page, 'Cartera')).toBeFocused();
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toBeVisible();
});

test('navegacion-dashboard::Cambio de pestaña::Enlace directo y botón Atrás', async ({ page }) => {
  await page.goto('/#/estrategias');
  await expect(pestana(page, 'Estrategias')).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByRole('heading', { level: 2, name: 'Estrategias' })).toBeVisible();

  await pestana(page, 'Backtesting').click();
  await expect(pestana(page, 'Backtesting')).toHaveAttribute('aria-selected', 'true');
  await page.goBack();

  await expect(pestana(page, 'Estrategias')).toHaveAttribute('aria-selected', 'true');
  expect(page.url()).toContain('#/estrategias');
});

for (const titulo of ['Backtesting', 'Recomendaciones']) {
  test(`navegacion-dashboard::Vistas pendientes de las pestañas::${titulo} pendiente`, async ({ page }) => {
    await page.goto('/');

    await pestana(page, titulo).click();

    await expect(page.getByRole('heading', { level: 2, name: titulo })).toBeVisible();
    await expect(page.getByText('Esta sección estará disponible próximamente.')).toBeVisible();
  });
}

test('estrategias-indicador::Tabla y gráfico de señales en pantalla::Detalle de un ticker', async ({
  page,
}) => {
  const consola = await vigilarCsp(page);
  await page.goto('/#/estrategias');

  // La cartera de demo tiene AAPL y NVDA abiertas (MSFT está cerrada).
  const tabla = page.getByRole('table', { name: /Señal de cada ticker/ });
  await expect(tabla.getByRole('row', { name: /^AAPL/ })).toBeVisible();
  await expect(tabla.getByRole('row', { name: /^NVDA/ })).toBeVisible();
  await expect(tabla.getByRole('row', { name: /^MSFT/ })).toHaveCount(0);
  await expect(tabla.locator('.etiqueta-senal').first()).toBeVisible();
  await expect(page.getByLabel('Periodo')).toHaveValue('14');

  await tabla.getByRole('button', { name: 'AAPL' }).click();

  const grafico = page.getByRole('img', { name: /Gráfico de AAPL/ });
  await expect(grafico).toBeVisible();
  // Lightweight Charts dibuja en canvas: debe haber al menos uno con tamaño real.
  await expect(grafico.locator('canvas').first()).toBeVisible();
  const caja = await grafico.boundingBox();
  expect((caja?.width ?? 0) > 200 && (caja?.height ?? 0) > 200).toBe(true);
  await expect(page.getByRole('note')).toBeVisible();
  expect(await violacionesDeCsp(page, consola)).toEqual([]);
});

test('estrategias-indicador::Selección de estrategia en pantalla::Estrategia seleccionada compartida', async ({
  page,
}) => {
  await page.goto('/#/estrategias');
  await expect(page.getByLabel('Periodo')).toBeVisible();

  await page.getByLabel('Estrategia', { exact: true }).selectOption('cruce-medias');
  await page.getByLabel('Media corta').fill('20');
  await page.getByLabel('Media larga').fill('100');
  await expect(page.getByRole('row', { name: /^AAPL/ })).toContainText('Corta');
  await pestana(page, 'Rentabilidad').click();
  await pestana(page, 'Estrategias').click();

  await expect(page.getByLabel('Estrategia', { exact: true })).toHaveValue('cruce-medias');
  await expect(page.getByLabel('Media corta')).toHaveValue('20');
  await expect(page.getByLabel('Media larga')).toHaveValue('100');
});

test('estrategias-indicador::Selección de estrategia en pantalla::Parámetro no válido', async ({
  page,
}) => {
  await page.goto('/#/estrategias');
  await page.getByLabel('Estrategia', { exact: true }).selectOption('cruce-medias');
  await page.getByLabel('Media larga').fill('100');
  await expect(page.getByRole('row', { name: /^AAPL/ })).toBeVisible();

  await page.getByLabel('Media corta').fill('150');

  await expect(page.getByRole('alert')).toHaveText('la media corta debe ser menor que la larga');
  await expect(page.getByLabel('Media corta')).toHaveAttribute('aria-invalid', 'true');
});

test('rentabilidad-twr::Panel de rentabilidad en pantalla::Indicadores principales', async ({ page }) => {
  const consola = await vigilarCsp(page);
  await page.goto('/#/rentabilidad');

  await expect(page.getByText('TWR acumulada')).toBeVisible();
  await expect(page.getByText('TWR anualizada')).toBeVisible();
  await expect(page.getByText('¿Qué mide la TWR?')).toBeVisible();
  await expect(page.getByText(/^SPY: /)).toBeVisible();
  // Curvas: dos líneas de Recharts (cartera y SPY, esta discontinua) y leyenda.
  const curvas = page.getByRole('img', { name: /Curvas base 100/ });
  await expect(curvas.locator('.recharts-line-curve')).toHaveCount(2);
  await expect(curvas.locator('.recharts-line-curve').nth(1)).toHaveAttribute('stroke-dasharray', '6 4');
  await expect(curvas.locator('.recharts-legend-wrapper')).toContainText('SPY');
  expect(await violacionesDeCsp(page, consola)).toEqual([]);
});

test('rentabilidad-twr::Panel de rentabilidad en pantalla::Cambio de granularidad', async ({ page }) => {
  await page.goto('/#/rentabilidad');
  const tabla = page.getByRole('table', { name: /^TWR (mensual|semanal)$/ });
  await expect(tabla).toBeVisible();
  const mensuales = await tabla.getByRole('row').count();

  await page.getByRole('radio', { name: 'Semanal' }).check();

  await expect(page.getByRole('table', { name: 'TWR semanal' })).toBeVisible();
  expect(await page.getByRole('table', { name: 'TWR semanal' }).getByRole('row').count()).toBeGreaterThan(mensuales);
  await expect(page.getByRole('row', { name: /^\d{4}-W\d{2}/ }).first()).toBeVisible();
});

test('rentabilidad-twr::Rendimiento por posición con total en pantalla::Filas y total', async ({
  page,
}) => {
  await page.goto('/#/rentabilidad');

  const tabla = page.getByRole('table', { name: 'Rendimiento de cada posición y total' });
  await expect(tabla.getByRole('row', { name: /^AAPL/ })).toContainText('+1.901,00 USD');
  await expect(tabla.getByRole('row', { name: /^MSFT/ })).toContainText('Cerrada');
  await expect(tabla.getByRole('row', { name: /^MSFT/ })).toContainText('+275,00 USD');
  await expect(tabla.getByRole('row', { name: /^NVDA/ })).toContainText('+167,10 USD');
  // Σ 1.901,00 + 275,00 + 167,10 = 2.343,10 USD sobre 3.925,63 USD de coste de compra.
  const total = tabla.getByRole('row', { name: /^Total/ });
  await expect(total).toContainText('3.925,63 USD');
  await expect(total).toContainText('+2.343,10 USD');
  await expect(total).toContainText('+59,69 %');
  await expect(total.locator('.rendimiento--positivo').first()).toBeVisible();
});
