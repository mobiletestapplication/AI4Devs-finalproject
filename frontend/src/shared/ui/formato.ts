/** Formato de USD y porcentajes de las tablas de posiciones (design W6 de fe-01-watchlist). */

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
