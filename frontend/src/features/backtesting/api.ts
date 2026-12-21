/** Llamada de la feature Backtesting (design G6 de fe-04-backtesting), con los tipos generados. */

import { ErrorApi, type Esquemas, pedir } from '../../shared/api/cliente';

export type Backtest = Esquemas['BacktestRespuesta'];
export type Metricas = Esquemas['MetricasRespuesta'];
export type PuntoCurva = Esquemas['PuntoCurvaRespuesta'];
export type Operacion = Esquemas['OperacionRespuesta'];
export type Criterio = Backtest['orden_aplicado'];

export const RUTA_BACKTESTS = '/api/backtests';

export interface Peticion {
  estrategia: string;
  parametros: Readonly<Record<string, number>>;
  orden: Criterio;
}

/** Ejecuta el backtest. Lanza `ErrorApi` (409, 422, 429, 503…). Sin parámetros, usa los de la API. */
export async function ejecutarBacktest(peticion: Peticion): Promise<Backtest> {
  const cuerpo: Record<string, unknown> = { estrategia: peticion.estrategia, orden: peticion.orden };
  if (Object.keys(peticion.parametros).length > 0) cuerpo.parametros = peticion.parametros;
  const resultado = await pedir<Backtest>(RUTA_BACKTESTS, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(cuerpo),
  });
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}
