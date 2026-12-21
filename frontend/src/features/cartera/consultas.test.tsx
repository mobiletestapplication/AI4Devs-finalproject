import { QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { clienteDePrueba } from '../../test/consultas';
import { CLAVE_POSICIONES, useImportar, usePosiciones } from './consultas';

const PROBLEMA = { 'content-type': 'application/problem+json' };

function respuesta(status: number, cuerpo: unknown, cabeceras: Record<string, string> = {}) {
  return new Response(JSON.stringify(cuerpo), { status, headers: cabeceras });
}

function montar() {
  const cliente = clienteDePrueba();
  const envoltorio = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
  );
  const { result } = renderHook(() => ({ posiciones: usePosiciones(), importar: useImportar() }), {
    wrapper: envoltorio,
  });
  return { cliente, result };
}

const fichero = () => new File(['PK'], 'cartera.xlsx');

afterEach(() => vi.unstubAllGlobals());

describe('consultas de la cartera', () => {
  it('un 201 invalida la cartera y se vuelven a pedir las posiciones', async () => {
    const simulado = vi.fn((url: string) =>
      Promise.resolve(
        url.endsWith('/importacion')
          ? respuesta(201, { posiciones_importadas: 1, abiertas: 1, cerradas: 0 })
          : respuesta(200, []),
      ),
    );
    vi.stubGlobal('fetch', simulado);
    const { cliente, result } = montar();
    cliente.setQueryData(['cartera', 'rentabilidad'], { twr: 1 });
    await waitFor(() => expect(result.current.posiciones.isSuccess).toBe(true));

    await act(() => result.current.importar.mutateAsync(fichero()));

    await waitFor(() => expect(simulado).toHaveBeenCalledTimes(3));
    expect(cliente.getQueryState(['cartera', 'rentabilidad'])?.isInvalidated).toBe(true);
  });

  it('un 422 no invalida nada', async () => {
    const simulado = vi.fn((url: string) =>
      Promise.resolve(
        url.endsWith('/importacion')
          ? respuesta(422, { title: 'Contenido no válido', errores: [] }, PROBLEMA)
          : respuesta(200, []),
      ),
    );
    vi.stubGlobal('fetch', simulado);
    const { cliente, result } = montar();
    await waitFor(() => expect(result.current.posiciones.isSuccess).toBe(true));

    await act(() => result.current.importar.mutateAsync(fichero()));

    expect(simulado).toHaveBeenCalledTimes(2);
    expect(cliente.getQueryState(CLAVE_POSICIONES)?.isInvalidated).toBe(false);
  });

  it('la importación no se reintenta sola tras un fallo de red', async () => {
    const simulado = vi.fn((url: string) =>
      url.endsWith('/importacion')
        ? Promise.reject(new TypeError('Failed to fetch'))
        : Promise.resolve(respuesta(200, [])),
    );
    vi.stubGlobal('fetch', simulado);
    const { result } = montar();
    await waitFor(() => expect(result.current.posiciones.isSuccess).toBe(true));

    const resultado = await act(() => result.current.importar.mutateAsync(fichero()));

    expect(resultado.tipo).toBe('rechazada');
    expect(simulado.mock.calls.filter(([url]) => url.endsWith('/importacion'))).toHaveLength(1);
  });
});
