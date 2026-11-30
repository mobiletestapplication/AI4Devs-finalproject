import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { renderConConsultas } from '../../test/consultas';
import { ZonaCarga } from './ZonaCarga';

const PROBLEMA = { 'content-type': 'application/problem+json' };
const MIB = 1024 * 1024;

function responder(status: number, cuerpo: unknown, cabeceras: Record<string, string> = {}) {
  const simulado = vi.fn(() =>
    Promise.resolve(new Response(JSON.stringify(cuerpo), { status, headers: cabeceras })),
  );
  vi.stubGlobal('fetch', simulado);
  return simulado;
}

function fichero(nombre = 'cartera.xlsx', bytes = 48 * 1024) {
  return new File([new Uint8Array(bytes)], nombre, {
    type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  });
}

function montar(hayCartera = false) {
  const usuario = userEvent.setup({ applyAccept: false });
  renderConConsultas(<ZonaCarga hayCartera={hayCartera} />);
  return {
    usuario,
    control: screen.getByLabelText('Seleccionar fichero') as HTMLInputElement,
    importar: screen.getByRole('button', { name: 'Importar' }),
  };
}

afterEach(() => vi.unstubAllGlobals());

describe('ZonaCarga', () => {
  it('importacion-cartera::Carga del fichero en pantalla::Selección con el explorador de archivos', async () => {
    const { usuario, control, importar } = montar();
    expect(control).toHaveAttribute('type', 'file');
    expect(control.accept.split(',')).toContain('.xlsx');
    expect(importar).toBeDisabled();

    await usuario.upload(control, fichero('cartera.xlsx'));

    expect(screen.getByText('cartera.xlsx')).toBeInTheDocument();
    expect(screen.getByText(/48 KB/)).toBeInTheDocument();
    expect(importar).toBeEnabled();
  });

  it('importacion-cartera::Mensajes de error sin eco del contenido::Marcado en una celda', async () => {
    const marcado = '<img src=x onerror=alert(1)>';
    responder(
      422,
      {
        title: 'Contenido no válido',
        detail: 'El fichero tiene 1 error; no se ha importado ninguna posición',
        errores: [{ fila: 2, columna: 'Ticker', mensaje: `Ticker no válido: «${marcado}»` }],
      },
      PROBLEMA,
    );
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    const tabla = await screen.findByRole('table');
    expect(within(tabla).getByText(`Ticker no válido: «${marcado}»`)).toBeInTheDocument();
    expect(document.querySelector('img')).toBeNull();
  });

  it('rechaza en pantalla un .csv sin llamar a la API', async () => {
    const simulado = responder(201, {});
    const { usuario, control, importar } = montar();

    await usuario.upload(control, fichero('cartera.csv'));

    expect(screen.getByRole('alert')).toHaveTextContent('Solo se admiten ficheros .xlsx');
    expect(importar).toBeDisabled();
    expect(simulado).not.toHaveBeenCalled();
  });

  it('rechaza en pantalla un fichero de 6 MB', async () => {
    const { usuario, control, importar } = montar();

    await usuario.upload(control, fichero('cartera.xlsx', 6 * MIB));

    expect(screen.getByRole('alert')).toHaveTextContent(
      'El fichero supera el tamaño máximo de 5 MB',
    );
    expect(screen.getByText(/6 MB/)).toBeInTheDocument();
    expect(importar).toBeDisabled();
  });

  it('muestra "Importando…" durante el envío y después los recuentos del 201', async () => {
    let terminar: (r: Response) => void = () => undefined;
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>((resolver) => (terminar = resolver))),
    );
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(screen.getByRole('button', { name: 'Importando…' })).toBeDisabled();
    expect(screen.getByLabelText('Seleccionar fichero')).toBeDisabled();
    expect(screen.getByText('Analizando cartera.xlsx…')).toBeInTheDocument();
    terminar(
      new Response(JSON.stringify({ posiciones_importadas: 3, abiertas: 2, cerradas: 1 }), {
        status: 201,
      }),
    );
    expect(await screen.findByText('posiciones importadas')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByLabelText('Seleccionar fichero')).toBeEnabled();
    expect(screen.getByText(/2 abiertas y 1 cerrada/)).toBeInTheDocument();
  });

  it('usa el singular con una sola posición', async () => {
    responder(201, { posiciones_importadas: 1, abiertas: 1, cerradas: 0 });
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(await screen.findByText('posición importada')).toBeInTheDocument();
  });

  it('el 422 lista los errores con su número de fila y su columna', async () => {
    responder(
      422,
      {
        title: 'Contenido no válido',
        detail: 'El fichero tiene 2 errores; no se ha importado ninguna posición',
        errores: [
          { fila: 4, columna: 'Cantidad', mensaje: 'La cantidad debe ser mayor que 0' },
          { fila: null, columna: null, mensaje: 'El fichero no contiene posiciones' },
        ],
      },
      PROBLEMA,
    );
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(await screen.findByRole('heading', { name: 'Errores del envío' })).toBeInTheDocument();
    const filas = within(screen.getByRole('table')).getAllByRole('row').slice(1);
    expect(filas.map((f) => f.textContent)).toEqual([
      '4CantidadLa cantidad debe ser mayor que 0',
      '—FicheroEl fichero no contiene posiciones',
    ]);
    expect(
      screen.getByText('El fichero tiene 2 errores; no se ha importado ninguna posición.'),
    ).toBeInTheDocument();
  });

  it.each([
    [413, 'el fichero supera el máximo de 5 MB'],
    [415, 'no se admiten ficheros con macros'],
  ])('el %i muestra el motivo del servidor', async (status, motivo) => {
    responder(status, { title: 'Rechazado', detail: motivo }, PROBLEMA);
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(await screen.findByText(`No se ha importado: ${motivo}.`)).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Formato del fichero' })).toBeInTheDocument();
  });

  it('el 429 indica los segundos que hay que esperar', async () => {
    responder(429, { title: 'Demasiadas peticiones', reintentar_en: 42 }, PROBLEMA);
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(
      await screen.findByText('Demasiadas importaciones seguidas. Vuelve a intentarlo en 42 s.'),
    ).toBeInTheDocument();
  });

  it('un error no previsto muestra el mensaje genérico y la incidencia', async () => {
    responder(500, { title: 'Error interno', incidencia: 'abc123' }, PROBLEMA);
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    expect(
      await screen.findByText('No se ha podido importar el fichero. Inténtalo de nuevo.'),
    ).toBeInTheDocument();
    expect(screen.getByText('Incidencia abc123')).toBeInTheDocument();
  });

  it('el control se alcanza con el teclado', async () => {
    const { usuario, control } = montar();

    await usuario.tab();

    expect(control).toHaveFocus();
  });

  it('elegir otro fichero borra el resultado anterior', async () => {
    responder(201, { posiciones_importadas: 3, abiertas: 2, cerradas: 1 });
    const { usuario, control, importar } = montar();
    await usuario.upload(control, fichero());
    await usuario.click(importar);
    await screen.findByText('posiciones importadas');

    await usuario.upload(control, fichero('otra.xlsx'));

    await waitFor(() => expect(screen.queryByText('posiciones importadas')).toBeNull());
    expect(screen.getByText('otra.xlsx')).toBeInTheDocument();
  });

  // --- Arrastrar y soltar y confirmación de sustitución (fe-01-watchlist, W2 y W3) ---------

  function soltar(zona: HTMLElement, ...ficheros: File[]) {
    fireEvent.drop(zona, { dataTransfer: { files: ficheros } });
  }

  const zona = () => screen.getByRole('form', { name: 'Zona de carga' });

  it('importacion-cartera::Carga del fichero en pantalla::Carga correcta', async () => {
    let terminar: (r: Response) => void = () => undefined;
    vi.stubGlobal(
      'fetch',
      vi.fn(() => new Promise<Response>((resolver) => (terminar = resolver))),
    );
    montar();

    soltar(zona(), fichero());

    expect(await screen.findByText('Analizando cartera.xlsx…')).toBeInTheDocument();
    expect(screen.getByRole('progressbar', { name: 'Importando' })).toBeInTheDocument();
    terminar(
      new Response(JSON.stringify({ posiciones_importadas: 3, abiertas: 2, cerradas: 1 }), {
        status: 201,
      }),
    );
    expect(await screen.findByText('posiciones importadas')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
  });

  it('importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Extensión no admitida', () => {
    const simulado = responder(201, {});
    montar();

    soltar(zona(), fichero('cartera.csv'));

    expect(screen.getByRole('alert')).toHaveTextContent('Solo se admiten ficheros .xlsx');
    expect(simulado).not.toHaveBeenCalled();
  });

  it('importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Fichero de más de 5 MB', () => {
    const simulado = responder(201, {});
    montar();

    soltar(zona(), fichero('cartera.xlsx', 6 * MIB));

    expect(screen.getByRole('alert')).toHaveTextContent(
      'El fichero supera el tamaño máximo de 5 MB',
    );
    expect(simulado).not.toHaveBeenCalled();
  });

  it('importacion-cartera::Comprobación del fichero en pantalla antes de enviarlo::Rechazo del servidor tras la comprobación en pantalla', async () => {
    responder(
      415,
      { title: 'Tipo no admitido', detail: 'no se admiten ficheros con macros' },
      PROBLEMA,
    );
    montar();

    soltar(zona(), fichero());

    expect(await screen.findByText(/no se admiten ficheros con macros/)).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('al soltar varios ficheros toma solo el primero', async () => {
    const simulado = responder(201, { posiciones_importadas: 1, abiertas: 1, cerradas: 0 });
    montar();

    soltar(zona(), fichero('primero.xlsx'), fichero('segundo.xlsx'));

    await screen.findByText('posición importada');
    const cuerpo = (simulado.mock.calls[0] as unknown as [string, RequestInit])[1].body as FormData;
    expect((cuerpo.get('fichero') as File).name).toBe('primero.xlsx');
  });

  it('importacion-cartera::Carga del fichero en pantalla::Confirmación de sustitución', async () => {
    const simulado = responder(201, { posiciones_importadas: 2, abiertas: 1, cerradas: 1 });
    const { usuario, control, importar } = montar(true);
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    const dialogo = screen.getByRole('dialog');
    expect(within(dialogo).getByText(/La cartera actual será sustituida/)).toBeInTheDocument();
    expect(simulado).not.toHaveBeenCalled();

    await usuario.click(within(dialogo).getByRole('button', { name: 'Cancelar' }));
    expect(simulado).not.toHaveBeenCalled();

    await usuario.click(importar);
    await usuario.keyboard('{Escape}');
    expect(simulado).not.toHaveBeenCalled();

    await usuario.click(importar);
    await usuario.click(screen.getByRole('button', { name: 'Sustituir' }));
    await waitFor(() => expect(simulado).toHaveBeenCalledTimes(1));
    expect(await screen.findByText('posiciones importadas')).toBeInTheDocument();
  });

  it('sin cartera, Importar envía sin pedir confirmación', async () => {
    const simulado = responder(201, { posiciones_importadas: 1, abiertas: 1, cerradas: 0 });
    const { usuario, control, importar } = montar(false);
    await usuario.upload(control, fichero());

    await usuario.click(importar);

    await waitFor(() => expect(simulado).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('con cartera, soltar un fichero también pide confirmación', () => {
    const simulado = responder(201, {});
    montar(true);

    soltar(zona(), fichero());

    expect(screen.getByRole('dialog')).toBeInTheDocument();
    expect(simulado).not.toHaveBeenCalled();
  });

  it('mientras no se sabe si hay cartera, Importar queda deshabilitado y soltar no envía', async () => {
    const simulado = responder(201, {});
    const usuario = userEvent.setup({ applyAccept: false });
    renderConConsultas(<ZonaCarga hayCartera={false} esperandoCartera />);

    await usuario.upload(screen.getByLabelText('Seleccionar fichero'), fichero());
    soltar(zona(), fichero());

    expect(screen.getByRole('button', { name: 'Importar' })).toBeDisabled();
    expect(simulado).not.toHaveBeenCalled();
  });
});
