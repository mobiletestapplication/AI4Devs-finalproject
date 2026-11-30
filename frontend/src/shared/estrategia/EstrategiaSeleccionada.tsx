import { type ReactNode, useCallback, useMemo, useState } from 'react';

import { Contexto, ESTRATEGIA_INICIAL, type Seleccion } from './contexto';

/** Proveedor de la estrategia seleccionada (design F2 de fe-03-estrategias). */
export function EstrategiaSeleccionadaProvider({ children }: { children: ReactNode }) {
  const [seleccion, setSeleccion] = useState<Seleccion>(ESTRATEGIA_INICIAL);
  const elegir = useCallback((id: string, parametros: Readonly<Record<string, number>>) => {
    setSeleccion({ id, parametros });
  }, []);
  const valor = useMemo(() => ({ seleccion, elegir }), [seleccion, elegir]);
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}
