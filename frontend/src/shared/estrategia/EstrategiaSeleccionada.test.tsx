import { act, render, renderHook, screen } from '@testing-library/react';
import type { ReactNode } from 'react';

import { ESTRATEGIA_INICIAL, useEstrategiaSeleccionada } from './contexto';
import { EstrategiaSeleccionadaProvider } from './EstrategiaSeleccionada';

const envoltorio = ({ children }: { children: ReactNode }) => (
  <EstrategiaSeleccionadaProvider>{children}</EstrategiaSeleccionadaProvider>
);

describe('EstrategiaSeleccionada', () => {
  it('empieza con rsi y sus valores por defecto', () => {
    const { result } = renderHook(() => useEstrategiaSeleccionada(), { wrapper: envoltorio });

    expect(result.current.seleccion).toEqual(ESTRATEGIA_INICIAL);
    expect(result.current.seleccion).toEqual({ id: 'rsi', parametros: {} });
  });

  it('elegir cambia la estrategia para todos los consumidores', () => {
    function Consumidor({ nombre }: { nombre: string }) {
      const { seleccion } = useEstrategiaSeleccionada();
      return (
        <p data-testid={nombre}>
          {seleccion.id}:{JSON.stringify(seleccion.parametros)}
        </p>
      );
    }
    function Selector() {
      const { elegir } = useEstrategiaSeleccionada();
      return (
        <button onClick={() => elegir('cruce-medias', { media_corta: 20, media_larga: 100 })}>
          elegir
        </button>
      );
    }
    render(
      <EstrategiaSeleccionadaProvider>
        <Consumidor nombre="a" />
        <Consumidor nombre="b" />
        <Selector />
      </EstrategiaSeleccionadaProvider>,
    );

    act(() => screen.getByRole('button', { name: 'elegir' }).click());

    const esperado = 'cruce-medias:{"media_corta":20,"media_larga":100}';
    expect(screen.getByTestId('a')).toHaveTextContent(esperado);
    expect(screen.getByTestId('b')).toHaveTextContent(esperado);
  });

  it('un consumidor fuera del proveedor falla con un error claro', () => {
    const consola = vi.spyOn(console, 'error').mockImplementation(() => undefined);

    expect(() => renderHook(() => useEstrategiaSeleccionada())).toThrow(
      'necesita un EstrategiaSeleccionadaProvider',
    );

    consola.mockRestore();
  });
});
