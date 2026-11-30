import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import type { ReactElement } from 'react';

/** Cliente de consultas nuevo por test, sin reintentos para que los errores lleguen enseguida. */
export function clienteDePrueba(): QueryClient {
  return new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
}

export function renderConConsultas(ui: ReactElement, cliente: QueryClient = clienteDePrueba()) {
  return {
    cliente,
    ...render(<QueryClientProvider client={cliente}>{ui}</QueryClientProvider>),
  };
}
