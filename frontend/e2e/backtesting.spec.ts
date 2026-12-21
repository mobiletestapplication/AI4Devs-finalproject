import { expect, test } from '@playwright/test';

import { asegurarCartera, vigilarCsp, violacionesDeCsp } from './comun';

/**
 * Backtesting (fe-04-backtesting) contra nginx y su CSP reales, con la cartera de demo.
 * El 429 va el último: agota el límite de 10 backtests por minuto de la API.
 */

test.beforeAll(async ({ request }) => asegurarCartera(request));

test('backtesting::Sección de backtesting en pantalla::Comparativa de métricas — con la cartera de demo', async ({
  page,
}) => {
  const consola = await vigilarCsp(page);
  await page.goto('/#/backtesting');

  await page.getByRole('button', { name: 'Ejecutar backtest' }).click();

  const tabla = page.getByRole('table', { name: /Métricas de la cartera real/ });
  await expect(tabla).toBeVisible();
  await expect(tabla.getByRole('row', { name: /^Cartera real/ })).toBeVisible();
  await expect(tabla.getByRole('row', { name: /Comprar y mantener/ })).toContainText('Línea base');
  await expect(tabla.getByRole('row', { name: /^Índice SPY/ })).toContainText('Línea base');
  await expect(page.getByRole('img', { name: /Curvas base 100/ })).toBeVisible();
  await expect(page.getByRole('table', { name: /Operaciones simuladas de/ })).toBeVisible();
  await expect(page.getByText('Las rentabilidades pasadas no garantizan rentabilidades futuras')).toBeVisible();

  // El resultado sobrevive al cambio de pestaña, sin una nueva ejecución.
  await page.getByRole('tab', { name: 'Estrategias' }).click();
  await page.getByRole('tab', { name: 'Backtesting' }).click();
  await expect(tabla).toBeVisible();

  expect(await violacionesDeCsp(page, consola)).toEqual([]);
});

test('ninguna pestaña desborda la pantalla en móvil, tampoco Backtesting con resultado ni Recomendaciones', async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  // Backtesting primero y sin pasar por Rentabilidad: sus estilos van en otro paquete.
  await page.goto('/#/backtesting');
  await page.getByRole('button', { name: 'Ejecutar backtest' }).click();
  await expect(page.getByRole('table', { name: /Métricas de la cartera real/ })).toBeVisible();

  for (const hash of ['backtesting', 'rentabilidad', 'estrategias', 'recomendaciones', 'cartera']) {
    await page.goto(`/#/${hash}`);
    await page.waitForLoadState('networkidle');
    const ancho = await page.evaluate(() => document.documentElement.scrollWidth);
    expect(ancho, `#/${hash} no debe superar el ancho de la pantalla`).toBeLessThanOrEqual(390);
  }
});

test('seguridad-api::Límite de frecuencia de las operaciones caras::Límite en pantalla — por HTTP real', async ({
  page,
  request,
}) => {
  // Se agota el límite de 10 por minuto desde la API; el siguiente, desde la pantalla, recibe 429.
  for (let i = 0; i < 12; i++) {
    const respuesta = await request.post('/api/backtests', { data: {} });
    if (respuesta.status() === 429) break;
  }
  await page.goto('/#/backtesting');

  await page.getByRole('button', { name: 'Ejecutar backtest' }).click();

  await expect(page.getByRole('alert')).toContainText(/Espera \d+ segundos antes de reintentar/);
});
