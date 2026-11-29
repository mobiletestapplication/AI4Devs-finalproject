import { FormularioSubida } from '../features/cartera/FormularioSubida';
import { AvisoLegal } from '../shared/ui/AvisoLegal';

const SECCIONES = ['Cartera', 'Rentabilidad', 'Estrategias', 'Backtesting', 'Recomendaciones'];

export function App() {
  return (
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
        <FormularioSubida />
      </main>
    </div>
  );
}
