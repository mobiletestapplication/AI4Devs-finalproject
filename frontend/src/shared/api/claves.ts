/**
 * Claves de TanStack Query comunes a las features.
 *
 * Todo lo que depende de la cartera cuelga de `['cartera']`: una importación correcta lo
 * invalida entero (posiciones, rentabilidad, señales…), y la pantalla se recalcula sin recargar.
 */
export const CLAVE_CARTERA = ['cartera'] as const;
