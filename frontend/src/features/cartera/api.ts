/**
 * Llamada a POST /api/cartera/importacion (design I10 de be-01b-importacion).
 *
 * Tipos escritos a mano según la sección 4 del readme; FE-01 los sustituye por los
 * generados desde el OpenAPI.
 */

import { leerProblema, type Problema } from '../../shared/api/problema';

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

const ERROR_DE_RED: Problema = {
  status: 0,
  titulo: 'Error',
  detalle: null,
  errores: [],
  reintentarEn: null,
  incidencia: null,
};

export async function importarCartera(fichero: File): Promise<ResultadoImportacion> {
  const cuerpo = new FormData();
  cuerpo.append(CAMPO_FICHERO, fichero);
  let respuesta: Response;
  try {
    respuesta = await fetch(RUTA_IMPORTACION, { method: 'POST', body: cuerpo });
  } catch {
    return { tipo: 'rechazada', problema: ERROR_DE_RED };
  }
  if (respuesta.status !== 201) {
    return { tipo: 'rechazada', problema: await leerProblema(respuesta) };
  }
  const datos = (await respuesta.json()) as Record<string, number>;
  return {
    tipo: 'importada',
    recuentos: {
      posiciones: datos.posiciones_importadas ?? 0,
      abiertas: datos.abiertas ?? 0,
      cerradas: datos.cerradas ?? 0,
    },
  };
}
