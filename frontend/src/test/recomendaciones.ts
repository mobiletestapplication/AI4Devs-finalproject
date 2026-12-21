import type { Operacion, Recomendaciones } from '../features/recomendaciones/api';

/** Una compra de `AAPL` con los números de la spec: 25 acciones, 2.500 USD, 25 % de la cartera. */
export function operacion(parcial: Partial<Operacion> = {}): Operacion {
  return {
    ticker: 'AAPL',
    tipo: 'Comprar',
    intensidad: 26.67,
    precio_referencia: 100,
    motivo: 'RSI(14) = 22, por debajo de 30',
    fecha_sesion: '2025-03-20',
    antiguedad_sesiones: 4,
    nueva: true,
    cantidad: null,
    stop_loss: 96,
    objetivo: 106,
    cantidad_sugerida: 25,
    capital_necesario: 2500,
    peso_cartera: 0.25,
    motivo_cantidad: null,
    aviso_wash_sale: null,
    aviso_fiscal: null,
    ...parcial,
  };
}

export function venta(parcial: Partial<Operacion> = {}): Operacion {
  return operacion({
    ticker: 'MSFT',
    tipo: 'Vender',
    intensidad: 60,
    precio_referencia: 400,
    motivo: 'RSI(14) = 78, por encima de 70',
    antiguedad_sesiones: 30,
    nueva: false,
    cantidad: 15,
    stop_loss: null,
    objetivo: null,
    cantidad_sugerida: null,
    capital_necesario: null,
    peso_cartera: null,
    ...parcial,
  });
}

export function recomendaciones(
  operaciones: Operacion[] = [operacion(), venta()],
  parcial: Partial<Recomendaciones> = {},
): Recomendaciones {
  return {
    estrategia: 'rsi',
    parametros: { periodo: 14, sobreventa: 30, sobrecompra: 70 },
    riesgo: 1,
    antiguedad_max: null,
    fecha_sesion: '2025-03-20',
    operaciones,
    ...parcial,
  };
}
