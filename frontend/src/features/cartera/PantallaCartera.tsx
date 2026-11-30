import { usePosiciones } from './consultas';
import { WatchlistTable } from './WatchlistTable';
import { ZonaCarga } from './ZonaCarga';

/**
 * Pantalla de la cartera (design W1 de fe-01-watchlist): estado vacío, carga y Watchlist.
 *
 * Tras un rechazo la consulta de posiciones no se invalida, así que la tabla sigue con la
 * cartera anterior.
 */
export function PantallaCartera() {
  const posiciones = usePosiciones();
  const lista = posiciones.data ?? [];
  // Si no se pudo leer la cartera, se pide confirmación por si acaso: sustituir sin avisar es peor.
  const hayCartera = lista.length > 0 || posiciones.isError;

  return (
    <div className="pantalla-cartera">
      {posiciones.isSuccess && lista.length === 0 && (
        <p className="estado-vacio">Carga tu fichero de posiciones para ver la Watchlist.</p>
      )}
      {posiciones.isError && (
        <p className="aviso-error" role="alert">
          No se ha podido leer la cartera. Recarga la página para intentarlo de nuevo.
        </p>
      )}
      <ZonaCarga hayCartera={hayCartera} esperandoCartera={posiciones.isPending} />
      {posiciones.isPending && <p className="subida__nota">Cargando la cartera…</p>}
      {lista.length > 0 && <WatchlistTable posiciones={lista} />}
    </div>
  );
}
