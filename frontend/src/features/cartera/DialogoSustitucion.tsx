import { type KeyboardEvent, useEffect, useId, useRef } from 'react';

/**
 * Aviso antes de sustituir la cartera vigente (design W3 de fe-01-watchlist).
 *
 * `<dialog>` nativo con `showModal`: el navegador atrapa el foco y `Escape` lo cierra con el
 * evento `cancel`. Solo "Sustituir" envía el fichero.
 */
export function DialogoSustitucion({
  abierto,
  nombreFichero,
  onConfirmar,
  onCancelar,
}: {
  abierto: boolean;
  nombreFichero: string;
  onConfirmar: () => void;
  onCancelar: () => void;
}) {
  const id = useId();
  const dialogo = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const elemento = dialogo.current;
    if (!elemento) return;
    if (abierto && !elemento.open) {
      // jsdom no implementa showModal; allí basta con el atributo open.
      if (typeof elemento.showModal === 'function') elemento.showModal();
      else elemento.setAttribute('open', '');
    } else if (!abierto && elemento.open) {
      if (typeof elemento.close === 'function') elemento.close();
      else elemento.removeAttribute('open');
    }
  }, [abierto]);

  function alPulsarTecla(evento: KeyboardEvent<HTMLDialogElement>) {
    if (evento.key === 'Escape') {
      evento.preventDefault();
      onCancelar();
    }
  }

  return (
    <dialog
      ref={dialogo}
      className="dialogo"
      aria-labelledby={`${id}-titulo`}
      aria-describedby={`${id}-texto`}
      onCancel={(evento) => {
        evento.preventDefault();
        onCancelar();
      }}
      onKeyDown={alPulsarTecla}
    >
      {abierto && (
        <>
          <h2 id={`${id}-titulo`}>¿Sustituir la cartera?</h2>
          <p id={`${id}-texto`}>
            La cartera actual será sustituida por la de <b>{nombreFichero}</b>. No se puede deshacer.
          </p>
          <div className="dialogo__botones">
            <button type="button" className="boton" onClick={onCancelar} autoFocus>
              Cancelar
            </button>
            <button type="button" className="boton boton--principal" onClick={onConfirmar}>
              Sustituir
            </button>
          </div>
        </>
      )}
    </dialog>
  );
}
