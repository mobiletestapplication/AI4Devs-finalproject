import { useEffect, useMemo, useRef } from 'react';

import type { Historico } from './api';
import { datosDelGrafico, resumen } from './datosGrafico';
import { type CrearGrafico, crearGraficoReal } from './graficos';

/**
 * Precio del último año con el indicador en un panel inferior y marcas de Compra y Venta
 * (design F3 de fe-03-estrategias). El gráfico se destruye al cambiar de ticker y al desmontar.
 */
export function GraficoTicker({
  historico,
  crear = crearGraficoReal,
}: {
  historico: Historico;
  crear?: CrearGrafico;
}) {
  const contenedor = useRef<HTMLDivElement>(null);
  const datos = useMemo(() => datosDelGrafico(historico), [historico]);

  useEffect(() => {
    const elemento = contenedor.current;
    if (!elemento) return;
    const grafico = crear(elemento, datos);
    return () => grafico.destruir();
  }, [crear, datos]);

  return (
    <figure className="grafico-ticker">
      <div ref={contenedor} className="grafico" role="img" aria-label={resumen(historico, datos)} />
      <figcaption className="grafico__atribucion">
        Gráfico con{' '}
        <a href="https://www.tradingview.com/" target="_blank" rel="noopener noreferrer">
          TradingView Lightweight Charts™
        </a>
      </figcaption>
    </figure>
  );
}
