/** Llamada de la feature Recomendaciones (design R9 de be-06-fe-05-recomendaciones). */

import { ErrorApi, type Esquemas, pedir } from '../../shared/api/cliente';

export type Recomendaciones = Esquemas['RecomendacionesRespuesta'];
export type Operacion = Esquemas['OperacionRecomendadaRespuesta'];

export const RUTA_RECOMENDACIONES = '/api/recomendaciones';

/** Rango del riesgo por operación (% de la cartera), el mismo que valida la API. */
export const RIESGO_MINIMO = 0.1;
export const RIESGO_MAXIMO = 5;
export const RIESGO_DEFECTO = 1;
/** Antigüedad máxima, en sesiones, del filtro "Solo señales recientes". */
export const ANTIGUEDAD_RECIENTE = 5;

export interface Peticion {
  estrategia: string;
  parametros: Readonly<Record<string, number>>;
  riesgo: number;
  soloRecientes: boolean;
}

function consulta(peticion: Peticion): string {
  const pares: [string, string][] = [
    ['estrategia', peticion.estrategia],
    ...Object.entries(peticion.parametros).map(([nombre, valor]): [string, string] => [
      nombre,
      String(valor),
    ]),
    ['riesgo', String(peticion.riesgo)],
  ];
  if (peticion.soloRecientes) pares.push(['antiguedad_max', String(ANTIGUEDAD_RECIENTE)]);
  return new URLSearchParams(pares).toString();
}

/** Lanza `ErrorApi` (409, 503, 400…). */
export async function obtenerRecomendaciones(peticion: Peticion): Promise<Recomendaciones> {
  const resultado = await pedir<Recomendaciones>(`${RUTA_RECOMENDACIONES}?${consulta(peticion)}`);
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}
