import { ErrorApi } from '../../shared/api/cliente';
import {
  CAMPO_FICHERO,
  importarCartera,
  obtenerPosiciones,
  RUTA_IMPORTACION,
  RUTA_POSICIONES,
} from './api';

const PROBLEMA = { 'content-type': 'application/problem+json' };

function respuesta(status: number, cuerpo: unknown, cabeceras: Record<string, string> = {}) {
  return new Response(typeof cuerpo === 'string' ? cuerpo : JSON.stringify(cuerpo), {
    status,
    headers: cabeceras,
  });
}

function simularFetch(r: Response | Error) {
  const simulado = vi.fn(() => (r instanceof Error ? Promise.reject(r) : Promise.resolve(r)));
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

const fichero = () => new File(['PK'], 'cartera.xlsx');

afterEach(() => vi.unstubAllGlobals());

describe('importarCartera', () => {
  it('envía un POST multipart con el campo fichero', async () => {
    const simulado = simularFetch(respuesta(201, { posiciones_importadas: 1, abiertas: 1, cerradas: 0 }));

    await importarCartera(fichero());

    const [url, opciones] = simulado.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe(RUTA_IMPORTACION);
    expect(opciones.method).toBe('POST');
    expect((opciones.body as FormData).get(CAMPO_FICHERO)).toBeInstanceOf(File);
  });

  it('devuelve los recuentos del 201', async () => {
    simularFetch(respuesta(201, { posiciones_importadas: 3, abiertas: 2, cerradas: 1 }));

    expect(await importarCartera(fichero())).toEqual({
      tipo: 'importada',
      recuentos: { posiciones: 3, abiertas: 2, cerradas: 1 },
    });
  });

  it('devuelve los errores del 422 con fila, columna y mensaje', async () => {
    simularFetch(
      respuesta(
        422,
        {
          title: 'Contenido no válido',
          detail: 'El fichero tiene 2 errores; no se ha importado ninguna posición',
          errores: [
            { fila: 4, columna: 'Cantidad', mensaje: 'La cantidad debe ser mayor que 0' },
            { fila: null, columna: null, mensaje: 'El fichero no contiene posiciones' },
            { fila: 9 },
          ],
        },
        PROBLEMA,
      ),
    );

    const resultado = await importarCartera(fichero());

    expect(resultado.tipo).toBe('rechazada');
    if (resultado.tipo !== 'rechazada') return;
    expect(resultado.problema.status).toBe(422);
    expect(resultado.problema.errores).toEqual([
      { fila: 4, columna: 'Cantidad', mensaje: 'La cantidad debe ser mayor que 0' },
      { fila: null, columna: null, mensaje: 'El fichero no contiene posiciones' },
    ]);
  });

  it('lee los segundos del 429 de reintentar_en o, si falta, de Retry-After', async () => {
    simularFetch(respuesta(429, { title: 'Demasiadas peticiones', reintentar_en: 42 }, PROBLEMA));
    const conCampo = await importarCartera(fichero());
    simularFetch(respuesta(429, { title: 'Demasiadas peticiones' }, { ...PROBLEMA, 'retry-after': '17' }));
    const conCabecera = await importarCartera(fichero());

    expect(conCampo.tipo === 'rechazada' && conCampo.problema.reintentarEn).toBe(42);
    expect(conCabecera.tipo === 'rechazada' && conCabecera.problema.reintentarEn).toBe(17);
  });

  it('un cuerpo que no es problem+json da un problema genérico', async () => {
    simularFetch(respuesta(502, '<html>Bad Gateway</html>', { 'content-type': 'text/html' }));

    const resultado = await importarCartera(fichero());

    expect(resultado).toEqual({
      tipo: 'rechazada',
      problema: {
        status: 502,
        titulo: 'Error',
        detalle: null,
        errores: [],
        campos: [],
        reintentarEn: null,
        incidencia: null,
      },
    });
  });

  it('un problem+json mal formado también da el problema genérico', async () => {
    simularFetch(respuesta(500, '{no es json', PROBLEMA));

    const resultado = await importarCartera(fichero());

    expect(resultado.tipo === 'rechazada' && resultado.problema.titulo).toBe('Error');
  });

  it('un fallo de red se trata como rechazo', async () => {
    simularFetch(new TypeError('Failed to fetch'));

    const resultado = await importarCartera(fichero());

    expect(resultado.tipo === 'rechazada' && resultado.problema.status).toBe(0);
  });
});

describe('obtenerPosiciones', () => {
  const posicion = {
    ticker: 'AAPL',
    estado: 'abierta',
    cantidad: 10,
    fecha_compra: '2024-01-02',
    precio_compra: 100,
    fecha_venta: null,
    precio_venta: null,
    precio_referencia: 120,
    fecha_referencia: '2025-03-07',
    dias_tenencia: 430,
    rendimiento_usd: 200,
    rendimiento_pct: 20,
    plusvalia: 'Long-Term',
    motivo: null,
  };

  it('devuelve las posiciones del 200 con un GET', async () => {
    const simulado = simularFetch(respuesta(200, [posicion]));

    expect(await obtenerPosiciones()).toEqual([posicion]);
    const [url] = simulado.mock.calls[0] as unknown as [string];
    expect(url).toBe(RUTA_POSICIONES);
  });

  it('un error lanza ErrorApi con el problema', async () => {
    simularFetch(respuesta(503, { title: 'Servicio no disponible', reintentar_en: 60 }, PROBLEMA));

    const error = await obtenerPosiciones().catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ErrorApi);
    expect((error as ErrorApi).problema).toMatchObject({ status: 503, reintentarEn: 60 });
  });
});
