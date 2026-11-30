import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { json, simularRutas } from '../test/api';
import { posicion } from '../test/posiciones';
import { CATALOGO } from '../test/catalogo';
import { clienteDePrueba } from '../test/consultas';
import { App } from './App';

const PESTANAS = ['Cartera', 'Rentabilidad', 'Estrategias', 'Backtesting', 'Recomendaciones'];

function simularApi() {
  simularRutas({
    '/api/cartera/posiciones': () => json([]),
    '/api/estrategias/rsi/senales': () => json({ estrategia: 'rsi', parametros: {}, senales: [] }),
    '/api/estrategias': () => json(CATALOGO),
  });
}

async function abrir(hash = '') {
  window.location.hash = hash;
  simularApi();
  render(<App cliente={clienteDePrueba()} />);
  await screen.findByRole('tablist');
}

const pestanas = () => within(screen.getByRole('tablist')).getAllByRole('tab');
const pestana = (nombre: string) => screen.getByRole('tab', { name: nombre });

afterEach(() => {
  vi.unstubAllGlobals();
  window.location.hash = '';
});

describe('App', () => {
  it('navegacion-dashboard::Pestañas del dashboard::Pestañas bajo el aviso legal', async () => {
    await abrir();

    const cabecera = screen.getByRole('banner');
    expect(within(cabecera).getByText('trAIde')).toBeInTheDocument();
    expect(within(cabecera).queryByRole('tab')).not.toBeInTheDocument();
    const aviso = screen.getByRole('note');
    expect(aviso).toHaveTextContent(
      'Las señales son orientativas y no constituyen asesoramiento financiero',
    );
    const lista = screen.getByRole('tablist');
    // El aviso va justo antes de las pestañas.
    expect(aviso.compareDocumentPosition(lista.closest('nav') ?? lista)).toBe(
      Node.DOCUMENT_POSITION_FOLLOWING,
    );
    expect(aviso.nextElementSibling).toBe(lista.closest('nav'));
    expect(pestanas().map((p) => p.textContent)).toEqual(PESTANAS);
    expect(pestana('Cartera')).toHaveAttribute('aria-selected', 'true');
    expect(screen.getByRole('heading', { level: 1, name: 'Importar la cartera' })).toBeInTheDocument();
    expect(screen.getByLabelText('Seleccionar fichero')).toBeInTheDocument();
  });

  it('navegacion-dashboard::Pestañas del dashboard::Una vista por pestaña', async () => {
    const usuario = userEvent.setup();
    await abrir();
    const aviso = screen.getByRole('note');

    await usuario.click(pestana('Rentabilidad'));

    // La vista se carga al abrirla (code splitting): se espera a su título.
    expect(await screen.findByRole('heading', { level: 2, name: 'Rentabilidad' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Importar la cartera' })).not.toBeInTheDocument();
    expect(screen.queryByLabelText('Seleccionar fichero')).not.toBeInTheDocument();
    expect(pestana('Rentabilidad')).toHaveAttribute('aria-selected', 'true');
    expect(pestana('Cartera')).toHaveAttribute('aria-selected', 'false');
    expect(screen.getByRole('tabpanel')).toHaveAccessibleName('Rentabilidad');
    // Sin recargar: el mismo nodo del aviso sigue en la página.
    expect(screen.getByRole('note')).toBe(aviso);
  });

  it('navegacion-dashboard::Cambio de pestaña::Navegación con el teclado', async () => {
    const usuario = userEvent.setup();
    await abrir();
    pestana('Cartera').focus();

    await usuario.keyboard('{ArrowRight}');
    expect(pestana('Rentabilidad')).toHaveFocus();
    expect(pestana('Rentabilidad')).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByRole('heading', { level: 2, name: 'Rentabilidad' })).toBeInTheDocument();

    await usuario.keyboard('{End}');
    expect(pestana('Recomendaciones')).toHaveFocus();
    await usuario.keyboard('{ArrowRight}');
    expect(pestana('Cartera')).toHaveFocus();
    await usuario.keyboard('{ArrowLeft}');
    expect(pestana('Recomendaciones')).toHaveFocus();
    await usuario.keyboard('{Home}');
    expect(pestana('Cartera')).toHaveFocus();
    expect(pestana('Cartera')).toHaveAttribute('aria-selected', 'true');
  });

  it('solo la pestaña activa está en el orden de Tab', async () => {
    await abrir();

    expect(pestanas().map((p) => p.getAttribute('tabindex'))).toEqual(['0', '-1', '-1', '-1', '-1']);
  });

  it('navegacion-dashboard::Cambio de pestaña::Enlace directo y botón Atrás', async () => {
    const usuario = userEvent.setup();
    await abrir('#/estrategias');
    expect(pestana('Estrategias')).toHaveAttribute('aria-selected', 'true');
    expect(await screen.findByRole('heading', { level: 2, name: 'Estrategias' })).toBeInTheDocument();

    await usuario.click(pestana('Backtesting'));
    expect(pestana('Backtesting')).toHaveAttribute('aria-selected', 'true');
    expect(window.location.hash).toBe('#/backtesting');

    act(() => window.history.back());

    await waitFor(() => expect(pestana('Estrategias')).toHaveAttribute('aria-selected', 'true'));
  });

  it('un hash desconocido cae en Cartera', async () => {
    await abrir('#/no-existe');

    expect(pestana('Cartera')).toHaveAttribute('aria-selected', 'true');
  });

  it('navegacion-dashboard::Cambio de pestaña::Aviso legal en todas las vistas', async () => {
    const usuario = userEvent.setup();
    await abrir();

    for (const nombre of PESTANAS) {
      await usuario.click(pestana(nombre));
      expect(screen.getByRole('note')).toHaveTextContent(
        'Las señales son orientativas y no constituyen asesoramiento financiero',
      );
    }
  });

  it('navegacion-dashboard::Vistas pendientes de las pestañas::Backtesting pendiente', async () => {
    const usuario = userEvent.setup();
    await abrir();

    await usuario.click(pestana('Backtesting'));

    expect(screen.getByRole('heading', { level: 2, name: 'Backtesting' })).toBeInTheDocument();
    expect(screen.getByText('Esta sección estará disponible próximamente.')).toBeInTheDocument();
    expect(within(screen.getByRole('tabpanel')).queryByRole('button')).not.toBeInTheDocument();
  });

  it('navegacion-dashboard::Vistas pendientes de las pestañas::Recomendaciones pendiente', async () => {
    const usuario = userEvent.setup();
    await abrir();

    await usuario.click(pestana('Recomendaciones'));

    expect(screen.getByRole('heading', { level: 2, name: 'Recomendaciones' })).toBeInTheDocument();
    expect(screen.getByText('Esta sección estará disponible próximamente.')).toBeInTheDocument();
    expect(within(screen.getByRole('tabpanel')).queryByRole('button')).not.toBeInTheDocument();
  });

  it('rentabilidad-twr::Panel de rentabilidad en pantalla::Actualización tras importar — desde la pestaña Cartera', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    let acumulada = 0.21;
    const twr = () => ({
      fecha_inicio: '2025-03-03', fecha_fin: '2025-03-04', twr_acumulada: acumulada, twr_anualizada: null,
      motivo_no_aplicable: 'periodo inferior a un año', indice: null, motivo_indice: 'datos del índice de referencia no disponibles',
      curva: [], curva_indice: null, mensual: [], semanal: [],
    });
    simularRutas({
      '/api/cartera/posiciones': () => json([posicion()]),
      '/api/cartera/importacion': () => {
        acumulada = 0.5;
        return json({ posiciones_importadas: 1, abiertas: 1, cerradas: 0 }, 201);
      },
      '/api/cartera/rentabilidad/twr': () => json(twr()),
      '/api/estrategias': () => json(CATALOGO),
    });
    window.location.hash = '#/rentabilidad';
    render(<App cliente={clienteDePrueba()} />);
    await waitFor(() => expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('21,00 %'));

    // Se importa una cartera nueva desde la pestaña Cartera y se vuelve a Rentabilidad.
    await usuario.click(screen.getByRole('tab', { name: 'Cartera' }));
    await usuario.upload(
      await screen.findByLabelText('Seleccionar fichero'),
      new File([new Uint8Array(1024)], 'cartera.xlsx'),
    );
    await usuario.click(screen.getByRole('button', { name: 'Importar' }));
    await usuario.click(await screen.findByRole('button', { name: 'Sustituir' }));
    await screen.findByText('posición importada');
    await usuario.click(screen.getByRole('tab', { name: 'Rentabilidad' }));

    await waitFor(() => expect(screen.getByText('TWR acumulada').nextElementSibling).toHaveTextContent('50,00 %'));
  });
});
