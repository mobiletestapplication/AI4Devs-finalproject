const CURVA = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Valor de una curva base 100 con dos decimales y coma: `121` → `121,00`. */
export function numeroDeCurva(valor: number): string {
  return CURVA.format(valor);
}
