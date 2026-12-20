import { type QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, type ReactNode, Suspense, useState } from 'react';

import { PantallaCartera } from '../features/cartera/PantallaCartera';
import { EstrategiaSeleccionadaProvider } from '../shared/estrategia/EstrategiaSeleccionada';
import { AvisoLegal } from '../shared/ui/AvisoLegal';
import { crearClienteConsultas } from './consultas';
import { Pestanas } from './Pestanas';
import { useVista } from './useVista';
import { ID_PANEL, idPestana, type Vista } from './vistas';

// Las vistas con gráficos (Recharts y Lightweight Charts, unos 650 kB) se cargan al abrirlas:
// el paquete inicial solo lleva la cartera y las pestañas.
const VistaEstrategias = lazy(() =>
  import('../features/estrategias/VistaEstrategias').then((m) => ({ default: m.VistaEstrategias })),
);
const VistaBacktesting = lazy(() =>
  import('../features/backtesting/VistaBacktesting').then((m) => ({ default: m.VistaBacktesting })),
);
const VistaRecomendaciones = lazy(() =>
  import('../features/recomendaciones/VistaRecomendaciones').then((m) => ({
    default: m.VistaRecomendaciones,
  })),
);
const VistaRentabilidad = lazy(() =>
  import('../features/rentabilidad/VistaRentabilidad').then((m) => ({ default: m.VistaRentabilidad })),
);

/** Qué se ve en cada vista (design F6 de fe-03-estrategias). */
const VISTAS_DE_LA_APP: Record<Vista, () => ReactNode> = {
  cartera: () => <PantallaCartera />,
  rentabilidad: () => <VistaRentabilidad />,
  estrategias: () => <VistaEstrategias />,
  backtesting: () => <VistaBacktesting />,
  recomendaciones: () => <VistaRecomendaciones />,
};

export function App({ cliente }: { cliente?: QueryClient }) {
  const [clienteConsultas] = useState(() => cliente ?? crearClienteConsultas());
  const [vista, ir] = useVista();
  return (
    <QueryClientProvider client={clienteConsultas}>
      <EstrategiaSeleccionadaProvider>
        <div className="pagina">
          <header className="cabecera">
            <span className="marca">trAIde</span>
          </header>
          <AvisoLegal />
          <Pestanas vista={vista} ir={ir} />
          <main className="contenido">
            <div role="tabpanel" id={ID_PANEL} aria-labelledby={idPestana(vista)}>
              <Suspense fallback={<p className="subida__nota">Cargando la vista…</p>}>
                {VISTAS_DE_LA_APP[vista]()}
              </Suspense>
            </div>
          </main>
        </div>
      </EstrategiaSeleccionadaProvider>
    </QueryClientProvider>
  );
}
