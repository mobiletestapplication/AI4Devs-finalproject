import { QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { ErrorApi } from '../../shared/api/cliente';
import { clienteDePrueba } from '../../test/consultas';
import { obtenerEstrategias, obtenerHistorico, obtenerSenales } from './api';
import { useEstrategias, useHistorico, useSenales } from './consultas';

const PROBLEMA = { 'content-type': 'application/problem+json' };

function simular(rutas: Record<string, () => Response>) {
  const simulado = vi.fn((url: string) => {
    const ruta = Object.keys(rutas).find((r) => url.startsWith(r));
    const respuesta = ruta ? rutas[ruta]?.() : undefined;
    return Promise.resolve(respuesta ?? new Response('{}', { status: 404 }));
  });
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

const json = (cuerpo: unknown, status = 200, cabeceras: Record<string, string> = {}) =>
  new Response(JSON.stringify(cuerpo), { status, headers: cabeceras });

afterEach(() => vi.unstubAllGlobals());

describe('api de estrategias', () => {
  it('construye la consulta con los parámetros y escapa el ticker', async () => {
    const simulado = simular({ '/api/estrategias': () => json({}) });

    await obtenerSenales('rsi', { periodo: 21, sobreventa: 25 });
    await obtenerHistorico('rsi', 'BRK.B', {});
    await obtenerEstrategias();

    const urls = simulado.mock.calls.map(([u]) => u);
    expect(urls).toEqual([
      '/api/estrategias/rsi/senales?periodo=21&sobreventa=25',
      '/api/estrategias/rsi/senales/BRK.B/historico',
      '/api/estrategias',
    ]);
  });

  it('un error llega como ErrorApi con el campo del 400', async () => {
    simular({
      '/api/estrategias': () =>
        json(
          {
            title: 'Petición no válida',
            errores: [{ ubicacion: 'consulta', campo: 'periodo', motivo: 'debe estar entre 2 y 100' }],
          },
          400,
          PROBLEMA,
        ),
    });

    const error = await obtenerSenales('rsi', { periodo: 1 }).catch((e: unknown) => e);

    expect(error).toBeInstanceOf(ErrorApi);
    expect((error as ErrorApi).problema.campos).toEqual([
      { ubicacion: 'consulta', campo: 'periodo', motivo: 'debe estar entre 2 y 100' },
    ]);
  });
});

describe('consultas de estrategias', () => {
  function montar() {
    const cliente = clienteDePrueba();
    const envoltorio = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
    );
    return { cliente, envoltorio };
  }

  it('el catálogo se pide una sola vez aunque lo usen dos componentes', async () => {
    const simulado = simular({ '/api/estrategias': () => json([{ id: 'rsi' }]) });
    const { envoltorio } = montar();

    const a = renderHook(() => useEstrategias(), { wrapper: envoltorio });
    const b = renderHook(() => useEstrategias(), { wrapper: envoltorio });

    await waitFor(() => expect(a.result.current.isSuccess).toBe(true));
    expect(simulado).toHaveBeenCalledTimes(1);
    expect(b.result.current.data ?? a.result.current.data).toEqual([{ id: 'rsi' }]);
  });

  it('las señales y el histórico cuelgan de la cartera y una importación los invalida', async () => {
    const simulado = simular({
      '/api/estrategias/rsi/senales/AAPL/historico': () => json({ serie: [], cambios: [] }),
      '/api/estrategias/rsi/senales': () => json({ senales: [] }),
    });
    const { cliente, envoltorio } = montar();
    const senales = renderHook(() => useSenales('rsi', {}), { wrapper: envoltorio });
    const historico = renderHook(() => useHistorico('rsi', 'AAPL', {}), { wrapper: envoltorio });
    await waitFor(() => expect(senales.result.current.isSuccess).toBe(true));
    await waitFor(() => expect(historico.result.current.isSuccess).toBe(true));

    await cliente.invalidateQueries({ queryKey: CLAVE_CARTERA });

    await waitFor(() => expect(simulado).toHaveBeenCalledTimes(4));
  });

  it('el histórico no se pide sin ticker', () => {
    const simulado = simular({});
    const { envoltorio } = montar();

    renderHook(() => useHistorico('rsi', null, {}), { wrapper: envoltorio });

    expect(simulado).not.toHaveBeenCalled();
  });
});
