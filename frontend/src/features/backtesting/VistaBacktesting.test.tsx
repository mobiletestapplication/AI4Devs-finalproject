import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { json, PROBLEMA, simularRutas } from '../../test/api';
import { backtest } from '../../test/backtest';
import { CATALOGO } from '../../test/catalogo';
import { renderConProveedores } from '../../test/vistas';
import { VistaBacktesting } from './VistaBacktesting';

afterEach(() => vi.unstubAllGlobals());

const filasDeLaTabla = () =>
  within(screen.getByRole('table', { name: /Métricas de la cartera real/ }))
    .getAllByRole('row')
    .slice(1);
const nombreDeFila = (fila: HTMLElement) => within(fila).getByRole('rowheader').childNodes[0]?.textContent;

async function ejecutar(usuario = userEvent.setup()) {
  await usuario.click(screen.getByRole('button', { name: 'Ejecutar backtest' }));
  await screen.findByRole('table', { name: /Métricas de la cartera real/ });
  return usuario;
}

describe('VistaBacktesting', () => {
  it('backtesting::Sección de backtesting en pantalla::Ejecución desde la pantalla', async () => {
    let terminar: (r: Response) => void = () => undefined;
    const simulado = simularRutas({
      '/api/backtests': () => {
        throw new Error('sin uso');
      },
    });
    simulado.mockImplementation(() => new Promise<Response>((resolver) => (terminar = resolver)));
    renderConProveedores(<VistaBacktesting />);
    const usuario = userEvent.setup();

    await usuario.click(screen.getByRole('button', { name: 'Ejecutar backtest' }));

    expect(await screen.findByText('Calculando el backtest…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ejecutar backtest' })).toBeDisabled();
    const [, opciones] = simulado.mock.calls.find(([url]) =>
      String(url).startsWith('/api/backtests'),
    ) as unknown as [string, RequestInit];
    expect(opciones.method).toBe('POST');
    expect(JSON.parse(opciones.body as string)).toEqual({ estrategia: 'rsi', orden: 'twr' });

    await act(async () => terminar(json(backtest())));

    await screen.findByRole('table', { name: /Métricas de la cartera real/ });
    expect(screen.queryByText('Calculando el backtest…')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ejecutar backtest' })).toBeEnabled();
  });

  it('backtesting::Sección de backtesting en pantalla::Comparativa de métricas', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);

    await ejecutar();

    const filas = filasDeLaTabla();
    expect(filas.map(nombreDeFila)).toEqual([
      'RSI de Wilder',
      'Comprar y mantener',
      'Cruce de medias',
      'Cartera real',
      'Índice SPY',
    ]);
    expect(filas[0]).toHaveClass('fila-mejor');
    expect(within(filas[0] as HTMLElement).getByText('Mejor')).toBeInTheDocument();
    const rsi = within(filas[0] as HTMLElement);
    expect(rsi.getByText('18,00 %')).toBeInTheDocument();
    expect(rsi.getByText('−30,00 %')).toBeInTheDocument();
    expect(rsi.getByText('50,00 %')).toBeInTheDocument();
    expect(rsi.getByText('1,50')).toBeInTheDocument();
    expect(screen.getByText('Las rentabilidades pasadas no garantizan rentabilidades futuras')).toBeInTheDocument();
  });

  it('backtesting::Sección de backtesting en pantalla::Líneas base diferenciadas', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);

    await ejecutar();

    const filas = filasDeLaTabla();
    const conEtiqueta = filas.filter((f) => within(f).queryByText('Línea base') !== null).map(nombreDeFila);
    expect(conEtiqueta).toEqual(['Comprar y mantener', 'Índice SPY']);
    const trazo = (nombre: string) =>
      screen.getByRole('button', { name: nombre }).querySelector('line')?.getAttribute('stroke-dasharray');
    expect(trazo('Curva Comprar y mantener')).toBeTruthy();
    expect(trazo('Curva Índice SPY')).toBeTruthy();
    expect(trazo('Curva RSI de Wilder')).toBeFalsy();
    expect(trazo('Curva Cartera real')).toBeFalsy();
  });

  it('backtesting::Sección de backtesting en pantalla::Curvas de valor', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);
    const usuario = await ejecutar();

    expect(screen.getByRole('img', { name: /Curvas base 100 de Cartera real, RSI de Wilder, Cruce de medias/ })).toBeInTheDocument();
    const rsi = screen.getByRole('button', { name: 'Curva RSI de Wilder' });
    expect(rsi).toHaveAttribute('aria-pressed', 'true');

    await usuario.click(rsi);
    expect(rsi).toHaveAttribute('aria-pressed', 'false');
    await usuario.click(rsi);
    expect(rsi).toHaveAttribute('aria-pressed', 'true');
    for (const nombre of ['Cartera real', 'RSI de Wilder', 'Cruce de medias', 'Comprar y mantener', 'Índice SPY']) {
      expect(screen.getByRole('button', { name: `Curva ${nombre}` })).toBeInTheDocument();
    }
  });

  it('backtesting::Sección de backtesting en pantalla::Propuestas de mejora y operaciones simuladas', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);
    const usuario = await ejecutar();

    expect(screen.getByText(/rsi rindió 8,00 puntos más que tu cartera/)).toBeInTheDocument();
    const tabla = screen.getByRole('table', { name: 'Operaciones simuladas de RSI de Wilder' });
    const aapl = within(tabla).getByRole('row', { name: /^AAPL/ });
    expect(within(aapl).getByText('2025-03-03')).toBeInTheDocument();
    expect(within(aapl).getByText('100,00 USD')).toBeInTheDocument();
    expect(within(aapl).getByText('+10,00 USD')).toBeInTheDocument();
    expect(within(within(tabla).getByRole('row', { name: /^NVDA/ })).getByText('Abierta')).toBeInTheDocument();

    await usuario.click(screen.getByRole('button', { name: 'Cruce de medias' }));

    const otra = screen.getByRole('table', { name: 'Operaciones simuladas de Cruce de medias' });
    expect(within(otra).getByRole('row', { name: /^MSFT/ })).toBeInTheDocument();
  });

  it('backtesting::Sección de backtesting en pantalla::Error en el cálculo', async () => {
    let fallar = true;
    simularRutas({
      '/api/backtests': () => (fallar ? json({ title: 'No disponible' }, 503, PROBLEMA) : json(backtest())),
    });
    renderConProveedores(<VistaBacktesting />);
    const usuario = userEvent.setup();

    await usuario.click(screen.getByRole('button', { name: 'Ejecutar backtest' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Los datos de mercado no están disponibles.');
    fallar = false;
    await usuario.click(screen.getByRole('button', { name: 'Reintentar' }));

    await screen.findByRole('table', { name: /Métricas de la cartera real/ });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('backtesting::Métricas de riesgo en pantalla::Columnas de riesgo', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);

    await ejecutar();

    for (const columna of ['Volatilidad', 'Exposición', 'Sharpe', 'Calmar', 'Operaciones']) {
      expect(screen.getByRole('columnheader', { name: columna })).toBeInTheDocument();
    }
    const real = filasDeLaTabla().find((f) => nombreDeFila(f) === 'Cartera real') as HTMLElement;
    expect(within(real).getByText('20,00 %')).toBeInTheDocument();
    expect(within(real).getByText('80,00 %')).toBeInTheDocument();
    expect(within(real).getByText('0,60')).toBeInTheDocument();
    expect(within(real).getByText('5')).toBeInTheDocument();
    const sinCalmar = within(real).getAllByText('—')[1] as HTMLElement;
    expect(sinCalmar.closest('[title]')).toHaveAttribute('title', 'sin drawdown');
    expect(within(real).getByText('sin drawdown')).toBeInTheDocument();
    expect(screen.getByText('¿Qué significa cada métrica?')).toBeInTheDocument();
  });

  it('backtesting::Métricas de riesgo en pantalla::Cambio de criterio', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);
    const usuario = await ejecutar();
    const curvas = screen.getByRole('img', { name: /Curvas base 100/ }).innerHTML;
    const llamadas = (fetch as unknown as { mock: { calls: unknown[] } }).mock.calls.length;

    await usuario.selectOptions(screen.getByLabelText('Ordenar por'), 'Sharpe');

    expect(filasDeLaTabla().map(nombreDeFila)).toEqual([
      'RSI de Wilder',
      'Cruce de medias',
      'Cartera real',
      'Comprar y mantener',
      'Índice SPY',
    ]);
    expect(filasDeLaTabla()[0]).toHaveClass('fila-mejor');
    expect(screen.getByRole('img', { name: /Curvas base 100/ }).innerHTML).toBe(curvas);
    expect((fetch as unknown as { mock: { calls: unknown[] } }).mock.calls).toHaveLength(llamadas);
  });

  it('backtesting::Métricas de riesgo en pantalla::Aviso de sesgo visible', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    renderConProveedores(<VistaBacktesting />);

    await ejecutar();

    expect(screen.getByText(/ese conocimiento a posteriori puede favorecer sus resultados/)).toBeInTheDocument();
    const resumen = screen.getByText(/Tickers comprados después del inicio de la simulación \(1\)/);
    await userEvent.setup().click(resumen);
    expect(screen.getByText(/NVDA: se opera en la simulación desde 2024-01-10, aunque se compró por primera vez el 2024-06-03/)).toBeVisible();
  });

  it('backtesting::Resultado del backtest entre vistas::Volver a la pestaña', async () => {
    const simulado = simularRutas({ '/api/backtests': () => json(backtest()) });
    const { rerender } = renderConProveedores(<VistaBacktesting />);
    await ejecutar();

    rerender(<p>Estrategias</p>);
    rerender(<VistaBacktesting />);

    expect(screen.getByRole('table', { name: /Métricas de la cartera real/ })).toBeInTheDocument();
    expect(screen.queryByText('Calculando el backtest…')).not.toBeInTheDocument();
    const peticiones = simulado.mock.calls.filter(([url]) => String(url).startsWith('/api/backtests'));
    expect(peticiones).toHaveLength(1);
  });

  it('nombra la estrategia seleccionada con el nombre del catálogo, no con su id', async () => {
    simularRutas({ '/api/estrategias': () => json(CATALOGO) });
    renderConProveedores(<VistaBacktesting />);

    expect(await screen.findByText('Estrategia seleccionada: RSI de Wilder')).toBeInTheDocument();
    expect(screen.queryByText('Estrategia seleccionada: rsi')).not.toBeInTheDocument();
  });

  it('backtesting::Resultado del backtest entre vistas::Cartera cambiada', async () => {
    simularRutas({ '/api/backtests': () => json(backtest()) });
    const { cliente, rerender } = renderConProveedores(<VistaBacktesting />);
    await ejecutar();
    expect(screen.queryByText(/La cartera ha cambiado/)).not.toBeInTheDocument();

    rerender(<p>Cartera</p>);
    await act(() => cliente.invalidateQueries({ queryKey: CLAVE_CARTERA }));
    rerender(<VistaBacktesting />);

    expect(
      await screen.findByText('La cartera ha cambiado desde este resultado; ejecútalo de nuevo'),
    ).toBeInTheDocument();
    expect(screen.getByRole('table', { name: /Métricas de la cartera real/ })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Ejecutar backtest' })).toBeEnabled();
  });

  it('seguridad-api::Límite de frecuencia de las operaciones caras::Límite en pantalla', async () => {
    simularRutas({
      '/api/backtests': () => json({ title: 'Demasiadas peticiones' }, 429, { ...PROBLEMA, 'retry-after': '42' }),
    });
    renderConProveedores(<VistaBacktesting />);

    await userEvent.setup().click(screen.getByRole('button', { name: 'Ejecutar backtest' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Espera 42 segundos antes de reintentar');
  });

  it('un 409 remite a la pestaña Cartera y un 422 explica los tickers sin histórico', async () => {
    let estado = 409;
    simularRutas({ '/api/backtests': () => json({ title: 'Error' }, estado, PROBLEMA) });
    renderConProveedores(<VistaBacktesting />);
    const usuario = userEvent.setup();

    await usuario.click(screen.getByRole('button', { name: 'Ejecutar backtest' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('pestaña Cartera');

    estado = 422;
    await usuario.click(screen.getByRole('button', { name: 'Ejecutar backtest' }));
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('no tiene precios históricos'));
  });
});
