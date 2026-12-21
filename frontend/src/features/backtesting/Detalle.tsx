import { tendenciaDeValor, usd, usdConSigno } from '../../shared/ui/formatoEs';
import type { Backtest, Operacion } from './api';

export function Mejoras({ mejoras }: { mejoras: string[] }) {
  return (
    <section aria-labelledby="titulo-mejoras">
      <h3 id="titulo-mejoras">Propuestas de mejora</h3>
      {mejoras.length === 0 ? (
        <p className="backtesting__nota">No hay propuestas de mejora para este resultado.</p>
      ) : (
        <ul className="mejoras">
          {mejoras.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
    </section>
  );
}

export function TablaOperaciones({ etiqueta, operaciones }: { etiqueta: string; operaciones: Operacion[] }) {
  return (
    <section aria-labelledby="titulo-operaciones">
      <h3 id="titulo-operaciones">Operaciones simuladas de {etiqueta}</h3>
      {operaciones.length === 0 ? (
        <p className="backtesting__nota">Esta estrategia no ha operado en el periodo.</p>
      ) : (
        <div className="rentabilidad__desplazable">
          <table className="tabla tabla--operaciones">
            <caption className="solo-lector">Operaciones simuladas de {etiqueta}</caption>
            <thead>
              <tr>
                <th scope="col">Ticker</th>
                <th scope="col">Entrada</th>
                <th scope="col" className="numerica">Precio de entrada</th>
                <th scope="col">Salida</th>
                <th scope="col" className="numerica">Precio de salida</th>
                <th scope="col" className="numerica">Resultado</th>
              </tr>
            </thead>
            <tbody>
              {operaciones.map((o, i) => (
                <tr key={`${o.ticker}-${o.fecha_entrada}-${i}`}>
                  <th scope="row">{o.ticker}</th>
                  <td>{o.fecha_entrada}</td>
                  <td className="numerica">{usd(o.precio_entrada)}</td>
                  <td>{o.fecha_salida ?? 'Abierta'}</td>
                  <td className="numerica">{o.precio_salida === null ? '—' : usd(o.precio_salida)}</td>
                  <td className="numerica">
                    <span className={`rendimiento rendimiento--${tendenciaDeValor(o.resultado)}`}>
                      {usdConSigno(o.resultado)}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export function AvisoSesgo({ aviso }: { aviso: Backtest['aviso_sesgo'] }) {
  return (
    <div className="aviso-sesgo">
      <p>{aviso.mensaje}</p>
      {aviso.tickers.length > 0 && (
        <details className="ayuda">
          <summary>Tickers comprados después del inicio de la simulación ({aviso.tickers.length})</summary>
          <ul>
            {aviso.tickers.map((t) => (
              <li key={t.ticker}>
                {t.ticker}: se opera en la simulación desde {t.inicio_simulacion}, aunque se compró por primera vez el{' '}
                {t.primera_compra}
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

