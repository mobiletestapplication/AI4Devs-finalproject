/**
 * Tendencia y cantidad de las tablas de posiciones (design W6 de fe-01-watchlist). Los
 * importes y porcentajes, con el formato numérico español, viven en `formatoEs.ts`.
 */

const formatoCantidad = new Intl.NumberFormat('es-ES', {
  maximumFractionDigits: 6,
  useGrouping: 'always',
});

export type Tendencia = 'positivo' | 'negativo' | 'neutro';

export function tendencia(n: number): Tendencia {
  if (n > 0) return 'positivo';
  if (n < 0) return 'negativo';
  return 'neutro';
}

/** Cantidad de acciones con hasta 6 decimales: `2.5` → `2,5`. */
export function cantidad(n: number): string {
  return formatoCantidad.format(n);
}
