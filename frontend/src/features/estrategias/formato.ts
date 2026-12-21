const NUMERO = new Intl.NumberFormat('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** Número con dos decimales y coma: `22` → `22,00`. */
export function numero(n: number): string {
  return NUMERO.format(n);
}

const NOMBRES_DE_VALOR: Record<string, string> = {
  rsi: 'RSI',
  media_corta: 'Corta',
  media_larga: 'Larga',
};

/** Valor o valores del indicador: `RSI 22,00` o `Corta 105,00 · Larga 100,00`; `—` sin datos. */
export function valoresDelIndicador(valores: Readonly<Record<string, number>> | null): string {
  if (valores === null) return '—';
  const partes = Object.entries(valores).map(([k, v]) => `${NOMBRES_DE_VALOR[k] ?? k} ${numero(v)}`);
  return partes.length > 0 ? partes.join(' · ') : '—';
}
