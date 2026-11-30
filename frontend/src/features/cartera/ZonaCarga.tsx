import { type ChangeEvent, type DragEvent, type FormEvent, useId, useState } from 'react';

import type { ErrorDeFila, Problema } from '../../shared/api/problema';
import { comprobarFichero } from './comprobarFichero';
import { useImportar } from './consultas';
import { DialogoSustitucion } from './DialogoSustitucion';
import { entero, plural, tamanoLegible } from './formato';
import './ZonaCarga.css';

/**
 * Zona de carga de la cartera (be-01b-importacion, design I10-I13; fe-01-watchlist, W1-W3).
 *
 * El fichero se elige con el explorador y se envía con "Importar", o se arrastra y se envía
 * al soltarlo. Si ya hay cartera, se pide confirmación antes de sustituirla. Todo lo que
 * llega de la API o del fichero se pinta como texto de React, nunca como HTML.
 */

const TIPOS_ACEPTADOS = '.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';

const FORMATO: readonly (readonly [string, string, string])[] = [
  ['Ticker', 'Sí', 'Texto, p. ej. AAPL o BRK.B'],
  ['Fecha de compra', 'Sí', 'AAAA-MM-DD o fecha de Excel'],
  ['Cantidad', 'Sí', 'Mayor que 0, hasta 6 decimales, con punto'],
  ['Precio de compra', 'Sí', 'USD, mayor que 0, con punto'],
  ['Fecha de venta', 'No', 'Como la de compra; solo si está cerrada'],
  ['Precio de venta', 'No', 'USD, mayor que 0; va con la fecha de venta'],
];

function conPunto(texto: string): string {
  return /[.!?…]$/.test(texto) ? texto : `${texto}.`;
}

function mensajeDeRechazo(problema: Problema): string {
  switch (problema.status) {
    case 422:
      return conPunto(
        problema.detalle ?? 'El fichero tiene errores; no se ha importado ninguna posición',
      );
    case 413:
    case 415:
      return `No se ha importado: ${problema.detalle ?? 'el fichero no es un XLSX admitido'}.`;
    case 429:
      return problema.reintentarEn
        ? `Demasiadas importaciones seguidas. Vuelve a intentarlo en ${problema.reintentarEn} s.`
        : 'Demasiadas importaciones seguidas. Vuelve a intentarlo en un minuto.';
    default:
      return 'No se ha podido importar el fichero. Inténtalo de nuevo.';
  }
}

