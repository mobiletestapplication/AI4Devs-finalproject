/** Un `fetch` simulado por prefijo de ruta; lo no previsto responde 404. */
export type Rutas = Record<string, () => Response>;

export function simularRutas(rutas: Rutas) {
  const simulado = vi.fn((url: string) => {
    const claves = Object.keys(rutas).sort((a, b) => b.length - a.length);
    const ruta = claves.find((r) => url.startsWith(r));
    const respuesta = ruta ? rutas[ruta]?.() : undefined;
    return Promise.resolve(respuesta ?? new Response('{}', { status: 404 }));
  });
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

export const json = (cuerpo: unknown, status = 200, cabeceras: Record<string, string> = {}) =>
  new Response(JSON.stringify(cuerpo), { status, headers: cabeceras });

export const PROBLEMA = { 'content-type': 'application/problem+json' };
