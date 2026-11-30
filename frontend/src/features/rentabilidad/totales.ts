import type { Posicion } from '../../shared/api/posiciones';

/**
 * Total de la tabla de rendimiento (design F4 de fe-03-estrategias).
 *
 * Suma los importes en **céntimos enteros** para que no se acumule error de `float`, y calcula
 * el porcentaje como Σ rendimiento USD ÷ Σ coste de compra de las **mismas** posiciones, las
 * que tienen precio de referencia. Las demás se cuentan aparte.
 */
export interface Totales {
  rendimientoUsd: number;
  coste: number;
  /** Rendimiento % del conjunto; `null` si ninguna posición tiene precio o el coste es 0. */
  rendimientoPct: number | null;
  incluidas: number;
  sinPrecio: number;
}

const centimos = (usd: number) => Math.round(usd * 100);

/** Coste de compra de una posición en USD, redondeado al céntimo. */
export function coste(posicion: Posicion): number {
  return centimos(posicion.cantidad * posicion.precio_compra) / 100;
}

export function totalizar(posiciones: readonly Posicion[]): Totales {
  let rendimiento = 0;
  let costeTotal = 0;
  let incluidas = 0;
  let sinPrecio = 0;
  for (const p of posiciones) {
    if (p.rendimiento_usd === null) {
      sinPrecio += 1;
      continue;
    }
    rendimiento += centimos(p.rendimiento_usd);
    costeTotal += centimos(p.cantidad * p.precio_compra);
    incluidas += 1;
  }
  return {
    rendimientoUsd: rendimiento / 100,
    coste: costeTotal / 100,
    rendimientoPct: costeTotal > 0 ? (rendimiento / costeTotal) * 100 : null,
    incluidas,
    sinPrecio,
  };
}
