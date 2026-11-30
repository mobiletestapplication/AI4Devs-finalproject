/** Llamada de la feature Rentabilidad (design F5 de fe-03-estrategias), con los tipos generados. */

import { ErrorApi, type Esquemas, pedir } from '../../shared/api/cliente';

export type Twr = Esquemas['TwrRespuesta'];
export type PeriodoTwr = Esquemas['PeriodoRespuesta'];
export type PuntoCurva = Esquemas['PuntoCurvaTwrRespuesta'];
export type IndiceTwr = Esquemas['IndiceRespuesta'];

export const RUTA_TWR = '/api/cartera/rentabilidad/twr';

/** TWR de la cartera y del índice de referencia. Lanza `ErrorApi` (409 sin cartera). */
export async function obtenerTwr(): Promise<Twr> {
  const resultado = await pedir<Twr>(RUTA_TWR);
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}
