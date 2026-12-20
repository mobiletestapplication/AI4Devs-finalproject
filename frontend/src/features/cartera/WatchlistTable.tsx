import {
  type ColumnDef,
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  type SortingState,
  useReactTable,
} from "@tanstack/react-table";
import {
  type KeyboardEvent,
  type ReactNode,
  useId,
  useMemo,
  useState,
} from "react";

import type { Posicion } from "./api";
import {
  cantidad,
  porcentajeConSigno,
  tendencia,
  usd,
  usdConSigno,
} from "./formato";
import "./WatchlistTable.css";

/**
 * Tabla Watchlist (design W6 de fe-01-watchlist).
 *
 * Muestra lo que calcula el backend, sin recalcular. Las cabeceras son botones: el primer
 * clic ordena (descendente en las numéricas), el segundo invierte, y las flechas izquierda
 * y derecha mueven el foco entre cabeceras. Las filas sin precio van siempre al final.
 */

type Filtro = "todas" | "abierta" | "cerrada";

const FILTROS: readonly (readonly [Filtro, string])[] = [
  ["todas", "Todas"],
  ["abierta", "Abiertas"],
  ["cerrada", "Cerradas"],
];

/** `undefined` en lugar de `null`, para que TanStack Table deje esas filas al final. */
function opcional(valor: number | null): number | undefined {
  return valor ?? undefined;
}

function SinPrecio({ motivo, id }: { motivo: string; id: string }) {
  return (
    <span
      className="sin-precio"
      tabIndex={0}
      title={motivo}
      aria-describedby={id}
    >
      —
      <span id={id} className="solo-lector">
        {motivo}
      </span>
    </span>
  );
}

function Rendimiento({ valor, texto }: { valor: number; texto: string }) {
  return (
    <span className={`rendimiento rendimiento--${tendencia(valor)}`}>
      {texto}
    </span>
  );
}

function columnas(idTabla: string): ColumnDef<Posicion>[] {
  const motivo = (p: Posicion, fila: string, columna: string): ReactNode => (
    <SinPrecio
      motivo={p.motivo ?? "Precio no disponible"}
      id={`${idTabla}-${fila}-${columna}`}
    />
  );
  return [
    {
      id: "ticker",
      header: "Ticker",
      accessorKey: "ticker",
      sortDescFirst: false,
    },
    {
      id: "estado",
      header: "Estado",
      accessorKey: "estado",
      sortDescFirst: false,
      cell: ({ getValue }) =>
        getValue() === "abierta" ? "Abierta" : "Cerrada",
    },
    {
      id: "cantidad",
      header: "Cantidad",
      accessorKey: "cantidad",
      meta: { numerica: true },
      cell: ({ row }) => cantidad(row.original.cantidad),
    },
    {
      id: "precio_compra",
      header: "Precio de compra",
      accessorKey: "precio_compra",
      meta: { numerica: true },
      cell: ({ row }) => usd(row.original.precio_compra),
    },
    {
      id: "precio_referencia",
      header: "Precio de referencia",
      accessorFn: (p) => opcional(p.precio_referencia),
      sortUndefined: "last",
      meta: { numerica: true },
      cell: ({ row }) =>
        row.original.precio_referencia === null
          ? motivo(row.original, row.id, "precio")
          : usd(row.original.precio_referencia),
    },
    {
      id: "rendimiento_usd",
      header: "Rendimiento USD",
      accessorFn: (p) => opcional(p.rendimiento_usd),
      sortUndefined: "last",
      meta: { numerica: true },
      cell: ({ row }) => {
        const valor = row.original.rendimiento_usd;
        return valor === null ? (
          motivo(row.original, row.id, "usd")
        ) : (
          <Rendimiento valor={valor} texto={usdConSigno(valor)} />
        );
      },
    },
    {
      id: "rendimiento_pct",
      header: "Rendimiento %",
      accessorFn: (p) => opcional(p.rendimiento_pct),
      sortUndefined: "last",
      meta: { numerica: true },
      cell: ({ row }) => {
        const valor = row.original.rendimiento_pct;
        return valor === null ? (
          motivo(row.original, row.id, "pct")
        ) : (
          <Rendimiento valor={valor} texto={porcentajeConSigno(valor)} />
        );
      },
    },
    {
      id: "plusvalia",
      header: "Plusvalía",
      accessorKey: "plusvalia",
      sortDescFirst: false,
      cell: ({ row }) => {
        const tipo = row.original.plusvalia;
        return (
          <span
            className={`etiqueta etiqueta--${tipo === "Long-Term" ? "largo" : "corto"}`}
            title={
              tipo === "Long-Term"
                ? "Más de un año de tenencia"
                : "Un año o menos de tenencia"
            }
          >
            {tipo}
          </span>
        );
      },
    },
  ];
}

