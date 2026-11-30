import { useState } from 'react';

import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import { ErrorApi } from '../../shared/api/cliente';
import { GraficoTicker } from './GraficoTicker';
import type { CrearGrafico } from './graficos';
import { SelectorEstrategia } from './SelectorEstrategia';
import { TablaSenales } from './TablaSenales';
import { useEstrategias, useHistorico, useSenales } from './consultas';
import './Estrategias.css';

function problemaDe(error: unknown) {
  return error instanceof ErrorApi ? error.problema : null;
}

/**
 * Vista Estrategias (design F3 de fe-03-estrategias): selector con parámetros, tabla de
 * señales por ticker y, al elegir uno, su gráfico de precio con el indicador.
 */
export function VistaEstrategias({ crearGrafico }: { crearGrafico?: CrearGrafico }) {
  const catalogo = useEstrategias();
  const { seleccion } = useEstrategiaSeleccionada();
  const senales = useSenales(seleccion.id, seleccion.parametros);
  const [ticker, setTicker] = useState<string | null>(null);
  const historico = useHistorico(seleccion.id, ticker, seleccion.parametros);

  const problema = problemaDe(senales.error);
  const erroresApi = Object.fromEntries((problema?.campos ?? []).map((c) => [c.campo, c.motivo]));

  return (
    <section className="estrategias" aria-labelledby="titulo-estrategias">
      <h2 id="titulo-estrategias">Estrategias</h2>

      {catalogo.isError && (
        <p className="aviso-error" role="alert">
          No se ha podido leer el catálogo de estrategias. Recarga la página para intentarlo de nuevo.
        </p>
      )}
      {catalogo.isSuccess && <SelectorEstrategia catalogo={catalogo.data} erroresApi={erroresApi} />}

      <div className="senales">
        {senales.isPending && <p className="senales__aviso">Calculando las señales…</p>}
        {problema?.status === 409 && (
          <p className="senales__aviso">
            No hay cartera importada. Carga tu fichero de posiciones desde la pestaña Cartera.
          </p>
        )}
        {problema?.status === 503 && (
          <p className="aviso-error" role="alert">
            Los datos de mercado no están disponibles.{' '}
            <button type="button" className="boton" onClick={() => void senales.refetch()}>
              Reintentar
            </button>
          </p>
        )}
        {senales.isError && problema?.status !== 409 && problema?.status !== 503 && !problema?.campos.length && (
          <p className="aviso-error" role="alert">
            No se han podido calcular las señales. Inténtalo de nuevo.
          </p>
        )}
        {senales.isSuccess && (
          <TablaSenales
            senales={senales.data.senales}
            seleccionado={ticker}
            alElegir={setTicker}
          />
        )}
      </div>

      {ticker !== null && (
        <section className="detalle" aria-live="polite" aria-label={`Detalle de ${ticker}`}>
          {historico.isPending && <p className="senales__aviso">Cargando el histórico de {ticker}…</p>}
          {historico.isError && (
            <p className="aviso-error" role="alert">
              No se ha podido cargar el histórico de {ticker}.
            </p>
          )}
          {historico.isSuccess && (
            <GraficoTicker
              historico={historico.data}
              {...(crearGrafico ? { crear: crearGrafico } : {})}
            />
          )}
        </section>
      )}
    </section>
  );
}
