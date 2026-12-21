/**
 * Consultas de la feature Estrategias con TanStack Query (design F3 de fe-03-estrategias).
 *
 * El catálogo no depende de la cartera. Las señales y el histórico cuelgan de `['cartera']`,
 * así que una importación correcta los invalida y la vista se recalcula sin recargar.
 */

import { useQuery } from '@tanstack/react-query';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { reintentarSoloFallosDeRed } from '../../shared/api/reintentos';
import { CLAVE_CATALOGO, useEstrategias } from '../../shared/estrategia/catalogo';
import { obtenerHistorico, obtenerSenales, type Parametros } from './api';

export { CLAVE_CATALOGO, useEstrategias };

export function useSenales(id: string, parametros: Parametros) {
  return useQuery({
    queryKey: [...CLAVE_CARTERA, 'senales', id, parametros],
    queryFn: () => obtenerSenales(id, parametros),
    retry: reintentarSoloFallosDeRed,
  });
}

export function useHistorico(id: string, ticker: string | null, parametros: Parametros) {
  return useQuery({
    queryKey: [...CLAVE_CARTERA, 'historico', id, ticker, parametros],
    queryFn: () => obtenerHistorico(id, ticker ?? '', parametros),
    enabled: ticker !== null,
    retry: reintentarSoloFallosDeRed,
  });
}
