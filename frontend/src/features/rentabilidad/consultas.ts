import { useQuery } from '@tanstack/react-query';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { reintentarSoloFallosDeRed } from '../../shared/api/reintentos';
import { obtenerTwr } from './api';

export const CLAVE_TWR = [...CLAVE_CARTERA, 'rentabilidad', 'twr'] as const;

/** La TWR cuelga de `['cartera']`: una importación correcta la invalida y se recalcula. */
export function useTwr() {
  return useQuery({ queryKey: CLAVE_TWR, queryFn: obtenerTwr, retry: reintentarSoloFallosDeRed });
}
