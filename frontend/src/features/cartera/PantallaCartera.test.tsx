import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { posicion } from '../../test/posiciones';
import { renderConConsultas } from '../../test/consultas';
import { PantallaCartera } from './PantallaCartera';

const PROBLEMA = { 'content-type': 'application/problem+json' };

/** API simulada con una cartera que cambia al importar con éxito. */
function simularApi(inicial: object[], tras: object[], importacion: Response) {
  let actual = inicial;
  const simulado = vi.fn((url: string) => {
    if (url.endsWith('/importacion')) {
      if (importacion.status === 201) actual = tras;
      return Promise.resolve(importacion.clone());
    }
    return Promise.resolve(new Response(JSON.stringify(actual), { status: 200 }));
  });
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

function fichero() {
  return new File([new Uint8Array(1024)], 'cartera.xlsx');
}

afterEach(() => vi.unstubAllGlobals());

describe('PantallaCartera', () => {
  it('importacion-cartera::Carga del fichero en pantalla::Pantalla sin cartera', async () => {
    simularApi([], [], new Response('{}', { status: 201 }));

    renderConConsultas(<PantallaCartera />);

    expect(
      await screen.findByText('Carga tu fichero de posiciones para ver la Watchlist.'),
    ).toBeInTheDocument();
    expect(screen.getByRole('form', { name: 'Zona de carga' })).toBeInTheDocument();
    expect(screen.queryByRole('table', { name: /Posiciones de la cartera/ })).not.toBeInTheDocument();
  });

  it('con cartera muestra la Watchlist y no el estado vacío', async () => {
    simularApi([posicion()], [], new Response('{}', { status: 201 }));

    renderConConsultas(<PantallaCartera />);

    expect(await screen.findByRole('heading', { name: 'Watchlist' })).toBeInTheDocument();
    expect(screen.queryByText(/Carga tu fichero de posiciones/)).not.toBeInTheDocument();
  });

  it('importacion-cartera::Carga del fichero en pantalla::Carga correcta', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    simularApi(
      [],
      [posicion({ ticker: 'NVDA' })],
      new Response(JSON.stringify({ posiciones_importadas: 1, abiertas: 1, cerradas: 0 }), {
        status: 201,
      }),
    );
    renderConConsultas(<PantallaCartera />);
    await screen.findByText(/Carga tu fichero/);

    await usuario.upload(screen.getByLabelText('Seleccionar fichero'), fichero());
    await usuario.click(screen.getByRole('button', { name: 'Importar' }));

    expect(await screen.findByText('posición importada')).toBeInTheDocument();
    const tabla = await screen.findByRole('table', { name: /Posiciones de la cartera/ });
    expect(within(tabla).getByText('NVDA')).toBeInTheDocument();
    expect(screen.queryByText(/Carga tu fichero de posiciones/)).not.toBeInTheDocument();
  });

  it('importacion-cartera::Carga del fichero en pantalla::Carga con errores', async () => {
    const usuario = userEvent.setup({ applyAccept: false });
    simularApi(
      [posicion({ ticker: 'AAPL' })],
      [],
      new Response(
        JSON.stringify({
          title: 'Contenido no válido',
          detail: 'El fichero tiene 1 error; no se ha importado ninguna posición',
          errores: [{ fila: 4, columna: 'Cantidad', mensaje: 'La cantidad debe ser mayor que 0' }],
        }),
        { status: 422, headers: PROBLEMA },
      ),
    );
    renderConConsultas(<PantallaCartera />);
    await screen.findByRole('heading', { name: 'Watchlist' });

    await usuario.upload(screen.getByLabelText('Seleccionar fichero'), fichero());
    await usuario.click(screen.getByRole('button', { name: 'Importar' }));
    await usuario.click(await screen.findByRole('button', { name: 'Sustituir' }));

    expect(await screen.findByText('La cantidad debe ser mayor que 0')).toBeInTheDocument();
    expect(screen.getByText('4')).toBeInTheDocument();
    const tabla = screen.getByRole('table', { name: /Posiciones de la cartera/ });
    expect(within(tabla).getByText('AAPL')).toBeInTheDocument();
  });

  it('si no se puede leer la cartera lo avisa', async () => {
    vi.stubGlobal('fetch', vi.fn(() => Promise.resolve(new Response('', { status: 500 }))));

    renderConConsultas(<PantallaCartera />);

    // La consulta reintenta una vez (design W4), con una espera de 1 s.
    await waitFor(
      () => expect(screen.getByRole('alert')).toHaveTextContent('No se ha podido leer'),
      { timeout: 4000 },
    );
  });
});
