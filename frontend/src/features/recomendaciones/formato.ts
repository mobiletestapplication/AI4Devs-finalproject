/** Formato de la vista Recomendaciones; los importes y porcentajes salen de `shared/ui`. */

import { RIESGO_MAXIMO, RIESGO_MINIMO } from './api';

const NUMERO = new Intl.NumberFormat('es-ES', { maximumFractionDigits: 2, useGrouping: 'always' });
// Sin decimales si el importe es redondo, como en la spec ("2.500 USD"); con céntimos, siempre dos.
const IMPORTE_REDONDO = new Intl.NumberFormat('es-ES', {
  maximumFractionDigits: 0,
  useGrouping: 'always',
});
const IMPORTE_CON_CENTIMOS = new Intl.NumberFormat('es-ES', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  useGrouping: 'always',
});

/** `22` → `22`; `61.5` → `61,5`. */
export function numero(valor: number): string {
  return NUMERO.format(valor);
}

/** `2500` → `2.500 USD`; `725.2` → `725,20 USD`; `1065.25` → `1.065,25 USD`. */
export function importe(valor: number): string {
  const redondo = Math.round(valor * 100) % 100 === 0;
  return `${(redondo ? IMPORTE_REDONDO : IMPORTE_CON_CENTIMOS).format(valor)} USD`;
}

/** `1` → `1 acción`; `25` → `25 acciones`; `2.5` → `2,5 acciones`. */
export function acciones(n: number): string {
  return `${NUMERO.format(n)} ${n === 1 ? 'acción' : 'acciones'}`;
}

/** El riesgo escrito por la persona (con coma o punto), o `null` si no es válido o no está en 0,1-5. */
export function leerRiesgo(texto: string): number | null {
  const limpio = texto.trim().replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(limpio)) return null;
  const valor = Number(limpio);
  return valor >= RIESGO_MINIMO && valor <= RIESGO_MAXIMO ? valor : null;
}
