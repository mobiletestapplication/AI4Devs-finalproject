import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { AvisoLegal } from '../../shared/ui/AvisoLegal';
import { json, PROBLEMA, simularRutas } from '../../test/api';
import { CATALOGO } from '../../test/catalogo';
import { renderConProveedores } from '../../test/vistas';
import type { Historico, Senales } from './api';
import type { CrearGrafico, DatosGrafico } from './graficos';
import { VistaEstrategias } from './VistaEstrategias';


const SENALES: Senales = {
  estrategia: 'rsi',
  parametros: { periodo: 14, sobreventa: 30, sobrecompra: 70 },
  senales: [
    { ticker: 'AAPL', senal: 'Compra', intensidad: 50, valores: { rsi: 15 }, fecha_sesion: '2025-03-07', desde: '2025-03-05' },
    { ticker: 'MSFT', senal: 'Venta', intensidad: 100, valores: { rsi: 85 }, fecha_sesion: '2025-03-07', desde: '2025-02-20' },
  ],
};

const HISTORICO: Historico = {
  estrategia: 'rsi',
  ticker: 'AAPL',
  parametros: { periodo: 14, sobreventa: 30, sobrecompra: 70 },
  serie: [
    { fecha: '2025-03-06', cierre: 100, valores: { rsi: 25 }, senal: 'Compra', intensidad: 16 },
    { fecha: '2025-03-07', cierre: 101, valores: { rsi: 80 }, senal: 'Venta', intensidad: 33 },
  ],
  cambios: [{ fecha: '2025-03-07', senal: 'Venta' }],
};

function montar(rutas: Parameters<typeof simularRutas>[0] = {}) {
  const grafico: DatosGrafico[] = [];
  const crear: CrearGrafico = (_, datos) => {
    grafico.push(datos);
    return { destruir: () => undefined };
  };
  const simulado = simularRutas({
    '/api/estrategias': () => json(CATALOGO),
    '/api/estrategias/rsi/senales': () => json(SENALES),
    '/api/estrategias/rsi/senales/AAPL/historico': () => json(HISTORICO),
    ...rutas,
  });
  const usuario = userEvent.setup({ applyAccept: false });
  renderConProveedores(
    <>
      <AvisoLegal />
      <VistaEstrategias crearGrafico={crear} />
    </>,
  );
  return { usuario, simulado, grafico };
}

afterEach(() => vi.unstubAllGlobals());

describe('VistaEstrategias', () => {
  it('muestra el selector con los valores por defecto y una fila por ticker', async () => {
    montar();

    expect(await screen.findByRole('row', { name: /^AAPL/ })).toBeInTheDocument();
    expect(screen.getByRole('row', { name: /^MSFT/ })).toBeInTheDocument();
    expect(screen.getByLabelText('Periodo')).toHaveValue(14);
  });

  it('estrategias-indicador::Tabla y gráfico de señales en pantalla::Detalle de un ticker', async () => {
    const { usuario, simulado, grafico } = montar();
    await screen.findByRole('row', { name: /^AAPL/ });

    await usuario.click(screen.getByRole('button', { name: 'AAPL' }));

    expect(await screen.findByRole('img', { name: /Gráfico de AAPL/ })).toBeInTheDocument();
    const urls = simulado.mock.calls.map(([u]) => u as string);
    expect(urls).toContain('/api/estrategias/rsi/senales/AAPL/historico');
    expect(grafico).toHaveLength(1);
    expect(grafico[0]?.precio.map((p) => p.valor)).toEqual([100, 101]);
    expect(grafico[0]?.marcas).toEqual([{ fecha: '2025-03-07', senal: 'Venta' }]);
    expect(grafico[0]?.niveles.map((n) => n.valor)).toEqual([30, 70]);
  });

  it('estrategias-indicador::Tabla y gráfico de señales en pantalla::Aviso legal', async () => {
    montar();
    await screen.findByRole('row', { name: /^AAPL/ });

    expect(screen.getByRole('note')).toHaveTextContent(
      'Las señales son orientativas y no constituyen asesoramiento financiero',
    );
  });

  it('sin cartera (409) remite a la pestaña Cartera', async () => {
    montar({
      '/api/estrategias/rsi/senales': () =>
        json({ title: 'Conflicto', detail: 'no hay cartera importada' }, 409, PROBLEMA),
    });

    expect(await screen.findByText(/Carga tu fichero de posiciones desde la pestaña Cartera/)).toBeInTheDocument();
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
  });

  it('con el proveedor caído (503) ofrece reintentar', async () => {
    let caido = true;
    const { usuario } = montar({
      '/api/estrategias/rsi/senales': () =>
        caido ? json({ title: 'No disponible' }, 503, PROBLEMA) : json(SENALES),
    });
    const alerta = await screen.findByRole('alert');
    expect(alerta).toHaveTextContent('Los datos de mercado no están disponibles');

    caido = false;
    await usuario.click(within(alerta).getByRole('button', { name: 'Reintentar' }));

    expect(await screen.findByRole('row', { name: /^AAPL/ })).toBeInTheDocument();
  });

  it('un 400 de la API se pinta junto al campo del parámetro', async () => {
    montar({
      '/api/estrategias/rsi/senales': () =>
        json(
          {
            title: 'Petición no válida',
            errores: [{ ubicacion: 'consulta', campo: 'periodo', motivo: 'debe estar entre 2 y 100' }],
          },
          400,
          PROBLEMA,
        ),
    });

    const campo = await screen.findByLabelText('Periodo');

    await waitFor(() => expect(campo).toHaveAttribute('aria-invalid', 'true'));
    expect(screen.getByText('debe estar entre 2 y 100')).toBeInTheDocument();
  });

  it('un error del catálogo o del histórico se avisa sin romper la vista', async () => {
    const { usuario } = montar({
      '/api/estrategias/rsi/senales/AAPL/historico': () => json({ title: 'Error' }, 500, PROBLEMA),
    });
    await screen.findByRole('row', { name: /^AAPL/ });

    await usuario.click(screen.getByRole('button', { name: 'AAPL' }));

    expect(await screen.findByText(/No se ha podido cargar el histórico de AAPL/)).toBeInTheDocument();
  });

  it('cambiar de estrategia pide las señales de la nueva con sus valores por defecto', async () => {
    const { usuario, simulado } = montar({
      '/api/estrategias/cruce-medias/senales': () => json({ ...SENALES, estrategia: 'cruce-medias' }),
    });
    await screen.findByRole('row', { name: /^AAPL/ });

    await usuario.selectOptions(screen.getByLabelText('Estrategia'), 'cruce-medias');

    await waitFor(() =>
      expect(simulado.mock.calls.map(([u]) => u as string)).toContain(
        '/api/estrategias/cruce-medias/senales?media_corta=50&media_larga=200',
      ),
    );
  });
});
