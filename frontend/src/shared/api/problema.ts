/**
 * Lectura de los errores de la API en application/problem+json (sección 4 del readme).
 *
 * Todos los campos son texto generado por la API; la pantalla los muestra siempre como
 * texto, nunca como HTML (design I12 de be-01b-importacion).
 */

export interface ErrorDeFila {
  fila: number | null;
  columna: string | null;
  mensaje: string;
}

export interface Problema {
  status: number;
  titulo: string;
  detalle: string | null;
  errores: ErrorDeFila[];
  reintentarEn: number | null;
  incidencia: string | null;
}

const MEDIA_PROBLEMA = 'application/problem+json';

function texto(valor: unknown): string | null {
  return typeof valor === 'string' && valor.trim() !== '' ? valor : null;
}

function entero(valor: unknown): number | null {
  const numero = typeof valor === 'string' ? Number(valor) : valor;
  return typeof numero === 'number' && Number.isInteger(numero) && numero > 0 ? numero : null;
}

function erroresDeFila(valor: unknown): ErrorDeFila[] {
  if (!Array.isArray(valor)) return [];
  return valor.flatMap((e: unknown) => {
    if (typeof e !== 'object' || e === null) return [];
    const { fila, columna, mensaje } = e as Record<string, unknown>;
    const textoMensaje = texto(mensaje);
    if (textoMensaje === null) return [];
    return [
      {
        fila: typeof fila === 'number' ? fila : null,
        columna: texto(columna),
        mensaje: textoMensaje,
      },
    ];
  });
}

/** Lee el cuerpo de un error; si no es problem+json (red, proxy), devuelve un problema genérico. */
export async function leerProblema(respuesta: Response): Promise<Problema> {
  const retryAfter = entero(respuesta.headers.get('retry-after'));
  const generico: Problema = {
    status: respuesta.status,
    titulo: 'Error',
    detalle: null,
    errores: [],
    reintentarEn: retryAfter,
    incidencia: null,
  };
  if (!(respuesta.headers.get('content-type') ?? '').startsWith(MEDIA_PROBLEMA)) {
    return generico;
  }
  try {
    const cuerpo = (await respuesta.json()) as Record<string, unknown>;
    return {
      status: respuesta.status,
      titulo: texto(cuerpo.title) ?? generico.titulo,
      detalle: texto(cuerpo.detail),
      errores: erroresDeFila(cuerpo.errores),
      reintentarEn: entero(cuerpo.reintentar_en) ?? retryAfter,
      incidencia: texto(cuerpo.incidencia),
    };
  } catch {
    return generico;
  }
}
