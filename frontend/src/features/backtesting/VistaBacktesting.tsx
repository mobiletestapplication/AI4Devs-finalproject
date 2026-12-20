import { useMemo, useState } from 'react';

import { ErrorApi } from '../../shared/api/cliente';
import type { Problema } from '../../shared/api/problema';
import { useEstrategias } from '../../shared/estrategia/catalogo';
import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import type { Criterio } from './api';
import './Backtesting.css';
import { AvisoSesgo, Mejoras, TablaOperaciones } from './Detalle';
import { filasDe } from './filas';
import { GraficoBacktest } from './GraficoBacktest';
import { ordenar } from './ordenar';
import { TablaComparativa } from './TablaComparativa';
import { useEjecutarBacktest, useResultadoBacktest } from './consultas';

const AVISO_LEGAL = 'Las rentabilidades pasadas no garantizan rentabilidades futuras';

/** El texto de cada error del backtest (design G6 de fe-04-backtesting). */
function mensajeDeError(p: Problema): string {
  if (p.status === 429) {
    return p.reintentarEn !== null
      ? `Has pedido demasiados backtests. Espera ${p.reintentarEn} segundos antes de reintentar.`
      : 'Has pedido demasiados backtests. Espera unos segundos antes de reintentar.';
  }
  if (p.status === 409) return 'Carga tu fichero de posiciones desde la pestaña Cartera para ejecutar el backtest.';
  if (p.status === 422) {
    return `El proveedor de mercado no tiene precios históricos de algún ticker de la cartera.${p.detalle ? ` ${p.detalle}` : ''}`;
  }
  if (p.status === 503) return 'Los datos de mercado no están disponibles.';
  return 'No se ha podido calcular el backtest. Inténtalo de nuevo.';
}

/**
 * Vista Backtesting (design G1 a G6 de fe-04-backtesting): botón de ejecución con la estrategia
 * compartida, comparativa, curvas, mejoras, operaciones y avisos.
 */
export function VistaBacktesting() {
  const { seleccion } = useEstrategiaSeleccionada();
  const catalogo = useEstrategias();
  const resultado = useResultadoBacktest();
  const ejecutar = useEjecutarBacktest();
  const [criterio, setCriterio] = useState<Criterio>('twr');
  const [elegida, setElegida] = useState<string | null>(null);

  // El nombre del catálogo ("RSI de Wilder"), no el id interno; sin catálogo, el id.
  const nombreEstrategia = catalogo.data?.find((e) => e.id === seleccion.id)?.nombre ?? seleccion.id;

  const datos = resultado.data;
  const filas = useMemo(() => (datos ? filasDe(datos) : []), [datos]);
  const ordenadas = useMemo(() => ordenar(filas, criterio), [filas, criterio]);
  const detalle =
    filas.find((f) => f.id === elegida && f.tipo === 'estrategia') ??
    filas.find((f) => f.tipo === 'estrategia' && f.seleccionada) ??
    filas.find((f) => f.tipo === 'estrategia') ??
    null;
  const problema = ejecutar.error instanceof ErrorApi ? ejecutar.error.problema : null;
  const lanzar = () =>
    ejecutar.mutate({ estrategia: seleccion.id, parametros: seleccion.parametros, orden: 'twr' });

  return (
    <section className="backtesting rentabilidad" aria-labelledby="titulo-backtesting">
      <h2 id="titulo-backtesting">Backtesting</h2>
      <p className="backtesting__aviso-legal">{AVISO_LEGAL}</p>

      <div className="backtesting__accion">
        <button type="button" className="boton boton--principal" onClick={lanzar} disabled={ejecutar.isPending}>
          Ejecutar backtest
        </button>
        <span className="backtesting__nota">Estrategia seleccionada: {nombreEstrategia}</span>
      </div>

      {ejecutar.isPending && (
        <p className="backtesting__nota" role="status">
          Calculando el backtest…
        </p>
      )}
      {ejecutar.isError && (
        <p className="aviso-error" role="alert">
          {problema ? mensajeDeError(problema) : 'No se ha podido calcular el backtest. Inténtalo de nuevo.'}{' '}
          {(problema === null || problema.status === 503) && (
            <button type="button" className="boton" onClick={lanzar}>
              Reintentar
            </button>
          )}
        </p>
      )}

      {datos && resultado.obsoleto && (
        <p className="backtesting__nota" role="status">
          La cartera ha cambiado desde este resultado; ejecútalo de nuevo
        </p>
      )}

      {datos && (
        <>
          <AvisoSesgo aviso={datos.aviso_sesgo} />
          <TablaComparativa
            filas={ordenadas.filas}
            criterio={criterio}
            aplicado={ordenadas.aplicado}
            alCambiarCriterio={setCriterio}
            detalle={detalle?.id ?? null}
            alElegirDetalle={setElegida}
          />
          <GraficoBacktest filas={filas} />
          <Mejoras mejoras={datos.mejoras} />
          {detalle && <TablaOperaciones etiqueta={detalle.etiqueta} operaciones={detalle.operaciones ?? []} />}
        </>
      )}
    </section>
  );
}
