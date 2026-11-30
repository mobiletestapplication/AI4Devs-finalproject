import { QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { json, PROBLEMA, simularRutas } from '../../test/api';
import { clienteDePrueba } from '../../test/consultas';
import { RUTA_TWR } from './api';
import { CLAVE_TWR, useTwr } from './consultas';

afterEach(() => vi.unstubAllGlobals());

describe('useTwr', () => {
  function montar() {
    const cliente = clienteDePrueba();
    const envoltorio = ({ children }: { children: ReactNode }) => (
      <QueryClientProvider client={cliente}>{children}</QueryClientProvider>
    );
    return { cliente, envoltorio };
  }

  it('pide la TWR y su clave cuelga de la cartera, así que una importación la invalida', async () => {
    const simulado = simularRutas({ [RUTA_TWR]: () => json({ twr_acumulada: 0.21 }) });
    const { cliente, envoltorio } = montar();
    const { result } = renderHook(() => useTwr(), { wrapper: envoltorio });
    await waitFor(() => expect(result.current.isSuccess).toBe(true));
    expect(CLAVE_TWR.slice(0, 1)).toEqual(CLAVE_CARTERA);

    await cliente.invalidateQueries({ queryKey: CLAVE_CARTERA });

    await waitFor(() => expect(simulado).toHaveBeenCalledTimes(2));
  });

  it('sin cartera (409) llega como error de la API, sin reintentos', async () => {
    const simulado = simularRutas({
      [RUTA_TWR]: () => json({ title: 'Conflicto', detail: 'no hay cartera importada' }, 409, PROBLEMA),
    });
    const { envoltorio } = montar();

    const { result } = renderHook(() => useTwr(), { wrapper: envoltorio });

    await waitFor(() => expect(result.current.isError).toBe(true));
    expect(simulado).toHaveBeenCalledTimes(1);
  });
});
