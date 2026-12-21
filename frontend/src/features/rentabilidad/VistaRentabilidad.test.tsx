import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { json, PROBLEMA, simularRutas } from '../../test/api';
import { posicionConRendimiento } from '../../test/posiciones';
import { renderConProveedores } from '../../test/vistas';
import type { Twr } from './api';
import { VistaRentabilidad } from './VistaRentabilidad';


function twr(acumulada: number): Twr {
  return {
    fecha_inicio: '2025-03-03',
    fecha_fin: '2025-03-04',
    twr_acumulada: acumulada,
    twr_anualizada: null,
    motivo_no_aplicable: 'periodo inferior a un año',
    indice: { ticker: 'SPY', twr_acumulada: 0.1, twr_anualizada: null, diferencia_acumulada: acumulada - 0.1, diferencia_anualizada: null },
    motivo_indice: null,
    curva: [
      { fecha: '2025-03-03', valor: 110 },
      { fecha: '2025-03-04', valor: 100 * (1 + acumulada) },
    ],
    curva_indice: [
      { fecha: '2025-03-03', valor: 105 },
      { fecha: '2025-03-04', valor: 110 },
    ],
    mensual: [
      { periodo: '2025-03', twr: acumulada, twr_indice: 0.1, diferencia: acumulada - 0.1, parcial: true, sin_inversion: false },
    ],
    semanal: [
      { periodo: '2025-W10', twr: acumulada, twr_indice: 0.1, diferencia: acumulada - 0.1, parcial: true, sin_inversion: false },
    ],
  };
}

const POSICIONES = [posicionConRendimiento('AAPL', 1000, 200), posicionConRendimiento('NVDA', 2000, -100)];

afterEach(() => vi.unstubAllGlobals());

describe('VistaRentabilidad', () => {
  it('compone la tabla con su total, el panel, las curvas y los periodos', async () => {
    simularRutas({
      '/api/cartera/posiciones': () => json(POSICIONES),
      '/api/cartera/rentabilidad/twr': () => json(twr(0.21)),
    });

    renderConProveedores(<VistaRentabilidad />);

    expect(await screen.findByRole('row', { name: /^Total/ })).toBeInTheDocument();
    expect(await screen.findByText('SPY: 10,00 %')).toBeInTheDocument();
    expect(screen.getByRole('img', { name: /Curvas base 100/ })).toBeInTheDocument();
    expect(screen.getByRole('radio', { name: 'Mensual' })).toBeChecked();
    expect(screen.getByRole('heading', { level: 2, name: 'Rentabilidad' })).toBeInTheDocument();
  });

  it('rentabilidad-twr::Rendimiento por posición con total en pantalla::Sin cartera en la vista de rentabilidad', async () => {
    simularRutas({
      '/api/cartera/posiciones': () => json([]),
      '/api/cartera/rentabilidad/twr': () => json({ title: 'Conflicto' }, 409, PROBLEMA),
    });

    renderConProveedores(<VistaRentabilidad />);

    expect(await screen.findByText(/Carga tu fichero de posiciones desde la pestaña Cartera/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    expect(screen.queryByText('TWR acumulada')).not.toBeInTheDocument();
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Actualización tras importar', async () => {
    let actual = twr(0.21);
    simularRutas({
      '/api/cartera/posiciones': () => json(POSICIONES),
      '/api/cartera/rentabilidad/twr': () => json(actual),
    });
    const { cliente } = renderConProveedores(<VistaRentabilidad />);
    await waitFor(() => expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('21,00 %'));

    // Una importación correcta invalida todo lo que cuelga de ['cartera'].
    actual = twr(0.5);
    await act(() => cliente.invalidateQueries({ queryKey: CLAVE_CARTERA }));

    await waitFor(() => expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('50,00 %'));
  });

  it('con el proveedor caído (503) ofrece reintentar y el resto de la vista sigue', async () => {
    let caido = true;
    simularRutas({
      '/api/cartera/posiciones': () => json(POSICIONES),
      '/api/cartera/rentabilidad/twr': () => (caido ? json({ title: 'No disponible' }, 503, PROBLEMA) : json(twr(0.21))),
    });
    const usuario = userEvent.setup();
    renderConProveedores(<VistaRentabilidad />);
    const alerta = await screen.findByRole('alert');
    expect(alerta).toHaveTextContent('Los datos de mercado no están disponibles');
    expect(screen.getByRole('row', { name: /^Total/ })).toBeInTheDocument();

    caido = false;
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findByText('SPY: 10,00 %')).toBeInTheDocument();
  });

  it('un 422 por tickers sin histórico se explica', async () => {
    simularRutas({
      '/api/cartera/posiciones': () => json(POSICIONES),
      '/api/cartera/rentabilidad/twr': () => json({ title: 'Tickers sin histórico' }, 422, PROBLEMA),
    });

    renderConProveedores(<VistaRentabilidad />);

    expect(await screen.findByText(/no tiene precios históricos de algún ticker/)).toBeInTheDocument();
  });
});
