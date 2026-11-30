import { type KeyboardEvent, useEffect, useRef } from 'react';

import './Pestanas.css';
import { ID_PANEL, idPestana, VISTAS, type Vista } from './vistas';

/**
 * Pestañas del dashboard, bajo el aviso legal (design F1 de fe-03-estrategias).
 *
 * Patrón WAI-ARIA de pestañas con activación automática: las flechas mueven el foco y
 * activan la vista, Inicio y Fin van a los extremos y solo la pestaña activa está en el orden
 * de Tab.
 */
export function Pestanas({ vista, ir }: { vista: Vista; ir: (vista: Vista) => void }) {
  const botones = useRef<Partial<Record<Vista, HTMLButtonElement | null>>>({});

  // En pantallas estrechas la lista se desplaza: la pestaña activa debe quedar a la vista.
  useEffect(() => {
    botones.current[vista]?.scrollIntoView?.({ inline: 'nearest', block: 'nearest' });
  }, [vista]);

  function activar(destino: Vista) {
    ir(destino);
    botones.current[destino]?.focus();
  }

  function alPulsar(evento: KeyboardEvent<HTMLButtonElement>, indice: number) {
    const ultimo = VISTAS.length - 1;
    const destino: Record<string, number> = {
      ArrowRight: indice === ultimo ? 0 : indice + 1,
      ArrowLeft: indice === 0 ? ultimo : indice - 1,
      Home: 0,
      End: ultimo,
    };
    const nuevo = destino[evento.key];
    if (nuevo === undefined) return;
    evento.preventDefault();
    const siguiente = VISTAS[nuevo];
    if (siguiente) activar(siguiente.id);
  }

  return (
    <nav className="pestanas" aria-label="Secciones">
      <div role="tablist" aria-label="Vistas del dashboard" className="pestanas__lista">
        {VISTAS.map((v, indice) => {
          const activa = v.id === vista;
          return (
            <button
              key={v.id}
              ref={(elemento) => {
                botones.current[v.id] = elemento;
              }}
              type="button"
              role="tab"
              id={idPestana(v.id)}
              aria-selected={activa}
              aria-controls={ID_PANEL}
              tabIndex={activa ? 0 : -1}
              className="pestanas__pestana"
              onClick={() => ir(v.id)}
              onKeyDown={(evento) => alPulsar(evento, indice)}
            >
              {v.etiqueta}
            </button>
          );
        })}
      </div>
    </nav>
  );
}