function IconoAviso() {
  return (
    <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M8 1.5 15 14H1L8 1.5Z" stroke="currentColor" strokeWidth="1.5" />
      <path d="M8 6v3.5M8 11.25v.5" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

function IconoCarpeta() {
  return (
    <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M1.5 3.5h4.5l1.5 1.5h7v8.5h-13v-10Z" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

function TablaFormato() {
  return (
    <table className="tabla">
      <caption>Primera hoja, cabeceras en la fila 1, en cualquier orden.</caption>
      <thead>
        <tr>
          <th scope="col">Columna</th>
          <th scope="col">Obligatoria</th>
          <th scope="col">Formato</th>
        </tr>
      </thead>
      <tbody>
        {FORMATO.map(([columna, obligatoria, formato]) => (
          <tr key={columna}>
            <td>{columna}</td>
            <td>{obligatoria}</td>
            <td>{formato}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function TablaErrores({ errores }: { errores: ErrorDeFila[] }) {
  return (
    <table className="tabla tabla--errores">
      <caption>Localízalos en tu Excel por fila y columna, corrígelos y vuelve a importar.</caption>
      <thead>
        <tr>
          <th scope="col" className="tabla__fila">
            Fila
          </th>
          <th scope="col">Columna</th>
          <th scope="col">Motivo</th>
        </tr>
      </thead>
      <tbody>
        {errores.map((error, indice) => (
          <tr key={`${error.fila ?? 'f'}-${error.columna ?? 'c'}-${indice}`}>
            <td className="tabla__fila">{error.fila ?? '—'}</td>
            <td>{error.columna ?? 'Fichero'}</td>
            <td className="tabla__motivo">{error.mensaje}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function ZonaCarga({
  hayCartera,
  esperandoCartera = false,
}: {
  hayCartera: boolean;
  /** Mientras no se sabe si hay cartera no se envía nada: no se podría pedir confirmación. */
  esperandoCartera?: boolean;
}) {
  const idControl = useId();
  const [fichero, setFichero] = useState<File | null>(null);
  const [motivoLocal, setMotivoLocal] = useState<string | null>(null);
  const [confirmando, setConfirmando] = useState(false);
  const [arrastrando, setArrastrando] = useState(false);
  const importar = useImportar();

  const enviando = importar.isPending;
  const bloqueada = enviando || esperandoCartera;
  const resultado = importar.data;
  const erroresDeFila =
    resultado?.tipo === 'rechazada' && resultado.problema.errores.length > 0
      ? resultado.problema.errores
      : null;

  /** Toma el fichero y devuelve si ha pasado la comprobación en pantalla. */
  function elegir(elegido: File | null): boolean {
    const motivo = elegido ? comprobarFichero(elegido) : null;
    setFichero(elegido);
    setMotivoLocal(motivo);
    importar.reset();
    return elegido !== null && motivo === null;
  }

  function solicitarEnvio(elegido: File) {
    if (hayCartera) {
      setConfirmando(true);
    } else {
      importar.mutate(elegido);
    }
  }

  function confirmar() {
    setConfirmando(false);
    if (fichero) importar.mutate(fichero);
  }

  function alElegir(evento: ChangeEvent<HTMLInputElement>) {
    elegir(evento.target.files?.[0] ?? null);
  }

  function alEnviar(evento: FormEvent<HTMLFormElement>) {
    evento.preventDefault();
    if (!fichero || motivoLocal || bloqueada) return;
    solicitarEnvio(fichero);
  }

  function alArrastrar(evento: DragEvent<HTMLElement>) {
    evento.preventDefault();
    if (!bloqueada) setArrastrando(true);
  }

  function alSoltar(evento: DragEvent<HTMLElement>) {
    evento.preventDefault();
    setArrastrando(false);
    if (bloqueada) return;
    // Solo se toma el primer fichero (design W2).
    const soltado = evento.dataTransfer.files[0] ?? null;
    if (soltado && elegir(soltado)) solicitarEnvio(soltado);
  }

  return (
    <div className="subida">
      <section className="subida__envio" aria-labelledby={`${idControl}-titulo`}>
        <h1 id={`${idControl}-titulo`}>Importar la cartera</h1>
        <p className="subida__entradilla">
          Un fichero .xlsx de hasta 5 MB con una fila por posición. La importación sustituye a la
          cartera anterior.
        </p>

        <form
          className={`subida__formulario zona${arrastrando ? ' zona--activa' : ''}`}
          onSubmit={alEnviar}
          onDragOver={alArrastrar}
          onDragLeave={() => setArrastrando(false)}
          onDrop={alSoltar}
          noValidate
          aria-label="Zona de carga"
        >
          <p className="zona__pista">Arrastra aquí el fichero .xlsx o elígelo en tu equipo.</p>
          <div className="subida__controles">
            <span className="subida__selector">
              <input
                id={idControl}
                className="solo-lector"
                type="file"
                name="fichero"
                accept={TIPOS_ACEPTADOS}
                onChange={alElegir}
                disabled={enviando}
              />
              <label htmlFor={idControl} className="boton">
                <IconoCarpeta />
                Seleccionar fichero
              </label>
            </span>
            <button
              type="submit"
              className="boton boton--principal"
              disabled={!fichero || motivoLocal !== null || bloqueada}
            >
              {enviando ? 'Importando…' : 'Importar'}
            </button>
          </div>

          <p className="subida__fichero">
            {fichero ? (
              <>
                <b>{fichero.name}</b> · {tamanoLegible(fichero.size)}
              </>
            ) : (
              <span className="subida__nota">Ningún fichero seleccionado.</span>
            )}
          </p>
          {motivoLocal && (
            <p className="aviso-error" role="alert">
              <IconoAviso />
              <span>{motivoLocal}. No se ha enviado.</span>
            </p>
          )}
        </form>

        <div className="subida__resultado" aria-live="polite">
          {enviando && fichero && (
            <p className="subida__enviando" role="status">
              <progress className="subida__progreso" aria-label="Importando" />
              Analizando {fichero.name}…
            </p>
          )}
          {resultado?.tipo === 'importada' && (
            <>
              <p className="titular">
                <span className="titular__cifra">
                  {entero(resultado.recuentos.posiciones)}
                </span>
                {resultado.recuentos.posiciones === 1 ? 'posición importada' : 'posiciones importadas'}
              </p>
              <p className="subida__pie">
                {plural(resultado.recuentos.abiertas, 'abierta', 'abiertas')} y{' '}
                {plural(resultado.recuentos.cerradas, 'cerrada', 'cerradas')}. La cartera anterior se
                ha sustituido.
              </p>
            </>
          )}
          {resultado?.tipo === 'rechazada' && (
            <>
              <p className="aviso-error">
                <IconoAviso />
                <span>{mensajeDeRechazo(resultado.problema)}</span>
              </p>
              {resultado.problema.incidencia && (
                <p className="subida__pie">Incidencia {resultado.problema.incidencia}</p>
              )}
            </>
          )}
        </div>
        <DialogoSustitucion
          abierto={confirmando}
          nombreFichero={fichero?.name ?? ''}
          onConfirmar={confirmar}
          onCancelar={() => setConfirmando(false)}
        />
      </section>

      <section className="subida__columna" aria-labelledby={`${idControl}-columna`}>
        <h2 id={`${idControl}-columna`}>
          {erroresDeFila ? 'Errores del envío' : 'Formato del fichero'}
        </h2>
        {erroresDeFila ? <TablaErrores errores={erroresDeFila} /> : <TablaFormato />}
      </section>
    </div>
  );
}
