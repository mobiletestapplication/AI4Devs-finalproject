import type { SenalActual } from "./api";
import { numero, valoresDelIndicador } from "./formato";

const CLASE_DE_SENAL: Record<string, string> = {
  Compra: "compra",
  Venta: "venta",
  Mantener: "mantener",
  "Sin datos suficientes": "sin-datos",
};

function EtiquetaSenal({ senal }: { senal: string }) {
  return (
    <span
      className={`etiqueta-senal etiqueta-senal--${CLASE_DE_SENAL[senal] ?? "mantener"}`}
    >
      {senal}
    </span>
  );
}

/**
 * Tabla de señales: una fila por ticker con posición abierta (design F3 de fe-03-estrategias).
 *
 * La señal es una etiqueta con texto, nunca solo color. El ticker es un botón para poder
 * elegirlo con el teclado y ver su gráfico.
 */
export function TablaSenales({
  senales,
  seleccionado,
  alElegir,
}: {
  senales: SenalActual[];
  seleccionado: string | null;
  alElegir: (ticker: string) => void;
}) {
  if (senales.length === 0) {
    return (
      <p className="senales__aviso">
        No hay posiciones abiertas con señal que mostrar.
      </p>
    );
  }
  return (
    <>
      <p className="senales__aviso">
        Pulsa un ticker para ver su histórico y sus señales en el gráfico.
      </p>
      <div className="senales__desplazable">
        <table className="tabla tabla--senales">
          <caption className="solo-lector">
            Señal de cada ticker con posición abierta
          </caption>
          <thead>
            <tr>
              <th scope="col">Ticker</th>
              <th scope="col">Señal</th>
              <th scope="col" className="numerica">
                Intensidad
              </th>
              <th scope="col">Indicador</th>
              <th scope="col">Desde</th>
            </tr>
          </thead>
          <tbody>
            {senales.map((s) => (
              <tr key={s.ticker}>
                <td>
                  <button
                    type="button"
                    className="fila-ticker"
                    aria-pressed={s.ticker === seleccionado}
                    onClick={() => alElegir(s.ticker)}
                  >
                    {s.ticker}
                  </button>
                </td>
                <td>
                  <EtiquetaSenal senal={s.senal} />
                </td>
                <td className="numerica">{numero(s.intensidad)}</td>
                <td>{valoresDelIndicador(s.valores)}</td>
                <td>{s.desde ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
