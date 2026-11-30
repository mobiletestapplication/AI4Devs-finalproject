/**
 * Cliente HTTP común sobre los tipos generados desde el OpenAPI (design W5 de fe-01-watchlist).
 *
 * `esquema.ts` y `openapi.json` se generan con `npm run tipos`; no se editan a mano.
 */

import type { components } from './esquema';
import { leerProblema, type Problema } from './problema';

export type Esquemas = components['schemas'];

export type Resultado<T> = { ok: true; datos: T } | { ok: false; problema: Problema };

/** Error de una consulta, para TanStack Query, que espera una excepción. */
export class ErrorApi extends Error {
  constructor(readonly problema: Problema) {
    super(problema.titulo);
    this.name = 'ErrorApi';
  }
}

export const ERROR_DE_RED: Problema = {
  status: 0,
  titulo: 'Error',
  detalle: null,
  errores: [],
  campos: [],
  reintentarEn: null,
  incidencia: null,
};

/** Hace la petición y devuelve el JSON de una respuesta 2xx o el `Problema` del error. */
export async function pedir<T>(ruta: string, opciones?: RequestInit): Promise<Resultado<T>> {
  let respuesta: Response;
  try {
    respuesta = await fetch(ruta, opciones);
  } catch {
    return { ok: false, problema: ERROR_DE_RED };
  }
  if (!respuesta.ok) {
    return { ok: false, problema: await leerProblema(respuesta) };
  }
  return { ok: true, datos: (await respuesta.json()) as T };
}
