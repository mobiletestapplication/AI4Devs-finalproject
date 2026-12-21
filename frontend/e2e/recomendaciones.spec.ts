import { expect, type Page, test } from '@playwright/test';

import { asegurarCartera, vigilarCsp, violacionesDeCsp } from './comun';

/**
 * Recomendaciones (be-06-fe-05-recomendaciones) contra nginx y su CSP reales, con la cartera de
 * demo: con `cruce-medias` de 20 y 100 sesiones, AAPL y NVDA son compras con histórico de sobra
 * para el ATR(14). La estrategia se elige en Estrategias y se comparte en memoria.
 */

test.beforeAll(async ({ request }) => asegurarCartera(request));

async function abrirConCruceDeMedias(page: Page): Promise<void> {
  await page.goto('/#/estrategias');
  await page.getByLabel('Estrategia', { exact: true }).selectOption('cruce-medias');
  await page.getByLabel('Media corta').fill('20');
  await page.getByLabel('Media larga').fill('100');
  await expect(page.getByRole('table', { name: /Señal de cada ticker/ })).toBeVisible();
  await page.getByRole('tab', { name: 'Recomendaciones' }).click();
}

test('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Lista de operaciones — con la cartera de demo', async ({
  page,
}) => {
  const consola = await vigilarCsp(page);
  await abrirConCruceDeMedias(page);

  await expect(page.getByRole('heading', { level: 1, name: 'Recomendaciones' })).toBeVisible();
  const lista = page.getByRole('list', { name: 'Operaciones recomendadas' });
  await expect(lista.getByRole('listitem')).toHaveCount(2);
  for (const ticker of ['AAPL', 'NVDA']) {
    const fila = lista.getByRole('listitem').filter({ hasText: ticker });
    await expect(fila.getByText('Comprar')).toBeVisible();
    await expect(fila.getByRole('meter', { name: `Intensidad de ${ticker}` })).toBeVisible();
    await expect(fila.getByText('Stop-loss', { exact: true })).toBeVisible();
    await expect(fila.getByText('Objetivo', { exact: true })).toBeVisible();
    await expect(fila).toContainText(/\d+ acciones? · [\d.,]+ USD \(\d+,\d{2} % de la cartera\)/);
    await expect(fila).toContainText(/SMA\(20\) = .*por encima de SMA\(100\)/);
  }
  await expect(page.getByText(/Estrategia aplicada: Cruce de medias/)).toBeVisible();
  await expect(page.getByText('Sesión usada: 2026-11-27')).toBeVisible();
  await expect(page.getByText(/Solo hay 2 operaciones/)).toBeVisible();
  await expect(
    page.getByText('Las operaciones recomendadas no constituyen asesoramiento financiero'),
  ).toBeVisible();

  expect(await violacionesDeCsp(page, consola)).toEqual([]);
});

test('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Cambio del riesgo — con la cartera de demo', async ({
  page,
}) => {
  await abrirConCruceDeMedias(page);
  const primera = page.getByRole('listitem').first();
  await expect(primera).toContainText('la pérdida sería de hasta el 1 % de la cartera');
  const antes = await primera.getByText(/acciones? ·/).innerText();

  const campo = page.getByLabel(/Riesgo por operación/);
  await campo.fill('2');

  await expect(primera).toContainText('la pérdida sería de hasta el 2 % de la cartera');
  expect(await primera.getByText(/acciones? ·/).innerText()).not.toBe(antes);

  await campo.fill('10');
  await expect(page.getByRole('alert')).toHaveText('El riesgo debe estar entre 0,1 y 5');
  // Con un valor no válido se conserva el último cálculo.
  await expect(primera).toContainText('la pérdida sería de hasta el 2 % de la cartera');
});

test('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Señales recientes — con la cartera de demo', async ({
  page,
}) => {
  await abrirConCruceDeMedias(page);
  await expect(page.getByRole('listitem')).toHaveCount(2);

  await page.getByRole('checkbox', { name: 'Solo señales recientes' }).check();

  // En la cartera de demo las dos señales llevan más de 5 sesiones.
  await expect(page.getByText(/No hay señales recientes para esta estrategia\./)).toBeVisible();
  await expect(page.getByText(/para esta estrategia hoy/)).toHaveCount(0);
  await expect(page.getByRole('listitem')).toHaveCount(0);
});
