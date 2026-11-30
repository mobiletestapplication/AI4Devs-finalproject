/**
 * Formato de la vista Rentabilidad con coma decimal, como escribe la spec ("SPY: 10,00 %",
 * "+11,00 pp"). El signo negativo es el menos de Unicode (U+2212), como en la Watchlist.
 */

import { type Tendencia, tendencia } from '../../shared/ui/formato';

const MENOS = '−';
// `always`: en es-ES un número de cuatro cifras no lleva punto de millares por defecto (1000),
// y las specs escriben 1.000.
const DOS_DECIMALES = new Intl.NumberFormat('es-ES', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  useGrouping: 'always',
});

function enPorcentaje(proporcion: number): number {
  return Math.round(proporcion * 10000) / 100;
}

function conSigno(valor: number, forzarMas: boolean): string {
  const texto = DOS_DECIMALES.format(Math.abs(valor));
  if (valor < 0) return `${MENOS}${texto}`;
  return forzarMas && valor > 0 ? `+${texto}` : texto;
}

/** Proporción a porcentaje con dos decimales: `0.21` → `21,00 %`; `-0.05` → `−5,00 %`. */
export function porcentaje(proporcion: number): string {
  return `${conSigno(enPorcentaje(proporcion), false)} %`;
}

/** Diferencia de TWR en puntos porcentuales con signo: `0.11` → `+11,00 pp`. */
export function puntos(diferencia: number): string {
  return `${conSigno(enPorcentaje(diferencia), true)} pp`;
}

/** Tendencia de un importe o porcentaje ya en las unidades que se muestran. */
export function tendenciaDeValor(valor: number): Tendencia {
  return tendencia(Math.round(valor * 100) / 100);
}

export function tendenciaDeProporcion(proporcion: number): Tendencia {
  return tendencia(enPorcentaje(proporcion));
}

/** Importe en USD con coma decimal y punto de millares: `1234.5` → `1.234,50 USD`. */
export function usd(valor: number): string {
  return `${DOS_DECIMALES.format(valor)} USD`;
}

/** Importe en USD con signo explícito: `100` → `+100,00 USD`; `-100` → `−100,00 USD`. */
export function usdConSigno(valor: number): string {
  return `${conSigno(Math.round(valor * 100) / 100, true)} USD`;
}

/** Un porcentaje que ya viene en tantos por cien con signo: `3.33` → `+3,33 %`. */
export function porcentajeConSigno(valor: number): string {
  return `${conSigno(Math.round(valor * 100) / 100, true)} %`;
}
