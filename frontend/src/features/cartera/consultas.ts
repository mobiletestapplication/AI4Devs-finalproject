/**
 * Consultas de la cartera con TanStack Query (design W4 de fe-01-watchlist).
 *
 * Todo lo que depende de la cartera cuelga de `['cartera']`: una importación correcta lo
 * invalida entero, incluidas las consultas de rentabilidad, señales y recomendaciones de
 * tickets posteriores. Un rechazo no invalida nada: la pantalla sigue con la cartera anterior.
 */

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { importarCartera, obtenerPosiciones } from './api';

export const CLAVE_CARTERA = ['cartera'] as const;
export const CLAVE_POSICIONES = [...CLAVE_CARTERA, 'posiciones'] as const;

export function usePosiciones() {
  return useQuery({ queryKey: CLAVE_POSICIONES, queryFn: obtenerPosiciones, retry: 1 });
}

export function useImportar() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: importarCartera,
    retry: false,
    onSuccess: async (resultado) => {
      if (resultado.tipo === 'importada') {
        await cliente.invalidateQueries({ queryKey: CLAVE_CARTERA });
      }
    },
  });
}
