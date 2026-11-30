import type { Criterio } from './api';
import type { Fila } from './filas';

export const CRITERIOS: { id: Criterio; etiqueta: string }[] = [
  { id: 'twr', etiqueta: 'TWR' },
  { id: 'sharpe', etiqueta: 'Sharpe' },
  { id: 'calmar', etiqueta: 'Calmar' },
  { id: 'drawdown', etiqueta: 'Máximo drawdown' },
];

function valor(fila: Fila, criterio: Criterio, acumulada: boolean): number | null {
  const m = fila.metricas;
  if (m === null) return null;
  if (criterio === 'sharpe') return m.sharpe;
  if (criterio === 'calmar') return m.calmar;
  if (criterio === 'drawdown') return m.max_drawdown;
  return acumulada || m.twr_anualizada === null ? m.twr_acumulada : m.twr_anualizada;
}

/**
 * Ordena como el backend (be-05, `comparativa.ordenar`): TWR anualizada o acumulada si el
 * periodo es inferior a un año; Sharpe y Calmar de mayor a menor; drawdown del menos al más
 * negativo. Sin valor, al final; los empates conservan el orden; si ninguna fila tiene valor,
 * usa TWR y lo indica en `aplicado`. Se hace aquí para no gastar el límite de 10 POST/min.
 */
export function ordenar(filas: Fila[], criterio: Criterio): { filas: Fila[]; aplicado: Criterio } {
  const acumulada = filas.some((f) => f.metricas !== null && f.metricas.twr_anualizada === null);
  let aplicado = criterio;
  if (filas.every((f) => valor(f, criterio, acumulada) === null)) aplicado = 'twr';
  const ordenadas = filas
    .map((fila, indice) => ({ fila, indice, v: valor(fila, aplicado, acumulada) }))
    .sort((a, b) => {
      if ((a.v === null) !== (b.v === null)) return a.v === null ? 1 : -1;
      if (a.v !== null && b.v !== null && a.v !== b.v) return b.v - a.v;
      return a.indice - b.indice;
    })
    .map((x) => x.fila);
  return { filas: ordenadas, aplicado };
}
