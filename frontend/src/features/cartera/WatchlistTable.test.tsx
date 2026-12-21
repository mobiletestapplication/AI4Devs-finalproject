import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { posicion } from '../../test/posiciones';
import { WatchlistTable } from './WatchlistTable';

const MENOS = '−';

const CARTERA = [
  posicion({ ticker: 'AAPL', rendimiento_usd: 200, rendimiento_pct: 20 }),
  posicion({
    ticker: 'NVDA',
    estado: 'cerrada',
    cantidad: 5,
    precio_compra: 80,
    precio_venta: 60,
    precio_referencia: 60,
    rendimiento_usd: -100,
    rendimiento_pct: -25,
    plusvalia: 'Short-Term',
  }),
  posicion({
    ticker: 'MALO',
    precio_referencia: null,
    rendimiento_usd: null,
    rendimiento_pct: null,
    plusvalia: 'Short-Term',
    motivo: 'precio no disponible: el proveedor no tiene cotizaciones del ticker',
  }),
  posicion({ ticker: 'MSFT', rendimiento_usd: 50, rendimiento_pct: 5 }),
];

function tickers(): string[] {
  const filas = screen.getAllByRole('row').slice(1);
  return filas.map((fila) => within(fila).getAllByRole('cell')[0]?.textContent ?? '');
}

const fila = (ticker: string) => screen.getByRole('row', { name: new RegExp(`^${ticker}\\b`) });

describe('WatchlistTable', () => {
  it('explica Long-Term y Short-Term bajo la tabla y en cada etiqueta', () => {
    render(<WatchlistTable posiciones={CARTERA} />);

    expect(screen.getByText(/si la posición se mantiene más de un año/)).toBeInTheDocument();
    const etiqueta = within(fila('NVDA')).getByText('Short-Term');
    expect(etiqueta).toHaveAttribute('title', 'Un año o menos de tenencia');
  });

  it('muestra una fila por posición con las columnas del requisito', () => {
    render(<WatchlistTable posiciones={CARTERA} />);

    const cabeceras = screen.getAllByRole('columnheader').map((c) => c.textContent?.replace(/[▲▼]/, ''));
    expect(cabeceras).toEqual([
      'Ticker',
      'Estado',
      'Cantidad',
      'Precio de compra',
      'Precio de referencia',
      'Rendimiento USD',
      'Rendimiento %',
      'Plusvalía',
    ]);
    expect(tickers()).toEqual(['AAPL', 'NVDA', 'MALO', 'MSFT']);
  });

  it('importacion-cartera::Tabla Watchlist::Colores del rendimiento', () => {
    render(<WatchlistTable posiciones={CARTERA} />);

    const ganancia = within(fila('AAPL')).getByText('+200,00 USD');
    const perdida = within(fila('NVDA')).getByText(`${MENOS}100,00 USD`);
    expect(ganancia).toHaveClass('rendimiento--positivo');
    expect(perdida).toHaveClass('rendimiento--negativo');
    expect(within(fila('AAPL')).getByText('+20,00 %')).toHaveClass('rendimiento--positivo');
    expect(within(fila('NVDA')).getByText(`${MENOS}25,00 %`)).toHaveClass('rendimiento--negativo');
  });

  it('un rendimiento cero va sin signo ni color', () => {
    render(<WatchlistTable posiciones={[posicion({ rendimiento_usd: 0, rendimiento_pct: 0 })]} />);

    expect(screen.getByText('0,00 USD')).toHaveClass('rendimiento--neutro');
    expect(screen.getByText('0,00 %')).toHaveClass('rendimiento--neutro');
  });

  it('importacion-cartera::Tabla Watchlist::Etiqueta de plusvalía', () => {
    render(<WatchlistTable posiciones={CARTERA} />);

    const larga = within(fila('AAPL')).getByText('Long-Term');
    const corta = within(fila('NVDA')).getByText('Short-Term');
    expect(larga).toHaveClass('etiqueta--largo');
    expect(corta).toHaveClass('etiqueta--corto');
  });

  it('importacion-cartera::Tabla Watchlist::Precio no disponible', () => {
    render(<WatchlistTable posiciones={CARTERA} />);

    const celdas = within(fila('MALO')).getAllByText(/^—/);
    expect(celdas).toHaveLength(3);
    const motivo = 'precio no disponible: el proveedor no tiene cotizaciones del ticker';
    for (const celda of celdas) {
      expect(celda).toHaveAttribute('title', motivo);
      expect(celda).toHaveAccessibleDescription(motivo);
    }
  });

  it('importacion-cartera::Tabla Watchlist::Ordenar y filtrar', async () => {
    const usuario = userEvent.setup();
    render(<WatchlistTable posiciones={CARTERA} />);

    await usuario.click(screen.getByRole('radio', { name: 'Abiertas' }));
    await usuario.click(screen.getByRole('button', { name: /Rendimiento USD/ }));

    expect(tickers()).toEqual(['AAPL', 'MSFT', 'MALO']);
    expect(screen.getByRole('columnheader', { name: /Rendimiento USD/ })).toHaveAttribute(
      'aria-sort',
      'descending',
    );

    await usuario.click(screen.getByRole('button', { name: /Rendimiento USD/ }));

    expect(tickers()).toEqual(['MSFT', 'AAPL', 'MALO']);
    expect(screen.getByRole('columnheader', { name: /Rendimiento USD/ })).toHaveAttribute(
      'aria-sort',
      'ascending',
    );
  });

  it('el filtro de cerradas y el de todas devuelven sus filas', async () => {
    const usuario = userEvent.setup();
    render(<WatchlistTable posiciones={CARTERA} />);

    await usuario.click(screen.getByRole('radio', { name: 'Cerradas' }));
    expect(tickers()).toEqual(['NVDA']);

    await usuario.click(screen.getByRole('radio', { name: 'Todas' }));
    expect(tickers()).toHaveLength(4);
  });

  it('con un filtro sin resultados avisa de que no hay posiciones', async () => {
    const usuario = userEvent.setup();
    render(<WatchlistTable posiciones={[posicion()]} />);

    await usuario.click(screen.getByRole('radio', { name: 'Cerradas' }));

    expect(screen.getByText('No hay posiciones con este filtro.')).toBeInTheDocument();
  });

  it('las cabeceras de texto empiezan en ascendente y las flechas mueven el foco', async () => {
    const usuario = userEvent.setup();
    render(<WatchlistTable posiciones={CARTERA} />);
    const ticker = screen.getByRole('button', { name: /Ticker/ });

    await usuario.click(ticker);
    expect(tickers()).toEqual(['AAPL', 'MALO', 'MSFT', 'NVDA']);

    ticker.focus();
    await usuario.keyboard('{ArrowRight}');
    expect(screen.getByRole('button', { name: /Estado/ })).toHaveFocus();
    await usuario.keyboard('{ArrowLeft}{ArrowLeft}');
    expect(screen.getByRole('button', { name: /Plusvalía/ })).toHaveFocus();
  });

  it('un ticker con marcado se ve como texto y no crea elementos', () => {
    const marcado = '<img src=x onerror=alert(1)>';
    const { container } = render(<WatchlistTable posiciones={[posicion({ ticker: marcado })]} />);

    expect(screen.getByText(marcado)).toBeInTheDocument();
    expect(container.querySelector('img')).toBeNull();
  });
});
