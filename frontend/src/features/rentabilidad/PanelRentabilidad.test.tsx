import { render, screen } from '@testing-library/react';

import type { Twr } from './api';
import { PanelRentabilidad } from './PanelRentabilidad';

const MENOS = '−';

function twr(parcial: Partial<Twr> = {}): Twr {
  return {
    fecha_inicio: '2024-03-15',
    fecha_fin: '2026-03-14',
    twr_acumulada: 0.21,
    twr_anualizada: 0.1,
    motivo_no_aplicable: null,
    indice: {
      ticker: 'SPY',
      twr_acumulada: 0.1,
      twr_anualizada: 0.05,
      diferencia_acumulada: 0.11,
      diferencia_anualizada: 0.05,
    },
    motivo_indice: null,
    curva: [],
    curva_indice: [],
    mensual: [],
    semanal: [],
    ...parcial,
  };
}

describe('PanelRentabilidad', () => {
  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Indicadores principales', () => {
    render(<PanelRentabilidad twr={twr()} />);

    expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('21,00 %');
    expect(screen.getByText('TWR anualizada').nextElementSibling).toHaveTextContent('10,00 %');
    expect(screen.getByText('2024-03-15 a 2026-03-14')).toBeInTheDocument();
    expect(screen.getByText('¿Qué mide la TWR?')).toBeInTheDocument();
    expect(screen.getByText(/sin que le afecten el momento ni el importe/)).toBeInTheDocument();
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Anualizada no aplicable', () => {
    render(<PanelRentabilidad twr={twr({ twr_anualizada: null, motivo_no_aplicable: 'periodo inferior a un año' })} />);

    expect(screen.getByText('TWR anualizada').nextElementSibling).toHaveTextContent(
      'No aplicable (periodo inferior a un año)',
    );
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Comparación con el índice', () => {
    const { rerender } = render(<PanelRentabilidad twr={twr()} />);

    expect(screen.getByText('SPY: 10,00 %')).toBeInTheDocument();
    const diferencia = screen.getByLabelText('Diferencia frente a SPY: +11,00 pp');
    expect(diferencia).toHaveTextContent('+11,00 pp');
    expect(diferencia).toHaveClass('rendimiento--positivo');
    expect(screen.getByText(/Rendimiento del índice en el periodo y diferencia de la cartera frente a él/)).toBeVisible();

    rerender(
      <PanelRentabilidad
        twr={twr({
          twr_acumulada: 0.05,
          indice: { ticker: 'SPY', twr_acumulada: 0.1, twr_anualizada: null, diferencia_acumulada: -0.05, diferencia_anualizada: null },
        })}
      />,
    );
    const negativa = screen.getByLabelText(`Diferencia frente a SPY: ${MENOS}5,00 pp`);
    expect(negativa).toHaveClass('rendimiento--negativo');
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Índice no disponible en pantalla', () => {
    render(
      <PanelRentabilidad
        twr={twr({ indice: null, curva_indice: null, motivo_indice: 'datos del índice de referencia no disponibles' })}
      />,
    );

    expect(screen.getByText('Índice de referencia no disponible')).toBeInTheDocument();
    expect(screen.queryByText(/^SPY:/)).not.toBeInTheDocument();
    // La TWR de la cartera se muestra con normalidad.
    expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('21,00 %');
  });

  it('una TWR negativa lleva el signo menos y el color de la baja', () => {
    render(<PanelRentabilidad twr={twr({ twr_acumulada: -0.034 })} />);

    const valor = screen.getByText(`${MENOS}3,40 %`);
    expect(valor).toHaveClass('rendimiento--negativo');
  });
});
