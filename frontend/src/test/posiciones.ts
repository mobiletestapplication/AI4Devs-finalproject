import type { Posicion } from '../features/cartera/api';

/** Posición abierta con precio; cada test sobrescribe lo que le interesa. */
export function posicion(parcial: Partial<Posicion> = {}): Posicion {
  return {
    ticker: 'AAPL',
    estado: 'abierta',
    cantidad: 10,
    fecha_compra: '2024-01-02',
    precio_compra: 100,
    fecha_venta: null,
    precio_venta: null,
    precio_referencia: 120,
    fecha_referencia: '2025-03-07',
    dias_tenencia: 430,
    rendimiento_usd: 200,
    rendimiento_pct: 20,
    plusvalia: 'Long-Term',
    motivo: null,
    ...parcial,
  };
}

/** Posición con coste (cantidad × precio de compra) y rendimiento conocidos. */
export function posicionConRendimiento(
  ticker: string,
  coste: number,
  rendimientoUsd: number | null,
  parcial: Partial<Posicion> = {},
) {
  return posicion({
    ticker,
    cantidad: 10,
    precio_compra: coste / 10,
    rendimiento_usd: rendimientoUsd,
    rendimiento_pct: rendimientoUsd === null ? null : Math.round((rendimientoUsd / coste) * 10000) / 100,
    precio_referencia: rendimientoUsd === null ? null : coste / 10 + rendimientoUsd / 10,
    motivo: rendimientoUsd === null ? 'precio no disponible: el proveedor no tiene cotizaciones del ticker' : null,
    ...parcial,
  });
}
