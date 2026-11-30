import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

/** Directorio donde se generan los XLSX de los tests (no se versionan). */
export const DIRECTORIO_XLSX = join(import.meta.dirname, '..', 'test-results', 'xlsx');

const RAIZ = join(import.meta.dirname, '..', '..');
const PROYECTO = process.env.E2E_PROYECTO_COMPOSE ?? 'traide-e2e';

const URL_BASE = process.env.E2E_URL ?? 'http://localhost:8090';

function compose(...argumentos: string[]): void {
  execFileSync(
    'docker',
    ['compose', '-p', PROYECTO, '-f', 'compose.yaml', '-f', 'compose.e2e.yaml', ...argumentos],
    {
      cwd: RAIZ,
      stdio: 'inherit',
      env: { ...process.env, POSTGRES_PASSWORD: process.env.POSTGRES_PASSWORD ?? 'e2e' },
    },
  );
}

async function esperarApi(): Promise<void> {
  const limite = Date.now() + 60_000;
  while (Date.now() < limite) {
    try {
      if ((await fetch(`${URL_BASE}/api/openapi.json`)).ok) return;
    } catch {
      // la API aún no responde
    }
    await new Promise((resolver) => setTimeout(resolver, 500));
  }
  throw new Error('La API de los E2E no responde');
}

/**
 * Antes de los tests: genera los XLSX con el generador de be-01a, deja la BD sin cartera,
 * para que el primer test vea la pantalla vacía aunque la pila ya estuviera en marcha, y
 * reinicia la API para vaciar su límite de 5 importaciones por minuto, que está en memoria
 * y que un recorrido completo agota.
 */
export default async function preparar(): Promise<void> {
  execFileSync('uv', ['run', 'python', '-m', 'tests.fixtures.e2e', DIRECTORIO_XLSX], {
    cwd: join(RAIZ, 'backend'),
    stdio: 'inherit',
  });
  compose(
    'exec', '-T', 'db', 'psql', '-U', 'traide', '-d', 'traide', '-c',
    'TRUNCATE cartera_vigente, posicion, importacion CASCADE',
  );
  compose('restart', 'api');
  await esperarApi();
}
