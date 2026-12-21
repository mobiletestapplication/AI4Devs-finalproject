/** Llamadas de la feature Estrategias (design F3 de fe-03-estrategias), con los tipos generados. */

import { ErrorApi, type Esquemas, pedir } from '../../shared/api/cliente';

export type EstrategiaCatalogo = Esquemas['EstrategiaCatalogoRespuesta'];
export type ParametroCatalogo = Esquemas['ParametroRespuesta'];
export type Senales = Esquemas['SenalesRespuesta'];
export type SenalActual = Esquemas['SenalRespuesta'];
export type Historico = Esquemas['HistoricoRespuesta'];
export type PuntoHistorico = Esquemas['PuntoSenalRespuesta'];

export const RUTA_ESTRATEGIAS = '/api/estrategias';

export type Parametros = Readonly<Record<string, number>>;

function consulta(parametros: Parametros): string {
  const texto = new URLSearchParams(
    Object.entries(parametros).map(([nombre, valor]) => [nombre, String(valor)]),
  ).toString();
  return texto === '' ? '' : `?${texto}`;
}

async function leer<T>(ruta: string): Promise<T> {
  const resultado = await pedir<T>(ruta);
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}

export function obtenerEstrategias(): Promise<EstrategiaCatalogo[]> {
  return leer<EstrategiaCatalogo[]>(RUTA_ESTRATEGIAS);
}

export function obtenerSenales(id: string, parametros: Parametros): Promise<Senales> {
  return leer<Senales>(`${RUTA_ESTRATEGIAS}/${encodeURIComponent(id)}/senales${consulta(parametros)}`);
}

export function obtenerHistorico(
  id: string,
  ticker: string,
  parametros: Parametros,
): Promise<Historico> {
  const ruta = `${RUTA_ESTRATEGIAS}/${encodeURIComponent(id)}/senales/${encodeURIComponent(ticker)}/historico`;
  return leer<Historico>(`${ruta}${consulta(parametros)}`);
}
