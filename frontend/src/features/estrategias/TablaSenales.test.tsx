import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { SenalActual } from './api';
import { TablaSenales } from './TablaSenales';


const SENALES: SenalActual[] = [
  { ticker: 'AAPL', senal: 'Compra', intensidad: 50, valores: { rsi: 15 }, fecha_sesion: '2025-03-07', desde: '2025-03-05' },
  { ticker: 'MSFT', senal: 'Venta', intensidad: 100, valores: { rsi: 85.5 }, fecha_sesion: '2025-03-07', desde: '2025-02-20' },
  { ticker: 'KO', senal: 'Mantener', intensidad: 0, valores: { rsi: 50 }, fecha_sesion: '2025-03-07', desde: '2024-11-01' },
  { ticker: 'NEWCO', senal: 'Sin datos suficientes', intensidad: 0, valores: null, fecha_sesion: '2025-03-07', desde: null },
];

const fila = (ticker: string) => screen.getByRole('row', { name: new RegExp(`^${ticker}\\b`) });

describe('TablaSenales', () => {
  it('estrategias-indicador::Tabla y gráfico de señales en pantalla::Etiquetas de señal', () => {
    render(<TablaSenales senales={SENALES} seleccionado={null} alElegir={() => undefined} />);

    expect(within(fila('AAPL')).getByText('Compra')).toHaveClass('etiqueta-senal--compra');
    expect(within(fila('MSFT')).getByText('Venta')).toHaveClass('etiqueta-senal--venta');
    expect(within(fila('KO')).getByText('Mantener')).toHaveClass('etiqueta-senal--mantener');
    expect(within(fila('NEWCO')).getByText('Sin datos suficientes')).toHaveClass(
      'etiqueta-senal--sin-datos',
    );
  });

  it('avisa de que los tickers son pulsables', () => {
    render(<TablaSenales senales={SENALES} seleccionado={null} alElegir={() => undefined} />);

    expect(screen.getByText(/Pulsa un ticker para ver su histórico/)).toBeInTheDocument();
  });

  it('una fila por ticker con intensidad, valor del indicador y fecha desde la que se mantiene', () => {
    render(<TablaSenales senales={SENALES} seleccionado={null} alElegir={() => undefined} />);

    expect(screen.getAllByRole('row')).toHaveLength(5);
    const aapl = within(fila('AAPL')).getAllByRole('cell').map((c) => c.textContent);
    expect(aapl).toEqual(['AAPL', 'Compra', '50,00', 'RSI 15,00', '2025-03-05']);
    expect(within(fila('MSFT')).getByText('RSI 85,50')).toBeInTheDocument();
    const sinDatos = within(fila('NEWCO')).getAllByRole('cell').map((c) => c.textContent);
    expect(sinDatos).toEqual(['NEWCO', 'Sin datos suficientes', '0,00', '—', '—']);
  });

  it('con cruce de medias muestra las dos medias', () => {
    const cruce: SenalActual = {
      ticker: 'AAPL', senal: 'Compra', intensidad: 50,
      valores: { media_corta: 105, media_larga: 100 }, fecha_sesion: '2025-03-07', desde: '2025-03-01',
    };
    render(<TablaSenales senales={[cruce]} seleccionado={null} alElegir={() => undefined} />);

    expect(screen.getByText('Corta 105,00 · Larga 100,00')).toBeInTheDocument();
  });

  it('el ticker se elige con ratón y teclado y marca la fila elegida', async () => {
    const usuario = userEvent.setup();
    const elegidos: string[] = [];
    render(<TablaSenales senales={SENALES} seleccionado="MSFT" alElegir={(t) => elegidos.push(t)} />);

    await usuario.click(screen.getByRole('button', { name: 'AAPL' }));
    screen.getByRole('button', { name: 'KO' }).focus();
    await usuario.keyboard('{Enter}');

    expect(elegidos).toEqual(['AAPL', 'KO']);
    expect(screen.getByRole('button', { name: 'MSFT' })).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getByRole('button', { name: 'AAPL' })).toHaveAttribute('aria-pressed', 'false');
  });

  it('sin señales muestra un mensaje en lugar de la tabla', () => {
    render(<TablaSenales senales={[]} seleccionado={null} alElegir={() => undefined} />);

    expect(screen.getByText(/No hay posiciones abiertas con señal/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });
});
