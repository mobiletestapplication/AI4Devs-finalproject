const formatoEntero = new Intl.NumberFormat('es-ES');
const formatoDecimal = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 1 });

/** Tamaño de un fichero en KB o MB con el formato numérico español. */
export function tamanoLegible(bytes: number): string {
  if (bytes < 1024 * 1024) {
    return `${formatoEntero.format(Math.max(1, Math.round(bytes / 1024)))} KB`;
  }
  return `${formatoDecimal.format(bytes / (1024 * 1024))} MB`;
}

/** Entero con el formato español (1.000) y la palabra en singular o plural. */
export function plural(n: number, singular: string, varias: string): string {
  return `${formatoEntero.format(n)} ${n === 1 ? singular : varias}`;
}

export function entero(n: number): string {
  return formatoEntero.format(n);
}

// Formato de USD y % de la Watchlist (español, como la tabla de Rentabilidad) (fe-03-estrategias).
export { cantidad, type Tendencia, tendencia } from '../../shared/ui/formato';
export { porcentajeConSigno, usd, usdConSigno } from '../../shared/ui/formatoEs';
