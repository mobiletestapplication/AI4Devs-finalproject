import { useId, useState } from 'react';

/**
 * Icono de aviso (fiscal o de wash sale). El texto sale al pasar el cursor (`title`) y al
 * pulsarlo o activarlo con el teclado. Está siempre en el DOM, enlazado con `aria-controls`,
 * y se muestra debajo de la cabecera de la operación, sin posición absoluta.
 */
export function AvisoIcono({ etiqueta, texto }: { etiqueta: string; texto: string }) {
  const id = useId();
  const [abierto, setAbierto] = useState(false);
  return (
    <span className="rec-aviso">
      <button
        type="button"
        className="rec-aviso__boton"
        aria-label={etiqueta}
        aria-expanded={abierto}
        aria-controls={id}
        title={texto}
        onClick={() => setAbierto((a) => !a)}
      >
        <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
          <path d="M8 1.5 15 14H1L8 1.5Z" stroke="currentColor" strokeWidth="1.5" />
          <path d="M8 6v3.5M8 11.25v.5" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      </button>
      <span id={id} className="rec-aviso__texto" hidden={!abierto}>
        {texto}
      </span>
    </span>
  );
}
