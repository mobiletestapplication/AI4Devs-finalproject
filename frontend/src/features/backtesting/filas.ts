import type { Backtest, Metricas, Operacion, PuntoCurva } from './api';

export interface Fila {
  id: string;
  etiqueta: string;
  tipo: 'real' | 'estrategia' | 'linea_base';
  seleccionada: boolean;
  /** `null` en una línea base sin datos (p. ej. sin precios del índice). */
  metricas: Metricas | null;
  motivo: string | null;
  curva: PuntoCurva[] | null;
  operaciones: Operacion[] | null;
}

const NOMBRES: Record<string, string> = {
  rsi: 'RSI de Wilder',
  'cruce-medias': 'Cruce de medias',
  'buy-hold': 'Comprar y mantener',
};

export function etiquetaDe(id: string, tipo: Fila['tipo']): string {
  if (tipo === 'real') return 'Cartera real';
  if (NOMBRES[id]) return NOMBRES[id];
  return tipo === 'linea_base' ? `Índice ${id}` : id;
}

/** Filas en el orden de la API: real, estrategias y líneas base; los empates lo conservan. */
export function filasDe(r: Backtest): Fila[] {
  return [
    {
      id: 'real',
      etiqueta: etiquetaDe('real', 'real'),
      tipo: 'real',
      seleccionada: false,
      metricas: r.cartera_real.metricas,
      motivo: null,
      curva: r.cartera_real.curva,
      operaciones: null,
    },
    ...r.estrategias.map((e) => ({
      id: e.id,
      etiqueta: etiquetaDe(e.id, 'estrategia'),
      tipo: 'estrategia' as const,
      seleccionada: e.seleccionada,
      metricas: e.metricas,
      motivo: null,
      curva: e.curva,
      operaciones: e.operaciones,
    })),
    ...r.lineas_base.map((l) => ({
      id: l.id,
      etiqueta: etiquetaDe(l.id, 'linea_base'),
      tipo: 'linea_base' as const,
      seleccionada: false,
      metricas: l.disponible ? l.metricas : null,
      motivo: l.motivo,
      curva: l.disponible ? l.curva : null,
      operaciones: null,
    })),
  ];
}