function moverFoco(evento: KeyboardEvent<HTMLButtonElement>) {
  if (evento.key !== "ArrowRight" && evento.key !== "ArrowLeft") return;
  const fila = evento.currentTarget.closest("tr");
  if (!fila) return;
  const botones = Array.from(
    fila.querySelectorAll<HTMLButtonElement>("button"),
  );
  const actual = botones.indexOf(evento.currentTarget);
  const paso = evento.key === "ArrowRight" ? 1 : -1;
  const siguiente = botones[(actual + paso + botones.length) % botones.length];
  evento.preventDefault();
  siguiente?.focus();
}

export function WatchlistTable({ posiciones }: { posiciones: Posicion[] }) {
  const idTabla = useId();
  const [ordenacion, setOrdenacion] = useState<SortingState>([]);
  const [filtro, setFiltro] = useState<Filtro>("todas");
  const datos = useMemo(
    () =>
      filtro === "todas"
        ? posiciones
        : posiciones.filter((p) => p.estado === filtro),
    [posiciones, filtro],
  );
  const definicion = useMemo(() => columnas(idTabla), [idTabla]);
  // TanStack Table devuelve funciones no memoizables; el compilador de React no se usa aquí.
  // eslint-disable-next-line react-hooks/incompatible-library
  const tabla = useReactTable({
    data: datos,
    columns: definicion,
    state: { sorting: ordenacion },
    onSortingChange: setOrdenacion,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    enableSortingRemoval: false,
  });

  return (
    <section className="watchlist" aria-labelledby={`${idTabla}-titulo`}>
      <div className="watchlist__cabecera">
        <h2 id={`${idTabla}-titulo`}>Watchlist</h2>
        <fieldset className="filtro">
          <legend className="solo-lector">Mostrar posiciones</legend>
          {FILTROS.map(([valor, etiqueta]) => (
            <label key={valor} className="filtro__opcion">
              <input
                type="radio"
                name={`${idTabla}-filtro`}
                value={valor}
                checked={filtro === valor}
                onChange={() => setFiltro(valor)}
              />
              {etiqueta}
            </label>
          ))}
        </fieldset>
      </div>
      <div className="watchlist__desplazable">
        <table className="tabla tabla--watchlist">
          <caption className="solo-lector">
            Posiciones de la cartera. Pulsa una cabecera para ordenar.
          </caption>
          <thead>
            {tabla.getHeaderGroups().map((grupo) => (
              <tr key={grupo.id}>
                {grupo.headers.map((cabecera) => {
                  const sentido = cabecera.column.getIsSorted();
                  const numerica = (
                    cabecera.column.columnDef.meta as { numerica?: boolean }
                  )?.numerica;
                  return (
                    <th
                      key={cabecera.id}
                      scope="col"
                      className={numerica ? "numerica" : undefined}
                      aria-sort={
                        sentido === "asc"
                          ? "ascending"
                          : sentido === "desc"
                            ? "descending"
                            : "none"
                      }
                    >
                      <button
                        type="button"
                        className="ordenar"
                        onClick={cabecera.column.getToggleSortingHandler()}
                        onKeyDown={moverFoco}
                      >
                        {flexRender(
                          cabecera.column.columnDef.header,
                          cabecera.getContext(),
                        )}
                        <span className="ordenar__flecha" aria-hidden="true">
                          {sentido === "asc"
                            ? "▲"
                            : sentido === "desc"
                              ? "▼"
                              : ""}
                        </span>
                      </button>
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {tabla.getRowModel().rows.map((fila) => (
              <tr key={fila.id}>
                {fila.getVisibleCells().map((celda) => {
                  const numerica = (
                    celda.column.columnDef.meta as { numerica?: boolean }
                  )?.numerica;
                  return (
                    <td
                      key={celda.id}
                      className={numerica ? "numerica" : undefined}
                    >
                      {flexRender(
                        celda.column.columnDef.cell,
                        celda.getContext(),
                      )}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
        {datos.length === 0 && (
          <p className="watchlist__vacia">No hay posiciones con este filtro.</p>
        )}
      </div>
      <p className="watchlist__leyenda">
        Plusvalía: <strong>Long-Term</strong> si la posición se mantiene más de
        un año; <strong>Short-Term</strong> si se mantiene un año o menos.
      </p>
    </section>
  );
}
