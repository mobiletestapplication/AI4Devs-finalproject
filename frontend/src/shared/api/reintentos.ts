import { ErrorApi } from './cliente';

/**
 * Reintento de TanStack Query: solo ante un fallo de red. Un error de la API (409, 503…) ya
 * es una respuesta: se avisa en pantalla y la persona decide si reintenta.
 */
export const reintentarSoloFallosDeRed = (intentos: number, error: Error): boolean =>
  !(error instanceof ErrorApi) && intentos < 1;
