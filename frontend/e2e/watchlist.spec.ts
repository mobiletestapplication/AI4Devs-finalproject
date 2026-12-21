import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { expect, type Page, test } from '@playwright/test';

import { DIRECTORIO_XLSX } from './preparar';

/**
 * Recorrido de HU-1 (fe-01-watchlist, QA-01 parte 2): pasos 1, 2, 7 y 8 del recorrido de la
 * sección 2.6 del readme, "Marcado en una celda" y el manejo solo con teclado.
 * Cada título empieza por el identificador del escenario que cubre.
 */

const TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

test.describe.configure({ mode: 'serial' });

const ruta = (nombre: string) => join(DIRECTORIO_XLSX, nombre);

/** Arrastra el fichero sobre la zona de carga con un `drop` real de DataTransfer. */
async function arrastrar(pagina: Page, nombre: string) {
  const base64 = readFileSync(ruta(nombre)).toString('base64');
  const datos = await pagina.evaluateHandle(
    ({ base64, nombre, tipo }) => {
      const bytes = Uint8Array.from(atob(base64), (c) => c.charCodeAt(0));
      const transferencia = new DataTransfer();
      transferencia.items.add(new File([bytes], nombre, { type: tipo }));
      return transferencia;
    },
    { base64, nombre, tipo: TIPO_XLSX },
  );
  await pagina.getByRole('form', { name: 'Zona de carga' }).dispatchEvent('drop', { dataTransfer: datos });
}

async function elegirYEnviar(pagina: Page, nombre: string) {
  await pagina.getByLabel('Seleccionar fichero').setInputFiles(ruta(nombre));
  await pagina.getByRole('button', { name: 'Importar' }).click();
}

/** Abre la pantalla y espera a que se sepa si hay cartera: hasta entonces no se envía nada. */
async function abrir(pagina: Page) {
  await pagina.goto('/');
  await expect(pagina.getByText('Cargando la cartera…')).toHaveCount(0);
  await expect(pagina.getByRole('button', { name: 'Importar' })).toBeDisabled(); // sin fichero
}

const filas = (pagina: Page) => pagina.getByRole('table', { name: /Posiciones de la cartera/ }).getByRole('row');

test('importacion-cartera::Carga del fichero en pantalla::Pantalla sin cartera', async ({ page }) => {
  await abrir(page);

  await expect(page.getByText('Carga tu fichero de posiciones para ver la Watchlist.')).toBeVisible();
  await expect(page.getByRole('form', { name: 'Zona de carga' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toHaveCount(0);
});

test('importacion-cartera::Mensajes de error sin eco del contenido::Marcado en una celda', async ({
  page,
}) => {
  const alertas: string[] = [];
  page.on('dialog', async (dialogo) => {
    alertas.push(dialogo.message());
    await dialogo.dismiss();
  });
  await abrir(page);

  await elegirYEnviar(page, 'cartera-con-marcado.xlsx');

  const fila = page.getByRole('row', { name: /^2\b/ });
  await expect(fila).toBeVisible();
  await expect(fila).toContainText('«<img src=x onerror=a…»');
  await expect(page.locator('main img')).toHaveCount(0);
  expect(alertas).toEqual([]);
  // La cartera sigue vacía: el rechazo no guarda nada.
  await expect(page.getByRole('heading', { name: 'Watchlist' })).toHaveCount(0);
});

test('importacion-cartera::Carga del fichero en pantalla::Carga correcta', async ({ page }) => {
  await abrir(page);

  await arrastrar(page, 'cartera-valida.xlsx');

  await expect(page.getByText('posiciones importadas')).toBeVisible();
  await expect(page.getByText(/2 abiertas y 1 cerrada/)).toBeVisible();
  await expect(filas(page)).toHaveCount(4); // cabecera + 3 posiciones
  const aapl = page.getByRole('row', { name: /^AAPL/ });
  await expect(aapl).toContainText('+1.901,00 USD');
  await expect(aapl).toContainText('Long-Term');
  await expect(page.getByRole('row', { name: /^MSFT/ })).toContainText('Short-Term');
  await expect(page.getByText('Carga tu fichero de posiciones')).toHaveCount(0);
});

test('importacion-cartera::Carga del fichero en pantalla::Carga con errores', async ({ page }) => {
  await abrir(page);
  await expect(filas(page)).toHaveCount(4);

  await elegirYEnviar(page, 'cartera-con-errores.xlsx');
  await page.getByRole('button', { name: 'Sustituir' }).click();

  const errores = page.getByRole('table', { name: /Localízalos en tu Excel/ });
  await expect(errores).toBeVisible();
  await expect(errores.getByRole('row')).toHaveCount(3); // cabecera + 2 errores
  await expect(errores).toContainText('Cantidad');
  await expect(errores).toContainText('Ticker');
  // La Watchlist sigue con la cartera anterior.
  await expect(filas(page)).toHaveCount(4);
  await expect(page.getByRole('row', { name: /^NVDA/ })).toBeVisible();
});

test('importacion-cartera::Carga del fichero en pantalla::Confirmación de sustitución', async ({
  page,
}) => {
  await abrir(page);
  await expect(filas(page)).toHaveCount(4);
  await page.getByLabel('Seleccionar fichero').setInputFiles(ruta('cartera-sustitucion.xlsx'));

  await page.getByRole('button', { name: 'Importar' }).click();
  const dialogo = page.getByRole('dialog');
  await expect(dialogo).toContainText('La cartera actual será sustituida');
  await dialogo.getByRole('button', { name: 'Cancelar' }).click();
  await expect(dialogo).toBeHidden();
  await expect(filas(page)).toHaveCount(4);

  await page.getByRole('button', { name: 'Importar' }).click();
  await page.getByRole('button', { name: 'Sustituir' }).click();

  await expect(page.getByText('posición importada')).toBeVisible();
  await expect(filas(page)).toHaveCount(2); // cabecera + MSFT
  await expect(page.getByRole('row', { name: /^MSFT/ })).toContainText(`+275,00 USD`);
});

test('Teclado: la carga y la Watchlist se manejan sin ratón', async ({
  page,
}) => {
  await abrir(page);
  await expect(filas(page)).toHaveCount(2);

  // Fichero: el control es un input de tipo file alcanzable con Tab; Enter abre el explorador.
  await page.getByLabel('Seleccionar fichero').focus();
  const explorador = page.waitForEvent('filechooser');
  await page.keyboard.press('Enter');
  await (await explorador).setFiles(ruta('cartera-valida.xlsx'));
  await page.keyboard.press('Tab');
  await expect(page.getByRole('button', { name: 'Importar' })).toBeFocused();
  await page.keyboard.press('Enter');
  // Diálogo de sustitución: el foco empieza en Cancelar; Tab lleva a Sustituir.
  await expect(page.getByRole('button', { name: 'Cancelar' })).toBeFocused();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  await expect(filas(page)).toHaveCount(4);

  // Cabeceras: flechas para moverse y Enter para ordenar; segunda pulsación invierte.
  await page.getByRole('button', { name: /^Ticker/ }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('columnheader', { name: /Ticker/ })).toHaveAttribute('aria-sort', 'ascending');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('columnheader', { name: /Ticker/ })).toHaveAttribute('aria-sort', 'descending');
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('button', { name: /^Estado/ })).toBeFocused();
  await page.keyboard.press('ArrowLeft');
  await expect(page.getByRole('button', { name: /^Ticker/ })).toBeFocused();
  await expect(filas(page).nth(1)).toContainText('NVDA');
});
