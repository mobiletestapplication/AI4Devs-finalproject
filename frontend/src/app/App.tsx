import { type QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState } from 'react';

import { PantallaCartera } from '../features/cartera/PantallaCartera';
import { AvisoLegal } from '../shared/ui/AvisoLegal';
import { crearClienteConsultas } from './consultas';

const SECCIONES = ['Cartera', 'Rentabilidad', 'Estrategias', 'Backtesting', 'Recomendaciones'];

export function App({ cliente }: { cliente?: QueryClient }) {
  const [clienteConsultas] = useState(() => cliente ?? crearClienteConsultas());
  return (
    <QueryClientProvider client={clienteConsultas}>
      <div className="pagina">
        <header className="cabecera">
          <span className="marca">trAIde</span>
          <nav className="secciones" aria-label="Secciones">
            <ul>
              {SECCIONES.map((seccion, indice) => (
                <li key={seccion} aria-current={indice === 0 ? 'page' : undefined}>
                  {seccion}
                </li>
              ))}
            </ul>
          </nav>
        </header>
        <AvisoLegal />
        <main className="contenido">
          <PantallaCartera />
        </main>
      </div>
    </QueryClientProvider>
  );
}
