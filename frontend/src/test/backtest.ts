import type { Backtest, Metricas } from '../features/backtesting/api';

export function metricas(parcial: Partial<Metricas> = {}): Metricas {
  return {
    twr_acumulada: 0.1,
    twr_anualizada: null,
    max_drawdown: -0.12,
    posiciones_cerradas: 2,
    pct_ganadoras: 0.5,
    ganancia_media: 100,
    perdida_media: -50,
    factor_beneficio: 1.5,
    duracion_media_dias: 20,
    volatilidad_anualizada: 0.2,
    sharpe: 0.6,
    calmar: null,
    exposicion: 0.8,
    compras: 3,
    ventas: 2,
    operaciones: 5,
    motivos: { twr_anualizada: 'periodo inferior a un año', calmar: 'sin drawdown' },
    ...parcial,
  };
}

const curva = (a: number, b: number) => [
  { fecha: '2025-03-03', valor: a },
  { fecha: '2025-03-04', valor: b },
];

/** Cartera real, rsi (seleccionada), cruce de medias, buy-hold y SPY; TWR de mayor a menor: rsi, buy-hold, cruce, real, SPY. */
export function backtest(): Backtest {
  return {
    cartera_real: { metricas: metricas({ twr_acumulada: 0.1, sharpe: 0.6 }), curva: curva(101, 110) },
    estrategias: [
      {
        id: 'rsi',
        seleccionada: true,
        parametros: { periodo: 14 },
        metricas: metricas({ twr_acumulada: 0.18, sharpe: 0.9, max_drawdown: -0.3 }),
        curva: curva(102, 118),
        operaciones: [
          { ticker: 'AAPL', fecha_entrada: '2025-03-03', precio_entrada: 100, fecha_salida: '2025-03-04', precio_salida: 110, resultado: 10 },
          { ticker: 'NVDA', fecha_entrada: '2025-03-04', precio_entrada: 50, fecha_salida: null, precio_salida: null, resultado: -5 },
        ],
      },
      {
        id: 'cruce-medias',
        seleccionada: false,
        parametros: {},
        metricas: metricas({ twr_acumulada: 0.12, sharpe: 0.75, max_drawdown: -0.2 }),
        curva: curva(100, 112),
        operaciones: [
          { ticker: 'MSFT', fecha_entrada: '2025-03-03', precio_entrada: 200, fecha_salida: null, precio_salida: null, resultado: 7 },
        ],
      },
    ],
    lineas_base: [
      {
        id: 'buy-hold',
        tipo: 'linea_base',
        disponible: true,
        motivo: null,
        metricas: metricas({ twr_acumulada: 0.15, sharpe: 0.5, pct_ganadoras: null, factor_beneficio: null, motivos: { pct_ganadoras: 'sin posiciones cerradas', factor_beneficio: 'sin posiciones cerradas' } }),
        curva: curva(100, 115),
      },
      {
        id: 'SPY',
        tipo: 'linea_base',
        disponible: true,
        motivo: null,
        metricas: metricas({ twr_acumulada: 0.08, sharpe: 0.4 }),
        curva: curva(100, 108),
      },
    ],
    comparativa: ['rsi', 'buy-hold', 'cruce-medias', 'real', 'SPY'],
    orden_aplicado: 'twr',
    aviso_sesgo: {
      mensaje:
        'Las estrategias se simulan sobre los tickers que ya elegiste; ese conocimiento a posteriori puede favorecer sus resultados',
      tickers: [{ ticker: 'NVDA', inicio_simulacion: '2024-01-10', primera_compra: '2024-06-03' }],
    },
    mejoras: ['rsi rindió 8,00 puntos más que tu cartera: considera seguir su señal'],
  };
}
