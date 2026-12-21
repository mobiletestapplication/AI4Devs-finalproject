import type { EstrategiaCatalogo } from './api';

/**
 * Validación en el cliente de los parámetros de una estrategia (design F3 de fe-03-estrategias).
 *
 * Los rangos salen del catálogo de la API y los textos son los mismos que da la API en un
 * `400`. La coherencia entre dos parámetros no viene en el catálogo y se declara aquí.
 */

interface Coherencia {
  menor: string;
  mayor: string;
  motivo: string;
}

const COHERENCIA: Record<string, Coherencia[]> = {
  rsi: [
    {
      menor: 'sobreventa',
      mayor: 'sobrecompra',
      motivo: 'la sobreventa debe ser menor que la sobrecompra',
    },
  ],
  'cruce-medias': [
    {
      menor: 'media_corta',
      mayor: 'media_larga',
      motivo: 'la media corta debe ser menor que la larga',
    },
  ],
};

export type TextoDeParametros = Readonly<Record<string, string>>;

export interface Validacion {
  /** Mensaje por parámetro no válido. */
  errores: Record<string, string>;
  /** Los valores numéricos, solo si **todos** son válidos. */
  valores: Record<string, number> | null;
}

export function textoInicial(
  estrategia: EstrategiaCatalogo,
  elegidos: Readonly<Record<string, number>>,
): Record<string, string> {
  return Object.fromEntries(
    estrategia.parametros.map((p) => [p.nombre, String(elegidos[p.nombre] ?? p.defecto)]),
  );
}

export function validarParametros(
  estrategia: EstrategiaCatalogo,
  texto: TextoDeParametros,
): Validacion {
  const errores: Record<string, string> = {};
  const numeros: Record<string, number> = {};
  for (const p of estrategia.parametros) {
    const escrito = (texto[p.nombre] ?? '').trim();
    if (!/^-?\d+$/.test(escrito)) {
      errores[p.nombre] = 'debe ser un número entero';
      continue;
    }
    const valor = Number(escrito);
    if (valor < p.minimo || valor > p.maximo) {
      errores[p.nombre] = `debe estar entre ${p.minimo} y ${p.maximo}`;
      continue;
    }
    numeros[p.nombre] = valor;
  }
  for (const regla of COHERENCIA[estrategia.id] ?? []) {
    const menor = numeros[regla.menor];
    const mayor = numeros[regla.mayor];
    if (menor !== undefined && mayor !== undefined && menor >= mayor) {
      errores[regla.menor] = regla.motivo;
    }
  }
  const validos = Object.keys(errores).length === 0;
  return { errores, valores: validos ? numeros : null };
}
