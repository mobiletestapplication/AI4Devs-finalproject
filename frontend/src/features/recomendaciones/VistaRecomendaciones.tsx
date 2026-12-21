import { useEffect, useState } from 'react';

import { ErrorApi } from '../../shared/api/cliente';
import { useEstrategias } from '../../shared/estrategia/catalogo';
import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import { RIESGO_DEFECTO } from './api';
import { FilaOperacion } from './FilaOperacion';
import { leerRiesgo, numero } from './formato';
import { useRecomendaciones } from './consultas';
import './Recomendaciones.css';

const AVISO_LEGAL = 'Las operaciones recomendadas no constituyen asesoramiento financiero';
const PISTA_RIESGO = 'Entre 0,1 y 5';
const ERROR_RIESGO = 'El riesgo debe estar entre 0,1 y 5';
/** Espera tras la última tecla antes de pedir las operaciones con el riesgo nuevo. */
const ESPERA_RIESGO_MS = 400;

function IconoError() {
  return (
    <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M8 1.5 15 14H1L8 1.5Z" stroke="currentColor" strokeWidth="1.5" />
      <path d="M8 6v3.5M8 11.25v.5" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

/**
 * Vista Recomendaciones (design R9 de be-06-fe-05-recomendaciones): hasta 10 operaciones de la
 * estrategia compartida, con el riesgo ajustable y el filtro de señales recientes.
 */
export function VistaRecomendaciones() {
  const { seleccion } = useEstrategiaSeleccionada();
  const catalogo = useEstrategias();
  const [texto, setTexto] = useState(String(RIESGO_DEFECTO));
  const [riesgo, setRiesgo] = useState(RIESGO_DEFECTO);
  const [soloRecientes, setSoloRecientes] = useState(false);

  // Un riesgo válido se aplica 400 ms después de la última tecla; uno no válido se ignora y se
  // conserva el último aplicado.
  const escrito = leerRiesgo(texto);
  useEffect(() => {
    if (escrito === null) return;
    const espera = setTimeout(() => setRiesgo(escrito), ESPERA_RIESGO_MS);
    return () => clearTimeout(espera);
  }, [escrito]);

  const consulta = useRecomendaciones({
    estrategia: seleccion.id,
    parametros: seleccion.parametros,
    riesgo,
    soloRecientes,
  });

  const datos = consulta.data;
  const idEstrategia = datos?.estrategia ?? seleccion.id;
  const nombre = catalogo.data?.find((e) => e.id === idEstrategia)?.nombre ?? idEstrategia;
  const problema = consulta.error instanceof ErrorApi ? consulta.error.problema : null;
  const riesgoNoValido = escrito === null;
  const recalculando = consulta.isPlaceholderData || (escrito !== null && escrito !== riesgo);

  return (
    <section className="recomendaciones" aria-labelledby="titulo-recomendaciones">
      <h1 id="titulo-recomendaciones">Recomendaciones</h1>
      <p className="recomendaciones__legal">{AVISO_LEGAL}</p>

      <div className="recomendaciones__controles">
        <div className="recomendaciones__campo">
          <label htmlFor="riesgo-recomendaciones">Riesgo por operación (% de la cartera)</label>
          <input
            id="riesgo-recomendaciones"
            type="text"
            inputMode="decimal"
            value={texto}
            aria-invalid={riesgoNoValido}
            aria-describedby="ayuda-riesgo"
            onChange={(e) => setTexto(e.target.value)}
          />
          <span id="ayuda-riesgo" className="recomendaciones__ayuda">
            {riesgoNoValido ? (
              <span className="recomendaciones__error" role="alert">
                <IconoError />
                {ERROR_RIESGO}
              </span>
            ) : (
              PISTA_RIESGO
            )}
          </span>
        </div>
        <label className="filtro__opcion">
          <input
            type="checkbox"
            checked={soloRecientes}
            onChange={(e) => setSoloRecientes(e.target.checked)}
          />
          Solo señales recientes
        </label>
      </div>

      <p className="recomendaciones__nota">
        Estrategia aplicada: {nombre}
        {datos?.fecha_sesion && <> · Sesión usada: {datos.fecha_sesion}</>}
      </p>

      {consulta.isPending && (
        <p className="recomendaciones__nota" role="status">
          Calculando las recomendaciones…
        </p>
      )}
      {problema?.status === 409 && (
        <p className="recomendaciones__nota">
          No hay cartera importada. Carga tu fichero de posiciones desde la pestaña Cartera.
        </p>
      )}
      {consulta.isError && problema?.status !== 409 && (
        <p className="aviso-error" role="alert">
          {problema?.status === 503
            ? 'Los datos de mercado no están disponibles.'
            : 'No se han podido calcular las recomendaciones.'}{' '}
          <button type="button" className="boton" onClick={() => void consulta.refetch()}>
            Reintentar
          </button>
        </p>
      )}

      {datos && (
        <div
          className={`recomendaciones__resultado${recalculando ? ' recomendaciones__resultado--viejo' : ''}`}
          aria-busy={recalculando}
        >
          <h2 id="titulo-operaciones">Operaciones recomendadas</h2>
          {riesgoNoValido && (
            <p className="recomendaciones__nota">
              Mostrando los resultados con un riesgo del {numero(riesgo)} %.
            </p>
          )}
          {datos.operaciones.length === 0 && (
            <p className="recomendaciones__nota">
              {soloRecientes
                ? 'No hay señales recientes para esta estrategia. Desmarca «Solo señales recientes» para ver todas las operaciones.'
                : 'No hay operaciones recomendadas para esta estrategia hoy.'}
            </p>
          )}
          {datos.operaciones.length > 0 && (
            <>
              <ol className="recomendaciones__lista" aria-labelledby="titulo-operaciones">
                {datos.operaciones.map((o) => (
                  <FilaOperacion key={o.ticker} operacion={o} riesgo={datos.riesgo} />
                ))}
              </ol>
              {datos.operaciones.length < 10 && (
                <p className="recomendaciones__nota">
                  Solo hay {datos.operaciones.length}{' '}
                  {datos.operaciones.length === 1 ? 'operación' : 'operaciones'}: el resto de
                  tickers tiene señal Mantener o sin datos suficientes.
                </p>
              )}
            </>
          )}
        </div>
      )}
    </section>
  );
}
