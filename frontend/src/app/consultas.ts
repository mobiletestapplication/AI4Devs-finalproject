import { QueryClient } from '@tanstack/react-query';

/** Cliente de consultas de la aplicación (design W4 de fe-01-watchlist). */
export function crearClienteConsultas(): QueryClient {
  return new QueryClient({
    defaultOptions: { queries: { staleTime: 60_000, refetchOnWindowFocus: false } },
  });
}
