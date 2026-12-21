import { readFileSync } from 'node:fs';
import { join } from 'node:path';

import { expect, type APIRequestContext, type Page } from '@playwright/test';

import { DIRECTORIO_XLSX } from './preparar';

const TIPO_XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
/** Importa la cartera de demo si no hay cartera (las vistas leen la que deja el recorrido de carga). */
export async function asegurarCartera(request: APIRequestContext): Promise<void> {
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
}

/** Registra las violaciones de la CSP de nginx: ninguna vista puede provocarlas. */
export async function vigilarCsp(pagina: Page): Promise<() => string[]> {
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

export async function violacionesDeCsp(pagina: Page, consola: () => string[]): Promise<string[]> {
  const delNavegador = await pagina.evaluate(
    () => (window as unknown as { __csp?: string[] }).__csp ?? [],
  );
  return [...consola(), ...delNavegador];
}

