import { useCallback, useEffect, useState } from 'react';

import { hashDeVista, type Vista, vistaDeHash } from './vistas';

/**
 * La vista activa, guardada en `location.hash` (design F1 de fe-03-estrategias).
 *
 * Asignar el hash añade una entrada al historial, así que el botón Atrás y los enlaces
 * directos funcionan sin más código.
 */
export function useVista(): [Vista, (vista: Vista) => void] {
  const [vista, setVista] = useState<Vista>(() => vistaDeHash(window.location.hash));

  useEffect(() => {
    const alCambiarElHash = () => setVista(vistaDeHash(window.location.hash));
    window.addEventListener('hashchange', alCambiarElHash);
    return () => window.removeEventListener('hashchange', alCambiarElHash);
  }, []);

  const ir = useCallback((destino: Vista) => {
    setVista(destino);
    window.location.hash = hashDeVista(destino);
  }, []);

  return [vista, ir];
}
