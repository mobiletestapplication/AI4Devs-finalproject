import { render, screen, within } from '@testing-library/react';

import { posicion, posicionConRendimiento } from '../../test/posiciones';
import { TablaRendimiento } from './TablaRendimiento';
import { totalizar } from './totales';

const MENOS = '−';

const fila = (ticker: string) => screen.getByRole('row', { name: new RegExp(`^${ticker}\\b`) });
const total = () => screen.getByRole('row', { name: /^Total/ });

describe('TablaRendimiento', () => {
  it('rentabilidad-twr::Rendimiento por posición con total en pantalla::Filas y total', () => {
    render(
      <TablaRendimiento
        posiciones={[posicionConRendimiento('AAPL', 1000, 200), posicionConRendimiento('NVDA', 2000, -100)]}
      />,
    );

    const aapl = within(fila('AAPL')).getAllByRole('cell').map((c) => c.textContent);
    expect(aapl).toEqual(['Abierta', '1.000,00 USD', '120,00 USD', '+200,00 USD', '+20,00 %']);
    expect(within(fila('NVDA')).getByText(`${MENOS}100,00 USD`)).toBeInTheDocument();
    // Total: +100 USD sobre 3.000 USD de coste → +3,33 %.
    const celdas = within(total()).getAllByRole('cell').map((c) => c.textContent);
    expect(celdas).toEqual(['', '3.000,00 USD', '', '+100,00 USD', '+3,33 %']);
  });

  it('suma en céntimos enteros: 0,1 + 0,2 es exactamente 0,3', () => {
    const totales = totalizar([
      posicionConRendimiento('A', 100, 0.1),
      posicionConRendimiento('B', 100, 0.2),
    ]);

    expect(totales.rendimientoUsd).toBe(0.3);
    expect(totales.coste).toBe(200);
    expect(totales.rendimientoPct).toBeCloseTo(0.15, 10);
  });

  it('rentabilidad-twr::Rendimiento por posición con total en pantalla::Abiertas y cerradas', () => {
    render(
      <TablaRendimiento
        posiciones={[
          posicionConRendimiento('AAPL', 1000, 200),
          posicionConRendimiento('MSFT', 2000, 300, { estado: 'cerrada', precio_venta: 230 }),
        ]}
      />,
    );

    expect(within(fila('AAPL')).getByText('Abierta')).toBeInTheDocument();
    expect(within(fila('MSFT')).getByText('Cerrada')).toBeInTheDocument();
    // La fila Total suma las dos clases: +500 USD sobre 3.000 USD.
    expect(within(total()).getByText('+500,00 USD')).toBeInTheDocument();
    expect(within(total()).getByText('+16,67 %')).toBeInTheDocument();
  });

  it('rentabilidad-twr::Rendimiento por posición con total en pantalla::Posición sin precio fuera del total', () => {
    render(
      <TablaRendimiento
        posiciones={[posicionConRendimiento('AAPL', 1000, 200), posicionConRendimiento('ZZZ', 500, null)]}
      />,
    );

    const motivo = 'precio no disponible: el proveedor no tiene cotizaciones del ticker';
    const guiones = within(fila('ZZZ')).getAllByText(/^—/);
    expect(guiones).toHaveLength(3);
    for (const guion of guiones) {
      expect(guion).toHaveAttribute('title', motivo);
      expect(guion).toHaveAccessibleDescription(motivo);
    }
    // No entra en el total (+200 USD sobre 1.000 USD, sin los 500 USD de la sin precio).
    expect(within(total()).getByText('+200,00 USD')).toBeInTheDocument();
    expect(within(total()).getByText('+20,00 %')).toBeInTheDocument();
    expect(screen.getByText('1 posición sin precio no incluida en el total')).toBeInTheDocument();
  });

  it('el plural de la nota y el total vacío si ninguna tiene precio', () => {
    render(
      <TablaRendimiento
        posiciones={[posicionConRendimiento('A', 500, null), posicionConRendimiento('B', 500, null)]}
      />,
    );

    expect(screen.getByText('2 posiciones sin precio no incluidas en el total')).toBeInTheDocument();
    expect(within(total()).getAllByRole('cell').map((c) => c.textContent)).toEqual(['', '—', '', '—', '—']);
  });

  it('rentabilidad-twr::Rendimiento por posición con total en pantalla::Colores del total', () => {
    const { rerender } = render(<TablaRendimiento posiciones={[posicionConRendimiento('A', 1000, 200)]} />);
    expect(within(total()).getByText('+200,00 USD')).toHaveClass('rendimiento--positivo');
    expect(within(total()).getByText('+20,00 %')).toHaveClass('rendimiento--positivo');

    rerender(<TablaRendimiento posiciones={[posicionConRendimiento('A', 1000, -100)]} />);
    expect(within(total()).getByText(`${MENOS}100,00 USD`)).toHaveClass('rendimiento--negativo');
    expect(within(total()).getByText(`${MENOS}10,00 %`)).toHaveClass('rendimiento--negativo');

    rerender(<TablaRendimiento posiciones={[posicionConRendimiento('A', 1000, 0)]} />);
    expect(within(total()).getAllByText(/^0,00/)[0]).toHaveClass('rendimiento--neutro');
  });

  it('un ticker con marcado se ve como texto y no crea elementos', () => {
    const marcado = '<img src=x onerror=alert(1)>';
    const { container } = render(<TablaRendimiento posiciones={[posicion({ ticker: marcado })]} />);

    expect(screen.getByText(marcado)).toBeInTheDocument();
    expect(container.querySelector('img')).toBeNull();
  });
});
