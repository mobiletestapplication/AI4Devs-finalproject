/**
 * Catálogo de estrategias, compartido por las vistas que nombran la estrategia elegida
 * (Estrategias y Backtesting). Una feature no importa otra, así que vive en `shared/`.
 */

import { useQuery } from '@tanstack/react-query';

import { ErrorApi, type Esquemas, pedir } from '../api/cliente';

export type EstrategiaCatalogo = Esquemas['EstrategiaCatalogoRespuesta'];

export const RUTA_ESTRATEGIAS = '/api/estrategias';
export const CLAVE_CATALOGO = ['estrategias'] as const;

export async function obtenerEstrategias(): Promise<EstrategiaCatalogo[]> {
  const resultado = await pedir<EstrategiaCatalogo[]>(RUTA_ESTRATEGIAS);
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}

/** El catálogo no depende de la cartera: no se invalida al importar. */
export function useEstrategias() {
  return useQuery({ queryKey: CLAVE_CATALOGO, queryFn: obtenerEstrategias, staleTime: Infinity });
}
