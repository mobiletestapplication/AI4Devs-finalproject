import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useSyncExternalStore } from 'react';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { type Backtest, ejecutarBacktest, type Peticion } from './api';

/** Cuelga de `['cartera']`: importar otra cartera lo invalida (design G1 de fe-04-backtesting). */
export const CLAVE_BACKTEST = [...CLAVE_CARTERA, 'backtest'] as const;

/**
 * Último resultado del backtest, sin pedirlo: solo lo guarda la mutación. `staleTime` y
 * `gcTime` infinitos hacen que sobreviva al cambio de pestaña. Una consulta deshabilitada nunca
 * es `isStale` para TanStack Query, así que `obsoleto` lee `isInvalidated` de la caché: lo
 * activa una importación que invalida `['cartera']`, y `setQueryData` lo apaga.
 */
export function useResultadoBacktest() {
  const cliente = useQueryClient();
  const obsoleto = useSyncExternalStore(
    (avisar) => cliente.getQueryCache().subscribe(avisar),
    () => cliente.getQueryState(CLAVE_BACKTEST)?.isInvalidated ?? false,
  );
  const consulta = useQuery<Backtest>({
    queryKey: CLAVE_BACKTEST,
    queryFn: () => Promise.reject(new Error('El backtest solo se ejecuta desde el botón')),
    enabled: false,
    staleTime: Infinity,
    gcTime: Infinity,
  });
  return { data: consulta.data, obsoleto };
}

export function useEjecutarBacktest() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (peticion: Peticion) => ejecutarBacktest(peticion),
    onSuccess: (resultado) => cliente.setQueryData(CLAVE_BACKTEST, resultado),
  });
}
