import { useId, useMemo, useState } from 'react';

import { useEstrategiaSeleccionada } from '../../shared/estrategia/contexto';
import type { EstrategiaCatalogo } from './api';
import './Estrategias.css';
import { textoInicial, validarParametros } from './validacion';

/**
 * Selector de estrategia y de sus parámetros (design F2 y F3 de fe-03-estrategias).
 *
 * Lo que la persona escribe vive aquí; la estrategia compartida con el resto de vistas solo
 * cambia cuando **todos** los parámetros son válidos, así que mientras haya un error no se
 * recalculan las señales. `erroresApi` pinta junto al campo un `400` del servidor.
 */
export function SelectorEstrategia({
  catalogo,
  erroresApi = {},
}: {
  catalogo: EstrategiaCatalogo[];
  erroresApi?: Readonly<Record<string, string>>;
}) {
  const id = useId();
  const { seleccion, elegir } = useEstrategiaSeleccionada();
  const estrategia = catalogo.find((e) => e.id === seleccion.id) ?? catalogo[0];
  const [texto, setTexto] = useState<Record<string, string>>(() =>
    estrategia ? textoInicial(estrategia, seleccion.parametros) : {},
  );
  const validacion = useMemo(
    () => (estrategia ? validarParametros(estrategia, texto) : { errores: {}, valores: null }),
    [estrategia, texto],
  );
  if (!estrategia) return null;

  function cambiarEstrategia(nuevoId: string) {
    const nueva = catalogo.find((e) => e.id === nuevoId);
    if (!nueva) return;
    const inicial = textoInicial(nueva, {});
    setTexto(inicial);
    const { valores } = validarParametros(nueva, inicial);
    if (valores) elegir(nueva.id, valores);
  }

  function cambiarCampo(nombre: string, valor: string) {
    if (!estrategia) return;
    const siguiente = { ...texto, [nombre]: valor };
    setTexto(siguiente);
    const { valores } = validarParametros(estrategia, siguiente);
    if (valores) elegir(estrategia.id, valores);
  }

  return (
    <section className="selector" aria-labelledby={`${id}-titulo`}>
      <h3 id={`${id}-titulo`}>Estrategia seleccionada</h3>
      <div className="selector__campo">
        <label htmlFor={`${id}-estrategia`}>Estrategia</label>
        <select
          id={`${id}-estrategia`}
          value={estrategia.id}
          onChange={(evento) => cambiarEstrategia(evento.target.value)}
        >
          {catalogo.map((e) => (
            <option key={e.id} value={e.id}>
              {e.nombre}
            </option>
          ))}
        </select>
      </div>
      <p className="selector__reglas">{estrategia.descripcion}</p>
      <div className="selector__parametros">
        {estrategia.parametros.map((p) => {
          const error = validacion.errores[p.nombre] ?? erroresApi[p.nombre];
          const idCampo = `${id}-${p.nombre}`;
          return (
            <div key={p.nombre} className="selector__campo">
              <label htmlFor={idCampo}>{p.etiqueta}</label>
              <input
                id={idCampo}
                type="number"
                inputMode="numeric"
                step={1}
                min={p.minimo}
                max={p.maximo}
                value={texto[p.nombre] ?? ''}
                aria-invalid={error ? true : undefined}
                aria-describedby={error ? `${idCampo}-error` : undefined}
                onChange={(evento) => cambiarCampo(p.nombre, evento.target.value)}
              />
              {error && (
                <p id={`${idCampo}-error`} className="selector__error" role="alert">
                  {error}
                </p>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
