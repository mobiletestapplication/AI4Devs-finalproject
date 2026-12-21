/**
 * Gráfico de precio con indicador (design F3 y F7 de fe-03-estrategias), con Lightweight Charts.
 *
 * Solo este módulo importa la librería: `GraficoTicker` recibe `CrearGrafico` por propiedad,
 * así que los tests de jsdom (sin canvas) lo sustituyen por un doble y el E2E comprueba el
 * dibujo real bajo la CSP de nginx.
 */

import {
  ColorType,
  createChart,
  createSeriesMarkers,
  LineSeries,
  LineStyle,
  type Time,
} from 'lightweight-charts';

export interface PuntoSerie {
  fecha: string;
  valor: number;
}

export interface LineaIndicador {
  nombre: string;
  color: string;
  puntos: PuntoSerie[];
}

/** Línea horizontal del indicador: un umbral de RSI. */
export interface NivelIndicador {
  valor: number;
  etiqueta: string;
}

export interface MarcaSenal {
  fecha: string;
  senal: 'Compra' | 'Venta';
}

export interface DatosGrafico {
  precio: PuntoSerie[];
  indicadores: LineaIndicador[];
  niveles: NivelIndicador[];
  marcas: MarcaSenal[];
}

export type CrearGrafico = (
  contenedor: HTMLElement,
  datos: DatosGrafico,
) => { destruir: () => void };

// Colores de DESIGN.md: Lightweight Charts los recibe por opciones, no por CSS.
export const COLORES = {
  papel: '#f9ebe1',
  tinta: '#1f1a17',
  tintaSuave: '#5c4638',
  filete: '#cfac95',
  sube: '#1d6b3a',
  baja: '#9c2a1d',
  mediaCorta: '#1d6b3a',
  mediaLarga: '#5c4638',
} as const;

const tiempo = (fecha: string) => fecha as Time;

export const crearGraficoReal: CrearGrafico = (contenedor, datos) => {
  const grafico = createChart(contenedor, {
    autoSize: true,
    layout: {
      background: { type: ColorType.Solid, color: COLORES.papel },
      textColor: COLORES.tinta,
      panes: { separatorColor: COLORES.filete },
      // El logotipo de atribución inyecta una etiqueta <style> en línea que la CSP de nginx
      // (`style-src 'self'`) bloquea. La atribución que exige la licencia va como texto con
      // enlace bajo el gráfico (`GraficoTicker`).
      attributionLogo: false,
    },
    grid: { vertLines: { color: COLORES.filete }, horzLines: { color: COLORES.filete } },
    rightPriceScale: { borderColor: COLORES.filete },
    timeScale: { borderColor: COLORES.filete },
  });

  const precio = grafico.addSeries(
    LineSeries,
    { color: COLORES.tinta, lineWidth: 2, priceLineVisible: false },
    0,
  );
  precio.setData(datos.precio.map((p) => ({ time: tiempo(p.fecha), value: p.valor })));
  const marcas = createSeriesMarkers(
    precio,
    datos.marcas.map((m) => ({
      time: tiempo(m.fecha),
      position: m.senal === 'Compra' ? ('belowBar' as const) : ('aboveBar' as const),
      shape: m.senal === 'Compra' ? ('arrowUp' as const) : ('arrowDown' as const),
      color: m.senal === 'Compra' ? COLORES.sube : COLORES.baja,
      text: m.senal,
    })),
  );

  datos.indicadores.forEach((linea, indice) => {
    const serie = grafico.addSeries(
      LineSeries,
      { color: linea.color, lineWidth: 2, title: linea.nombre, priceLineVisible: false },
      1,
    );
    serie.setData(linea.puntos.map((p) => ({ time: tiempo(p.fecha), value: p.valor })));
    if (indice === 0) {
      for (const nivel of datos.niveles) {
        serie.createPriceLine({
          price: nivel.valor,
          color: COLORES.tintaSuave,
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: nivel.etiqueta,
        });
      }
    }
  });

  const paneles = grafico.panes();
  paneles[0]?.setStretchFactor(3);
  paneles[1]?.setStretchFactor(1);
  grafico.timeScale().fitContent();

  return {
    destruir: () => {
      marcas.detach();
      grafico.remove();
    },
  };
};
