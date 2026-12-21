/**
 * Consulta de la feature Recomendaciones con TanStack Query (design R9).
 *
 * Cuelga de `['cartera']`: una importación correcta la invalida y el panel se recalcula. La
 * clave lleva la estrategia, sus parámetros, el riesgo y el filtro, así que cambiar cualquiera
 * de ellos pide de nuevo las operaciones.
 */

import { keepPreviousData, useQuery } from '@tanstack/react-query';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { reintentarSoloFallosDeRed } from '../../shared/api/reintentos';
import { obtenerRecomendaciones, type Peticion } from './api';

export function useRecomendaciones(peticion: Peticion) {
  const { estrategia, parametros, riesgo, soloRecientes } = peticion;
  return useQuery({
    queryKey: [...CLAVE_CARTERA, 'recomendaciones', estrategia, parametros, riesgo, soloRecientes],
    queryFn: () => obtenerRecomendaciones(peticion),
    retry: reintentarSoloFallosDeRed,
    // Al cambiar el riesgo o el filtro se sigue viendo la lista anterior, atenuada, hasta tener la nueva.
    placeholderData: keepPreviousData,
  });
}
