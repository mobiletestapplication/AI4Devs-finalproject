import { type QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';

import { EstrategiaSeleccionadaProvider } from '../shared/estrategia/EstrategiaSeleccionada';
import { clienteDePrueba } from './consultas';

/** Una vista con la caché de consultas y la estrategia compartida, como dentro de `App`. */
export function renderConProveedores(ui: ReactElement, cliente: QueryClient = clienteDePrueba()) {
  const envolver = (contenido: ReactElement) => (
    <QueryClientProvider client={cliente}>
      <EstrategiaSeleccionadaProvider>{contenido}</EstrategiaSeleccionadaProvider>
    </QueryClientProvider>
  );
  const vista = render(envolver(ui));
  // `rerender` conserva los proveedores, como si se navegara entre vistas.
  return { cliente, ...vista, rerender: (nuevo: ReactElement) => vista.rerender(envolver(nuevo)) };
}
