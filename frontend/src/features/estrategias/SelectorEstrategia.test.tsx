import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';

import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import { CATALOGO } from '../../test/catalogo';
import { renderConProveedores } from '../../test/vistas';
import { SelectorEstrategia } from './SelectorEstrategia';


/** Muestra la estrategia compartida para comprobar qué ve el resto de vistas. */
function Sonda() {
  const { seleccion } = useEstrategiaSeleccionada();
  return <p data-testid="sonda">{`${seleccion.id}:${JSON.stringify(seleccion.parametros)}`}</p>;
}

function montar(erroresApi: Record<string, string> = {}) {
  const usuario = userEvent.setup();
  const vista = renderConProveedores(
    <>
      <SelectorEstrategia catalogo={CATALOGO} erroresApi={erroresApi} />
      <Sonda />
    </>,
  );
  return { usuario, ...vista };
}

async function escribir(usuario: ReturnType<typeof userEvent.setup>, campo: string, valor: string) {
  const entrada = screen.getByLabelText(campo);
  await usuario.clear(entrada);
  await usuario.type(entrada, valor);
}

describe('SelectorEstrategia', () => {
  it('estrategias-indicador::Selección de estrategia en pantalla::Valores por defecto', () => {
    montar();

    expect(screen.getByLabelText('Periodo')).toHaveValue(14);
    expect(screen.getByLabelText('Sobreventa')).toHaveValue(30);
    expect(screen.getByLabelText('Sobrecompra')).toHaveValue(70);
    expect(screen.getByText(/Compra si el RSI de la última sesión es inferior/)).toBeInTheDocument();
    expect(screen.getByLabelText('Estrategia')).toHaveValue('rsi');
  });

  it('estrategias-indicador::Selección de estrategia en pantalla::Parámetro no válido', async () => {
    const { usuario } = montar();
    await usuario.selectOptions(screen.getByLabelText('Estrategia'), 'cruce-medias');
    await escribir(usuario, 'Media larga', '100');
    expect(screen.getByTestId('sonda')).toHaveTextContent('cruce-medias:{"media_corta":50,"media_larga":100}');

    await escribir(usuario, 'Media corta', '150');

    const campo = screen.getByLabelText('Media corta');
    expect(campo).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('la media corta debe ser menor que la larga');
    expect(campo).toHaveAccessibleDescription('la media corta debe ser menor que la larga');
    // No se recalculan las señales: la estrategia compartida conserva la última combinación
    // válida (al teclear 150 pasó por 15) y nunca ve la no válida.
    expect(screen.getByTestId('sonda')).toHaveTextContent('{"media_corta":15,"media_larga":100}');
    expect(screen.getByTestId('sonda')).not.toHaveTextContent('150');

    await escribir(usuario, 'Media corta', '60');

    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByTestId('sonda')).toHaveTextContent('{"media_corta":60,"media_larga":100}');
  });

  it('estrategias-indicador::Selección de estrategia en pantalla::Estrategia seleccionada compartida', async () => {
    const { usuario } = montar();
    await usuario.selectOptions(screen.getByLabelText('Estrategia'), 'cruce-medias');
    await escribir(usuario, 'Media corta', '20');
    await escribir(usuario, 'Media larga', '100');

    expect(screen.getByTestId('sonda')).toHaveTextContent('cruce-medias:{"media_corta":20,"media_larga":100}');
  });

  it('al volver a la vista, el selector muestra la estrategia y los parámetros compartidos', async () => {
    const usuario = userEvent.setup();
    function Vista({ visible }: { visible: boolean }) {
      return (
        <>
          {visible && <SelectorEstrategia catalogo={CATALOGO} />}
          <Sonda />
        </>
      );
    }
    const { rerender } = renderConProveedores(<Vista visible />);
    await usuario.selectOptions(screen.getByLabelText('Estrategia'), 'cruce-medias');
    await escribir(usuario, 'Media corta', '20');
    await escribir(usuario, 'Media larga', '100');

    rerender(<Vista visible={false} />);
    rerender(<Vista visible />);

    expect(screen.getByLabelText('Estrategia')).toHaveValue('cruce-medias');
    expect(screen.getByLabelText('Media corta')).toHaveValue(20);
    expect(screen.getByLabelText('Media larga')).toHaveValue(100);
  });

  it('acepta los límites exactos y rechaza el siguiente valor', async () => {
    const { usuario } = montar();

    for (const [valor, valido] of [
      ['2', true],
      ['100', true],
      ['1', false],
      ['101', false],
    ] as const) {
      await escribir(usuario, 'Periodo', valor);
      if (valido) {
        expect(screen.queryByRole('alert')).not.toBeInTheDocument();
        expect(screen.getByTestId('sonda')).toHaveTextContent(`"periodo":${valor}`);
      } else {
        expect(screen.getByRole('alert')).toHaveTextContent('debe estar entre 2 y 100');
      }
    }
  });

  it('un valor que no es entero o está vacío es un error', async () => {
    const { usuario } = montar();

    await escribir(usuario, 'Periodo', '3.5');
    expect(screen.getByRole('alert')).toHaveTextContent('debe ser un número entero');
    await usuario.clear(screen.getByLabelText('Periodo'));
    expect(screen.getByRole('alert')).toHaveTextContent('debe ser un número entero');
  });

  it('pinta junto al campo el error que devuelve la API', () => {
    montar({ periodo: 'debe estar entre 2 y 100' });

    expect(screen.getByLabelText('Periodo')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('alert')).toHaveTextContent('debe estar entre 2 y 100');
  });
});
