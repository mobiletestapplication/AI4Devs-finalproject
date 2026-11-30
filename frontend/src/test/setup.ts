import '@testing-library/jest-dom/vitest';

// jsdom no mide el layout, así que ResponsiveContainer de Recharts nunca da un tamaño: en los
// tests se sustituye por un contenedor que le pasa 800 x 340 px al gráfico que envuelve.
vi.mock('recharts', async (importarOriginal) => {
  const original = await importarOriginal<typeof import('recharts')>();
  const { cloneElement } = await import('react');
  return {
    ...original,
    ResponsiveContainer: ({ children }: { children: React.ReactElement }) =>
      cloneElement(children as React.ReactElement<{ width: number; height: number }>, {
        width: 800,
        height: 340,
      }),
  };
});

// ResizeObserver tampoco existe en jsdom y algunas librerías lo comprueban.
class ResizeObserverSimulado {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver ??= ResizeObserverSimulado as unknown as typeof ResizeObserver;
