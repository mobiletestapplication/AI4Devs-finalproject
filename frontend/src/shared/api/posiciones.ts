/**
 * Posiciones de la cartera vigente con su rendimiento (GET /api/cartera/posiciones, BE-07).
 *
 * Viven en `shared/api` porque las usan la Watchlist (Cartera) y la tabla de rendimiento
 * (Rentabilidad), y una feature no importa otra.
 */

import { useQuery } from '@tanstack/react-query';

import { CLAVE_CARTERA } from './claves';
import { ErrorApi, type Esquemas, pedir } from './cliente';

export type Posicion = Esquemas['PosicionRespuesta'];

export const RUTA_POSICIONES = '/api/cartera/posiciones';
export const CLAVE_POSICIONES = [...CLAVE_CARTERA, 'posiciones'] as const;

/** Posiciones de la cartera vigente; lista vacía si no hay cartera. Lanza `ErrorApi`. */
export async function obtenerPosiciones(): Promise<Posicion[]> {
  const resultado = await pedir<Posicion[]>(RUTA_POSICIONES);
  if (!resultado.ok) throw new ErrorApi(resultado.problema);
  return resultado.datos;
}

export function usePosiciones() {
  return useQuery({ queryKey: CLAVE_POSICIONES, queryFn: obtenerPosiciones, retry: 1 });
}
