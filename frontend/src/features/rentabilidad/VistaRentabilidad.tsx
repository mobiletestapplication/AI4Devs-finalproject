import { ErrorApi } from '../../shared/api/cliente';
import { usePosiciones } from '../../shared/api/posiciones';
import { GraficoCurvas } from './GraficoCurvas';
import { PanelRentabilidad } from './PanelRentabilidad';
import { PeriodosTwr } from './PeriodosTwr';
import './Rentabilidad.css';
import { TablaRendimiento } from './TablaRendimiento';
import { useTwr } from './consultas';

/**
 * Vista Rentabilidad (design F4 y F5 de fe-03-estrategias): rendimiento por posición con su
 * total y panel de TWR con el índice, las curvas base 100 y los periodos mensual y semanal.
 */
export function VistaRentabilidad() {
  const posiciones = usePosiciones();
  const twr = useTwr();
  const sinCartera =
    (posiciones.isSuccess && posiciones.data.length === 0) ||
    (twr.error instanceof ErrorApi && twr.error.problema.status === 409);

  return (
    <section className="rentabilidad" aria-labelledby="titulo-rentabilidad">
      <h2 id="titulo-rentabilidad">Rentabilidad</h2>

      {sinCartera && (
        <p className="estado-vacio">
          Carga tu fichero de posiciones desde la pestaña Cartera para ver su rentabilidad.
        </p>
      )}

      {!sinCartera && posiciones.isSuccess && <TablaRendimiento posiciones={posiciones.data} />}
      {posiciones.isError && (
        <p className="aviso-error" role="alert">
          No se ha podido leer la cartera. Recarga la página para intentarlo de nuevo.
        </p>
      )}

      {!sinCartera && twr.isPending && <p className="rentabilidad__nota">Calculando la TWR…</p>}
      {!sinCartera && twr.isError && (
        <p className="aviso-error" role="alert">
          {twr.error instanceof ErrorApi && twr.error.problema.status === 503 ? (
            <>
              Los datos de mercado no están disponibles.{' '}
              <button type="button" className="boton" onClick={() => void twr.refetch()}>
                Reintentar
              </button>
            </>
          ) : twr.error instanceof ErrorApi && twr.error.problema.status === 422 ? (
            'El proveedor de mercado no tiene precios históricos de algún ticker de la cartera.'
          ) : (
            'No se ha podido calcular la TWR. Inténtalo de nuevo.'
          )}
        </p>
      )}
      {twr.isSuccess && !sinCartera && (
        <>
          <PanelRentabilidad twr={twr.data} />
          <GraficoCurvas
            curva={twr.data.curva}
            curvaIndice={twr.data.curva_indice}
            ticker={twr.data.indice?.ticker ?? null}
          />
          <PeriodosTwr
            mensual={twr.data.mensual}
            semanal={twr.data.semanal}
            tickerIndice={twr.data.indice?.ticker ?? null}
          />
        </>
      )}
    </section>
  );
}
