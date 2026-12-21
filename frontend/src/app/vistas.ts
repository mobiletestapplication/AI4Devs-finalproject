/** Las vistas del dashboard y su dirección en el hash (design F1 de fe-03-estrategias). */

export const VISTAS = [
  { id: 'cartera', etiqueta: 'Cartera' },
  { id: 'rentabilidad', etiqueta: 'Rentabilidad' },
  { id: 'estrategias', etiqueta: 'Estrategias' },
  { id: 'backtesting', etiqueta: 'Backtesting' },
  { id: 'recomendaciones', etiqueta: 'Recomendaciones' },
] as const;

export type Vista = (typeof VISTAS)[number]['id'];

export const VISTA_POR_DEFECTO: Vista = 'cartera';

/** `#/estrategias` → `estrategias`; cualquier otro valor cae en la vista por defecto. */
export function vistaDeHash(hash: string): Vista {
  const nombre = hash.replace(/^#\/?/, '');
  return VISTAS.find((v) => v.id === nombre)?.id ?? VISTA_POR_DEFECTO;
}

export function hashDeVista(vista: Vista): string {
  return `#/${vista}`;
}

/** Identificadores de accesibilidad que enlazan cada pestaña con el panel de la vista. */
export const ID_PANEL = 'panel-vista';
export const idPestana = (vista: Vista) => `pestana-${vista}`;
