import type { PuntoCurva } from './api';

export interface FilaDeCurva {
  fecha: string;
  cartera: number;
  indice?: number;
}

/** Une las dos curvas por fecha para dibujarlas en un mismo gráfico. */
export function unirCurvas(cartera: PuntoCurva[], indice: PuntoCurva[] | null): FilaDeCurva[] {
  const delIndice = new Map((indice ?? []).map((p) => [p.fecha, p.valor]));
  return cartera.map((p) => {
    const valor = delIndice.get(p.fecha);
    return valor === undefined ? { fecha: p.fecha, cartera: p.valor } : { fecha: p.fecha, cartera: p.valor, indice: valor };
  });
}
