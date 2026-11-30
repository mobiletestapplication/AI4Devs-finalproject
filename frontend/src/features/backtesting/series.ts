import { COLORES } from '../../shared/ui/colores';
import type { Fila } from './filas';

export interface Serie {
  id: string;
  etiqueta: string;
  color: string;
  ancho: number;
  /** Las líneas base van discontinuas (spec "Líneas base diferenciadas"). */
  trazo?: string;
}

/** Estilo de cada curva: color, grosor y trazo, para no distinguirlas solo por el color. */
export function seriesDe(filas: Fila[]): Serie[] {
  const estrategias = [COLORES.serieEstrategia, COLORES.serieEstrategia2];
  let n = 0;
  return filas
    .filter((f) => f.curva !== null)
    .map((f) => {
      if (f.tipo === 'real') return { id: f.id, etiqueta: f.etiqueta, color: COLORES.tinta, ancho: 3 };
      if (f.tipo === 'estrategia')
        return { id: f.id, etiqueta: f.etiqueta, color: estrategias[n++ % estrategias.length] ?? COLORES.tinta, ancho: 2 };
      return {
        id: f.id,
        etiqueta: f.etiqueta,
        color: f.id === 'buy-hold' ? COLORES.tintaSuave : COLORES.serieIndice,
        ancho: 2,
        trazo: f.id === 'buy-hold' ? '6 4' : '2 4',
      };
    });
}

export type FilaDeGrafico = { fecha: string } & Record<string, number | string>;

/** Une todas las curvas por fecha para dibujarlas en un mismo gráfico. */
export function unirCurvas(filas: Fila[]): FilaDeGrafico[] {
  const porFecha = new Map<string, FilaDeGrafico>();
  for (const f of filas) {
    for (const p of f.curva ?? []) {
      const fila = porFecha.get(p.fecha) ?? { fecha: p.fecha };
      fila[f.id] = p.valor;
      porFecha.set(p.fecha, fila);
    }
  }
  return [...porFecha.values()].sort((a, b) => a.fecha.localeCompare(b.fecha));
}
