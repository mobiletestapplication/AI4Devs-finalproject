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

// --- Watchlist (design W6 de fe-01-watchlist) ----------------------------------------------
// Los importes llegan ya calculados por el backend; aquí solo se formatean, sin aritmética.

const formatoUsd = new Intl.NumberFormat('en-US', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});
const formatoCantidad = new Intl.NumberFormat('en-US', { maximumFractionDigits: 6 });
const MENOS = '−';

export type Tendencia = 'positivo' | 'negativo' | 'neutro';

export function tendencia(n: number): Tendencia {
  if (n > 0) return 'positivo';
  if (n < 0) return 'negativo';
  return 'neutro';
}

function signo(n: number): string {
  if (n > 0) return '+';
  if (n < 0) return MENOS;
  return '';
}

/** Precio en USD sin signo: `1234.5` → `$1,234.50`. */
export function usd(n: number): string {
  return `$${formatoUsd.format(n)}`;
}

/** Importe en USD con signo explícito: `-100` → `−$100.00`; el cero va sin signo. */
export function usdConSigno(n: number): string {
  return `${signo(n)}$${formatoUsd.format(Math.abs(n))}`;
}

/** Porcentaje con signo explícito: `20` → `+20.00 %`. */
export function porcentajeConSigno(n: number): string {
  return `${signo(n)}${formatoUsd.format(Math.abs(n))} %`;
}

/** Cantidad de acciones con hasta 6 decimales: `2.5` → `2.5`. */
export function cantidad(n: number): string {
  return formatoCantidad.format(n);
}
