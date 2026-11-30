import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import type { PeriodoTwr, PuntoCurva } from './api';
import { unirCurvas } from './curvas';
import { GraficoCurvas } from './GraficoCurvas';
import { PeriodosTwr } from './PeriodosTwr';

const MENOS = '−';

const CURVA: PuntoCurva[] = [
  { fecha: '2025-03-03', valor: 110 },
  { fecha: '2025-03-04', valor: 121 },
];
const CURVA_INDICE: PuntoCurva[] = [
  { fecha: '2025-03-03', valor: 105 },
  { fecha: '2025-03-04', valor: 110 },
];

function periodo(parcial: Partial<PeriodoTwr> & { periodo: string }): PeriodoTwr {
  return { twr: 0.03, twr_indice: 0.01, diferencia: 0.02, parcial: false, sin_inversion: false, ...parcial };
}

const MENSUAL: PeriodoTwr[] = [
  periodo({ periodo: '2025-01', twr: 0.03, twr_indice: 0.01, diferencia: 0.02, parcial: true }),
  periodo({ periodo: '2025-02', twr: -0.02, twr_indice: 0.04, diferencia: -0.06 }),
  periodo({ periodo: '2025-03', twr: null, twr_indice: null, diferencia: null, sin_inversion: true }),
];
const SEMANAL: PeriodoTwr[] = [
  periodo({ periodo: '2025-W01' }),
  periodo({ periodo: '2025-W02' }),
  periodo({ periodo: '2025-W03' }),
  periodo({ periodo: '2025-W04', parcial: true }),
];

describe('GraficoCurvas', () => {
  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Curvas de la cartera y del índice', () => {
    const { container } = render(<GraficoCurvas curva={CURVA} curvaIndice={CURVA_INDICE} ticker="SPY" />);

    expect(screen.getByRole('img')).toHaveAccessibleName(
      'Curvas base 100 de la cartera y de SPY: la cartera termina en 121,00 y SPY en 110,00',
    );
    // Distinguibles por leyenda y por trazo: la del índice es discontinua.
    const leyenda = container.querySelector('.recharts-legend-wrapper');
    expect(leyenda).toHaveTextContent('Cartera');
    expect(leyenda).toHaveTextContent('SPY');
    const lineas = [...container.querySelectorAll('.recharts-line-curve')];
    expect(lineas).toHaveLength(2);
    expect(lineas[0]).not.toHaveAttribute('stroke-dasharray');
    expect(lineas[1]).toHaveAttribute('stroke-dasharray', '6 4');
    expect(lineas[0]?.getAttribute('stroke')).not.toBe(lineas[1]?.getAttribute('stroke'));
  });

  it('sin curva del índice dibuja solo la de la cartera', () => {
    const { container } = render(<GraficoCurvas curva={CURVA} curvaIndice={null} ticker={null} />);

    expect(container.querySelectorAll('.recharts-line-curve')).toHaveLength(1);
    expect(screen.getByRole('img')).toHaveAccessibleName(
      'Curvas base 100 de la cartera: la cartera termina en 121,00',
    );
  });

  it('une las curvas por fecha y tolera un índice con menos puntos', () => {
    expect(unirCurvas(CURVA, [{ fecha: '2025-03-04', valor: 110 }])).toEqual([
      { fecha: '2025-03-03', cartera: 110 },
      { fecha: '2025-03-04', cartera: 121, indice: 110 },
    ]);
    expect(unirCurvas([], null)).toEqual([]);
  });

  it('sin datos tiene un nombre accesible', () => {
    render(<GraficoCurvas curva={[]} curvaIndice={null} ticker={null} />);

    expect(screen.getByRole('img')).toHaveAccessibleName('Curva base 100 de la cartera sin datos');
  });
});

describe('PeriodosTwr', () => {
  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Cambio de granularidad', async () => {
    const usuario = userEvent.setup();
    render(<PeriodosTwr mensual={MENSUAL} semanal={SEMANAL} tickerIndice="SPY" />);

    expect(screen.getAllByRole('row')).toHaveLength(1 + MENSUAL.length);
    expect(screen.getByRole('radio', { name: 'Mensual' })).toBeChecked();

    await usuario.click(screen.getByRole('radio', { name: 'Semanal' }));

    expect(screen.getAllByRole('row')).toHaveLength(1 + SEMANAL.length);
    expect(screen.getByRole('row', { name: /^2025-W01/ })).toBeInTheDocument();
    expect(screen.queryByRole('row', { name: /^2025-01\b/ })).not.toBeInTheDocument();
    expect(screen.getByRole('img')).toHaveAccessibleName(/TWR semanal con 4 periodos/);
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Valores positivos, negativos y parciales', () => {
    const { container } = render(<PeriodosTwr mensual={MENSUAL} semanal={SEMANAL} tickerIndice="SPY" />);

    const barras = [...container.querySelectorAll('.recharts-bar-rectangle path')];
    // Dos barras (el periodo sin inversión no la tiene): una parcial con trama y otra negativa en rojo.
    expect(barras).toHaveLength(2);
    expect(barras[0]?.getAttribute('fill')).toBe('url(#trama-parcial)');
    expect(barras[1]?.getAttribute('fill')).toBe('#9c2a1d');
    expect(container.querySelector('pattern#trama-parcial')).not.toBeNull();
    expect(screen.getByText(/Trama: periodo parcial/)).toBeInTheDocument();
    // La tabla lleva el valor con signo, el color y la marca de parcial y de sin inversión.
    const enero = screen.getByRole('row', { name: /^2025-01\b/ });
    expect(within(enero).getByText('3,00 %')).toHaveClass('rendimiento--positivo');
    expect(within(enero).getByText('parcial')).toBeInTheDocument();
    const febrero = screen.getByRole('row', { name: /^2025-02\b/ });
    expect(within(febrero).getByText(`${MENOS}2,00 %`)).toHaveClass('rendimiento--negativo');
    expect(within(screen.getByRole('row', { name: /^2025-03\b/ })).getByText('sin inversión')).toBeInTheDocument();
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Curvas de la cartera y del índice', () => {
    render(<PeriodosTwr mensual={MENSUAL} semanal={SEMANAL} tickerIndice="SPY" />);

    // La tabla incluye las columnas del índice y de la diferencia.
    expect(screen.getByRole('columnheader', { name: 'SPY' })).toBeInTheDocument();
    expect(screen.getByRole('columnheader', { name: 'Diferencia' })).toBeInTheDocument();
    const febrero = screen.getByRole('row', { name: /^2025-02\b/ });
    expect(within(febrero).getByText('4,00 %')).toBeInTheDocument();
    expect(within(febrero).getByText(`${MENOS}6,00 pp`)).toHaveClass('rendimiento--negativo');
  });

  it('sin índice no hay columnas del índice ni de la diferencia', () => {
    render(<PeriodosTwr mensual={MENSUAL} semanal={SEMANAL} tickerIndice={null} />);

    expect(screen.queryByRole('columnheader', { name: 'Diferencia' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('columnheader').map((c) => c.textContent)).toEqual(['Periodo', 'TWR', 'Estado']);
  });
});
