import { comprobarFichero, DEMASIADO_GRANDE, SOLO_XLSX, TAMANO_MAXIMO } from './comprobarFichero';

describe('comprobarFichero', () => {
  it.each([
    ['cartera.csv', 10, SOLO_XLSX],
    ['cartera.xlsx.exe', 10, SOLO_XLSX],
    ['cartera.xls', 10, SOLO_XLSX],
    ['CARTERA.XLSX', 10, null],
    ['cartera.xlsx', TAMANO_MAXIMO, null],
    ['cartera.xlsx', TAMANO_MAXIMO + 1, DEMASIADO_GRANDE],
  ])('%s de %d bytes → %s', (name, size, esperado) => {
    expect(comprobarFichero({ name, size })).toBe(esperado);
  });

  it('el máximo son 5 MiB', () => {
    expect(TAMANO_MAXIMO).toBe(5_242_880);
  });
});
