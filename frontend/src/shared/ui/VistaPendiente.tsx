import './VistaPendiente.css';

/**
 * Vista de una pestaña que todavía no está construida (design F6 de fe-03-estrategias).
 * Backtesting (FE-04) y Recomendaciones (FE-05) la sustituyen en el mapa de vistas de `App`.
 */
export function VistaPendiente({ titulo }: { titulo: string }) {
  return (
    <section className="vista-pendiente" aria-labelledby="vista-pendiente-titulo">
      <h2 id="vista-pendiente-titulo">{titulo}</h2>
      <p>Esta sección estará disponible próximamente.</p>
    </section>
  );
}
