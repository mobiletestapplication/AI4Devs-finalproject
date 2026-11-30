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
