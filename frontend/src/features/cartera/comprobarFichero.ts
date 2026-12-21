/**
 * Comprobación del fichero en pantalla antes de enviarlo (spec importacion-cartera, requisito
 * "Comprobación del fichero en pantalla antes de enviarlo"; design I10 de be-01b-importacion).
 *
 * Es una comodidad para la persona: el servidor sigue validando el contenido y decide.
 */

export const TAMANO_MAXIMO = 5 * 1024 * 1024;
export const SOLO_XLSX = 'Solo se admiten ficheros .xlsx';
export const DEMASIADO_GRANDE = 'El fichero supera el tamaño máximo de 5 MB';

/** Motivo por el que el fichero no se envía, o null si puede enviarse. */
export function comprobarFichero(fichero: Pick<File, 'name' | 'size'>): string | null {
  if (!fichero.name.toLowerCase().endsWith('.xlsx')) return SOLO_XLSX;
  if (fichero.size > TAMANO_MAXIMO) return DEMASIADO_GRANDE;
  return null;
}
