/**
 * Consultas de la cartera con TanStack Query (design W4 de fe-01-watchlist).
 *
 * Todo lo que depende de la cartera cuelga de `['cartera']`: una importación correcta lo
 * invalida entero, incluidas las consultas de rentabilidad, señales y recomendaciones de
 * tickets posteriores. Un rechazo no invalida nada: la pantalla sigue con la cartera anterior.
 */

import { useMutation, useQueryClient } from '@tanstack/react-query';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { CLAVE_POSICIONES } from '../../shared/api/posiciones';
import { importarCartera } from './api';

export { CLAVE_CARTERA, CLAVE_POSICIONES };
export { usePosiciones } from '../../shared/api/posiciones';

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
