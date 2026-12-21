import { createContext, useContext } from 'react';

/**
 * Estrategia seleccionada y sus parámetros, compartida por todas las vistas durante la sesión
 * (design F2 de fe-03-estrategias). Vive en memoria: se pierde al recargar la página.
 *
 * Solo se guardan combinaciones ya validadas. Con `parametros` vacío, la API aplica los
 * valores por defecto de la estrategia.
 */

export interface Seleccion {
  id: string;
  parametros: Readonly<Record<string, number>>;
}

export interface Valor {
  seleccion: Seleccion;
  elegir: (id: string, parametros: Readonly<Record<string, number>>) => void;
}

export const ESTRATEGIA_INICIAL: Seleccion = { id: 'rsi', parametros: {} };

export const Contexto = createContext<Valor | null>(null);

export function useEstrategiaSeleccionada(): Valor {
  const valor = useContext(Contexto);
  if (valor === null) {
    throw new Error('useEstrategiaSeleccionada necesita un EstrategiaSeleccionadaProvider');
  }
  return valor;
}
