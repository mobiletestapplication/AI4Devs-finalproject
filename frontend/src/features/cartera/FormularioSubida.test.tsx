import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { FormularioSubida } from './FormularioSubida';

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

function montar() {
  const usuario = userEvent.setup({ applyAccept: false });
  render(<FormularioSubida />);
  return {
    usuario,
    control: screen.getByLabelText('Seleccionar fichero') as HTMLInputElement,
    importar: screen.getByRole('button', { name: 'Importar' }),
  };
}

afterEach(() => vi.unstubAllGlobals());

describe('FormularioSubida', () => {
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
});
