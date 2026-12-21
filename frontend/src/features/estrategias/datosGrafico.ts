import type { Historico } from './api';
import { COLORES, type DatosGrafico } from './graficos';

const ETIQUETAS_DEL_INDICADOR: Record<string, string> = {
  rsi: 'RSI',
  media_corta: 'Media corta',
  media_larga: 'Media larga',
};

const COLOR_DEL_INDICADOR: Record<string, string> = {
  rsi: COLORES.tinta,
  media_corta: COLORES.mediaCorta,
  media_larga: COLORES.mediaLarga,
};

/** Datos del gráfico a partir del histórico: precio, indicador, umbrales y cambios de señal. */
export function datosDelGrafico(historico: Historico): DatosGrafico {
  const nombres = new Set<string>();
  for (const punto of historico.serie) {
    for (const nombre of Object.keys(punto.valores ?? {})) nombres.add(nombre);
  }
  const niveles =
    historico.estrategia === 'rsi'
      ? [
          { valor: historico.parametros.sobreventa ?? 30, etiqueta: 'Sobreventa' },
          { valor: historico.parametros.sobrecompra ?? 70, etiqueta: 'Sobrecompra' },
        ]
      : [];
  return {
    precio: historico.serie.map((p) => ({ fecha: p.fecha, valor: p.cierre })),
    indicadores: [...nombres].map((nombre) => ({
      nombre: ETIQUETAS_DEL_INDICADOR[nombre] ?? nombre,
      color: COLOR_DEL_INDICADOR[nombre] ?? COLORES.tinta,
      puntos: historico.serie.flatMap((p) => {
        const valor = p.valores?.[nombre];
        return valor === undefined ? [] : [{ fecha: p.fecha, valor }];
      }),
    })),
    niveles,
    marcas: historico.cambios.flatMap((c) =>
      c.senal === 'Compra' || c.senal === 'Venta' ? [{ fecha: c.fecha, senal: c.senal }] : [],
    ),
  };
}

/** Nombre accesible del gráfico: qué muestra y cuántos cambios de señal marca. */
export function resumen(historico: Historico, datos: DatosGrafico): string {
  const indicador = datos.indicadores.map((i) => i.nombre).join(' y ') || 'indicador';
  const cambios = datos.marcas.length;
  return (
    `Gráfico de ${historico.ticker}: precio de cierre y ${indicador} del último año, ` +
    `con ${cambios} ${cambios === 1 ? 'cambio' : 'cambios'} de señal de Compra o Venta`
  );
}
