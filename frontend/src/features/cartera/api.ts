/**
 * Llamadas de la feature Cartera (design I10 de be-01b-importacion y W5 de fe-01-watchlist).
 *
 * Los tipos vienen de `shared/api/esquema.ts`, generado desde el OpenAPI.
 */

import { type Esquemas, pedir } from '../../shared/api/cliente';
import type { Problema } from '../../shared/api/problema';

export const RUTA_IMPORTACION = '/api/cartera/importacion';
export const CAMPO_FICHERO = 'fichero';

export interface Recuentos {
  posiciones: number;
  abiertas: number;
  cerradas: number;
}

export type ResultadoImportacion =
  | { tipo: 'importada'; recuentos: Recuentos }
  | { tipo: 'rechazada'; problema: Problema };

export async function importarCartera(fichero: File): Promise<ResultadoImportacion> {
  const cuerpo = new FormData();
  cuerpo.append(CAMPO_FICHERO, fichero);
  const resultado = await pedir<Esquemas['RespuestaImportacion']>(RUTA_IMPORTACION, {
    method: 'POST',
    body: cuerpo,
  });
  if (!resultado.ok) return { tipo: 'rechazada', problema: resultado.problema };
  const { posiciones_importadas, abiertas, cerradas } = resultado.datos;
  return { tipo: 'importada', recuentos: { posiciones: posiciones_importadas, abiertas, cerradas } };
}

export { obtenerPosiciones, type Posicion, RUTA_POSICIONES } from '../../shared/api/posiciones';
