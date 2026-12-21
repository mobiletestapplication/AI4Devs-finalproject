import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { CLAVE_CARTERA } from '../../shared/api/claves';
import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import { json, PROBLEMA } from '../../test/api';
import { CATALOGO } from '../../test/catalogo';
import { operacion, recomendaciones, venta } from '../../test/recomendaciones';
import { renderConProveedores } from '../../test/vistas';
import type { Recomendaciones } from './api';
import { VistaRecomendaciones } from './VistaRecomendaciones';

afterEach(() => vi.unstubAllGlobals());

type Respuesta = (url: URL) => Response;

/** Un `fetch` con el catálogo y una función que responde a `/api/recomendaciones`. */
function simular(responder: Respuesta) {
  const simulado = vi.fn((url: string) => {
    if (url.startsWith('/api/estrategias')) return Promise.resolve(json(CATALOGO));
    return Promise.resolve(responder(new URL(url, 'http://localhost')));
  });
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

const peticiones = (simulado: ReturnType<typeof simular>) =>
  simulado.mock.calls
    .map(([url]) => new URL(String(url), 'http://localhost'))
    .filter((u) => u.pathname === '/api/recomendaciones');

function CambiarEstrategia() {
  const { elegir } = useEstrategiaSeleccionada();
  return (
    <button type="button" onClick={() => elegir('cruce-medias', {})}>
      Elegir cruce de medias
    </button>
  );
}

const fijo = (datos: Recomendaciones): Respuesta => () => json(datos);

describe('VistaRecomendaciones', () => {
  it('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Lista de operaciones', async () => {
    simular(fijo(recomendaciones([operacion(), venta()])));
    renderConProveedores(<VistaRecomendaciones />);

    const lista = await screen.findByRole('list', { name: 'Operaciones recomendadas' });

    const [compra, ventaFila] = within(lista).getAllByRole('listitem');
    expect(screen.getByRole('heading', { level: 1, name: 'Recomendaciones' })).toBeInTheDocument();
    const c = within(compra as HTMLElement);
    expect(c.getByText('AAPL')).toBeInTheDocument();
    expect(c.getByText('Comprar')).toHaveClass('rec__etiqueta--comprar');
    expect(c.getByRole('meter', { name: 'Intensidad de AAPL' })).toHaveAttribute('value', '26.67');
    expect(c.getByText('100,00 USD')).toBeInTheDocument();
    expect(c.getByText('RSI(14) = 22, por debajo de 30')).toBeInTheDocument();
    expect(c.getByText('96,00 USD')).toBeInTheDocument();
    expect(c.getByText('106,00 USD')).toBeInTheDocument();
    const v = within(ventaFila as HTMLElement);
    expect(v.getByText('Vender')).toHaveClass('rec__etiqueta--vender');
    expect(v.getByText('15 acciones')).toBeInTheDocument();
    expect(v.queryByText('Stop-loss')).not.toBeInTheDocument();
    expect(v.queryByText('Objetivo')).not.toBeInTheDocument();
  });

  it('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Cambio de estrategia', async () => {
    const simulado = simular((url) =>
      json(
        url.searchParams.get('estrategia') === 'cruce-medias'
          ? recomendaciones([venta({ motivo: 'SMA(50) = 98, por debajo de SMA(200) = 101' })], {
              estrategia: 'cruce-medias',
            })
          : recomendaciones(),
      ),
    );
    renderConProveedores(
      <>
        <VistaRecomendaciones />
        <CambiarEstrategia />
      </>,
    );
    await screen.findByText(/Estrategia aplicada: RSI de Wilder/);

    await userEvent.setup().click(screen.getByRole('button', { name: 'Elegir cruce de medias' }));

    expect(await screen.findByText(/Estrategia aplicada: Cruce de medias/)).toBeInTheDocument();
    expect(await screen.findByText('SMA(50) = 98, por debajo de SMA(200) = 101')).toBeInTheDocument();
    expect(peticiones(simulado).map((u) => u.searchParams.get('estrategia'))).toEqual([
      'rsi',
      'cruce-medias',
    ]);
  });

  it('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Menos de 10 operaciones', async () => {
    simular(fijo(recomendaciones([operacion(), venta(), operacion({ ticker: 'TSLA' })])));
    renderConProveedores(<VistaRecomendaciones />);

    await screen.findByRole('list', { name: 'Operaciones recomendadas' });

    expect(screen.getAllByRole('listitem')).toHaveLength(3);
    expect(
      screen.getByText(/Solo hay 3 operaciones: el resto de tickers tiene señal Mantener o sin datos suficientes/),
    ).toBeInTheDocument();
  });

  it('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Ninguna operación', async () => {
    simular(fijo(recomendaciones([])));
    renderConProveedores(<VistaRecomendaciones />);

    expect(
      await screen.findByText('No hay operaciones recomendadas para esta estrategia hoy.'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('list')).not.toBeInTheDocument();
  });

  it('con el filtro de recientes y sin resultados no dice que la estrategia no tenga operaciones', async () => {
    simular((url) =>
      json(url.searchParams.get('antiguedad_max') ? recomendaciones([]) : recomendaciones()),
    );
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');

    await userEvent.setup().click(screen.getByRole('checkbox', { name: 'Solo señales recientes' }));

    expect(
      await screen.findByText(/No hay señales recientes para esta estrategia\. Desmarca «Solo señales recientes»/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/para esta estrategia hoy/)).not.toBeInTheDocument();
  });

  it('operaciones-recomendadas::Panel de operaciones recomendadas en pantalla::Aviso fiscal visible', async () => {
    simular(
      fijo(
        recomendaciones([
          venta({ aviso_fiscal: { pasa_a_long_term_desde: '2025-11-16' } }),
          venta({ ticker: 'NVDA', intensidad: 40 }),
        ]),
      ),
    );
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');

    const icono = screen.getByRole('button', { name: 'Aviso fiscal de MSFT' });
    expect(icono).toHaveAttribute('title', expect.stringContaining('2025-11-16'));
    expect(screen.queryByRole('button', { name: 'Aviso fiscal de NVDA' })).not.toBeInTheDocument();
    const texto = screen.getByText('Una posición con ganancia pasaría a Long-Term a partir del 2025-11-16');
    expect(icono).toHaveAttribute('aria-controls', texto.id);
    expect(texto).not.toBeVisible();
    await userEvent.setup().click(icono);

    expect(texto).toBeVisible();
    expect(icono).toHaveAttribute('aria-expanded', 'true');
  });

  it('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Compra con cantidad', async () => {
    simular(fijo(recomendaciones([operacion()])));
    renderConProveedores(<VistaRecomendaciones />);

    expect(await screen.findByText(/25 acciones · 2\.500 USD \(25,00 % de la cartera\)/)).toBeInTheDocument();
    expect(
      screen.getByText('Si salta el stop-loss, la pérdida sería de hasta el 1 % de la cartera'),
    ).toBeInTheDocument();
  });

  it('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Cambio del riesgo', async () => {
    const simulado = simular((url) => {
      const riesgo = Number(url.searchParams.get('riesgo'));
      return json(
        recomendaciones(
          [operacion({ cantidad_sugerida: 25 * riesgo, capital_necesario: 2500 * riesgo, peso_cartera: 0.25 * riesgo })],
          { riesgo },
        ),
      );
    });
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByText(/25 acciones/);
    const usuario = userEvent.setup();
    const campo = screen.getByLabelText(/Riesgo por operación/);

    await usuario.clear(campo);
    await usuario.type(campo, '2');

    expect(await screen.findByText(/50 acciones/)).toBeInTheDocument();
    expect(screen.getByText('Si salta el stop-loss, la pérdida sería de hasta el 2 % de la cartera')).toBeInTheDocument();
    const antes = peticiones(simulado).length;

    await usuario.clear(campo);
    await usuario.type(campo, '10');

    expect(screen.getByRole('alert')).toHaveTextContent('El riesgo debe estar entre 0,1 y 5');
    expect(campo).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByText('Mostrando los resultados con un riesgo del 2 %.')).toBeInTheDocument();
    await new Promise((r) => setTimeout(r, 600)); // más que la espera antes de pedir
    // "10" no es válido: no se pide, y la lista sigue siendo la del último riesgo válido.
    expect(peticiones(simulado).map((u) => u.searchParams.get('riesgo'))).not.toContain('10');
    expect(peticiones(simulado).length).toBe(antes);
    expect(screen.getByText(/50 acciones/)).toBeInTheDocument();
  });

  it('espera a que se termine de escribir el riesgo antes de pedir las operaciones', async () => {
    const simulado = simular(fijo(recomendaciones()));
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');
    const campo = screen.getByLabelText(/Riesgo por operación/);
    const usuario = userEvent.setup();

    await usuario.clear(campo);
    await usuario.type(campo, '2,5');

    await waitFor(() =>
      expect(peticiones(simulado).map((u) => u.searchParams.get('riesgo'))).toEqual(['1', '2.5']),
    );
  });

  it('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Señales recientes', async () => {
    const simulado = simular((url) =>
      json(
        url.searchParams.get('antiguedad_max') === '5'
          ? recomendaciones([operacion()], { antiguedad_max: 5 })
          : recomendaciones([operacion({ nueva: false, antiguedad_sesiones: 30 }), venta()]),
      ),
    );
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');
    expect(screen.queryByText('Nueva')).not.toBeInTheDocument();

    await userEvent.setup().click(screen.getByRole('checkbox', { name: 'Solo señales recientes' }));

    await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(1));
    expect(screen.getByText('Nueva')).toBeInTheDocument();
    expect(peticiones(simulado).at(-1)?.searchParams.get('antiguedad_max')).toBe('5');
  });

  it('operaciones-recomendadas::Cantidad, antigüedad y avisos en pantalla::Aviso de wash sale visible', async () => {
    simular(
      fijo(
        recomendaciones([
          operacion({ ticker: 'TSLA', aviso_wash_sale: { fecha_venta: '2025-03-03', sin_efecto_desde: '2025-04-03' } }),
          operacion({ ticker: 'AAPL' }),
        ]),
      ),
    );
    renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');

    const icono = screen.getByRole('button', { name: 'Aviso de wash sale de TSLA' });
    expect(screen.queryByRole('button', { name: 'Aviso de wash sale de AAPL' })).not.toBeInTheDocument();
    const texto = screen.getByText(
      'Venta con pérdida el 2025-03-03; la compra ya no afectaría a partir del 2025-04-03',
    );
    expect(texto).not.toBeVisible();
    await userEvent.setup().click(icono);

    expect(texto).toBeVisible();
  });

  it('muestra la sesión usada, el aviso legal y la antigüedad de cada señal', async () => {
    simular(fijo(recomendaciones([operacion({ antiguedad_sesiones: 0 }), venta()])));
    renderConProveedores(<VistaRecomendaciones />);

    expect(await screen.findByText(/Sesión usada: 2025-03-20/)).toBeInTheDocument();
    expect(screen.getByText('Las operaciones recomendadas no constituyen asesoramiento financiero')).toBeInTheDocument();
    expect(screen.getByText('Señal de hoy')).toBeInTheDocument();
    expect(screen.getByText('Señal de hace 30 sesiones')).toBeInTheDocument();
  });

  it('una compra sin riesgo suficiente muestra 0 acciones con su motivo', async () => {
    simular(
      fijo(
        recomendaciones([
          operacion({
            cantidad_sugerida: 0,
            capital_necesario: 0,
            peso_cartera: 0,
            motivo_cantidad: 'el riesgo permitido no alcanza para una acción',
          }),
        ]),
      ),
    );
    renderConProveedores(<VistaRecomendaciones />);

    expect(
      await screen.findByText('0 acciones · el riesgo permitido no alcanza para una acción'),
    ).toBeInTheDocument();
  });

  it('sin cartera (409) invita a cargarla y con el proveedor caído (503) permite reintentar', async () => {
    let caido = false;
    const simulado = simular(() =>
      caido
        ? json({ title: 'x', status: 503 }, 503, { ...PROBLEMA, 'retry-after': '60' })
        : json({ title: 'x', status: 409, detail: 'no hay cartera importada' }, 409, PROBLEMA),
    );
    renderConProveedores(<VistaRecomendaciones />);
    expect(await screen.findByText(/No hay cartera importada/)).toBeInTheDocument();
    expect(screen.queryByRole('list')).not.toBeInTheDocument();

    caido = true;
    const usuario = userEvent.setup();
    await usuario.click(screen.getByRole('checkbox', { name: 'Solo señales recientes' }));

    const alerta = await screen.findByRole('alert');
    expect(alerta).toHaveTextContent('Los datos de mercado no están disponibles.');
    caido = false;
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }));
    await waitFor(() => expect(peticiones(simulado).length).toBeGreaterThanOrEqual(3));
  });

  it('una importación invalida las recomendaciones y se piden de nuevo', async () => {
    const simulado = simular(fijo(recomendaciones()));
    const { cliente } = renderConProveedores(<VistaRecomendaciones />);
    await screen.findByRole('list');
    expect(peticiones(simulado)).toHaveLength(1);

    await act(async () => {
      await cliente.invalidateQueries({ queryKey: CLAVE_CARTERA });
    });

    await waitFor(() => expect(peticiones(simulado)).toHaveLength(2));
  });
});
