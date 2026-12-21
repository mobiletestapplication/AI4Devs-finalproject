import { render, screen } from '@testing-library/react';

import type { Historico } from './api';
import { GraficoTicker } from './GraficoTicker';
import type { CrearGrafico, DatosGrafico } from './graficos';


function historicoRsi(): Historico {
  return {
    estrategia: 'rsi',
    ticker: 'AAPL',
    parametros: { periodo: 14, sobreventa: 30, sobrecompra: 70 },
    serie: [
      { fecha: '2025-03-03', cierre: 100, valores: null, senal: 'Sin datos suficientes', intensidad: 0 },
      { fecha: '2025-03-04', cierre: 101, valores: { rsi: 25 }, senal: 'Compra', intensidad: 16.67 },
      { fecha: '2025-03-05', cierre: 102, valores: { rsi: 50 }, senal: 'Mantener', intensidad: 0 },
      { fecha: '2025-03-06', cierre: 103, valores: { rsi: 80 }, senal: 'Venta', intensidad: 33.33 },
    ],
    cambios: [
      { fecha: '2025-03-05', senal: 'Mantener' },
      { fecha: '2025-03-06', senal: 'Venta' },
    ],
  };
}

function doble() {
  const llamadas: DatosGrafico[] = [];
  const destruidos: number[] = [];
  const crear: CrearGrafico = (_, datos) => {
    llamadas.push(datos);
    const numero = llamadas.length;
    return { destruir: () => destruidos.push(numero) };
  };
  return { crear, llamadas, destruidos };
}

describe('GraficoTicker', () => {
  it('estrategias-indicador::Tabla y gráfico de señales en pantalla::Detalle de un ticker', () => {
    const { crear, llamadas } = doble();

    render(<GraficoTicker historico={historicoRsi()} crear={crear} />);

    expect(llamadas).toHaveLength(1);
    const datos = llamadas[0] as DatosGrafico;
    // Precio de cierre del último año en el panel superior.
    expect(datos.precio.map((p) => p.valor)).toEqual([100, 101, 102, 103]);
    // El indicador en el panel inferior, sin los días sin valor, con los umbrales de la estrategia.
    expect(datos.indicadores).toHaveLength(1);
    expect(datos.indicadores[0]).toMatchObject({ nombre: 'RSI' });
    expect(datos.indicadores[0]?.puntos).toEqual([
      { fecha: '2025-03-04', valor: 25 },
      { fecha: '2025-03-05', valor: 50 },
      { fecha: '2025-03-06', valor: 80 },
    ]);
    expect(datos.niveles).toEqual([
      { valor: 30, etiqueta: 'Sobreventa' },
      { valor: 70, etiqueta: 'Sobrecompra' },
    ]);
    // Una marca por cambio de Compra o de Venta; un cambio a Mantener no lleva marca.
    expect(datos.marcas).toEqual([{ fecha: '2025-03-06', senal: 'Venta' }]);
  });

  it('con cruce de medias dibuja las dos medias y ningún umbral', () => {
    const { crear, llamadas } = doble();
    const historico: Historico = {
      estrategia: 'cruce-medias',
      ticker: 'MSFT',
      parametros: { media_corta: 50, media_larga: 200 },
      serie: [
        { fecha: '2025-03-04', cierre: 100, valores: { media_corta: 105, media_larga: 100 }, senal: 'Compra', intensidad: 50 },
      ],
      cambios: [{ fecha: '2025-03-04', senal: 'Compra' }],
    };

    render(<GraficoTicker historico={historico} crear={crear} />);

    const datos = llamadas[0] as DatosGrafico;
    expect(datos.indicadores.map((i) => i.nombre).sort()).toEqual(['Media corta', 'Media larga']);
    expect(datos.niveles).toEqual([]);
    expect(datos.marcas).toEqual([{ fecha: '2025-03-04', senal: 'Compra' }]);
  });

  it('se destruye al cambiar de ticker y al desmontar', () => {
    const { crear, llamadas, destruidos } = doble();
    const { rerender, unmount } = render(<GraficoTicker historico={historicoRsi()} crear={crear} />);

    rerender(<GraficoTicker historico={{ ...historicoRsi(), ticker: 'MSFT' }} crear={crear} />);

    expect(llamadas).toHaveLength(2);
    expect(destruidos).toEqual([1]);
    unmount();
    expect(destruidos).toEqual([1, 2]);
  });

  it('tiene un nombre accesible que resume los datos', () => {
    const { crear } = doble();

    render(<GraficoTicker historico={historicoRsi()} crear={crear} />);

    expect(screen.getByRole('img')).toHaveAccessibleName(
      'Gráfico de AAPL: precio de cierre y RSI del último año, con 1 cambio de señal de Compra o Venta',
    );
  });

  it('cita la atribución de la librería de gráficos con un enlace seguro', () => {
    const { crear } = doble();

    render(<GraficoTicker historico={historicoRsi()} crear={crear} />);

    const enlace = screen.getByRole('link', { name: /TradingView Lightweight Charts/ });
    expect(enlace).toHaveAttribute('href', 'https://www.tradingview.com/');
    expect(enlace).toHaveAttribute('rel', 'noopener noreferrer');
  });
});
