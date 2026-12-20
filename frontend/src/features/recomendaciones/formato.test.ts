import { acciones, importe, leerRiesgo, numero } from './formato';

describe('formato de recomendaciones', () => {
  it('escribe los importes con punto de millares y sin decimales si son redondos', () => {
    expect(importe(2500)).toBe('2.500 USD');
    expect(importe(1065.25)).toBe('1.065,25 USD');
    expect(importe(725.2)).toBe('725,20 USD');
    expect(importe(0)).toBe('0 USD');
    expect(numero(26.67)).toBe('26,67');
    expect(numero(22)).toBe('22');
  });

  it('concuerda acción y acciones', () => {
    expect(acciones(1)).toBe('1 acción');
    expect(acciones(25)).toBe('25 acciones');
    expect(acciones(2.5)).toBe('2,5 acciones');
  });

  it('lee el riesgo con coma o punto y solo entre 0,1 y 5', () => {
    expect(leerRiesgo('1')).toBe(1);
    expect(leerRiesgo('0,5')).toBe(0.5);
    expect(leerRiesgo(' 2.5 ')).toBe(2.5);
    expect(leerRiesgo('0,1')).toBe(0.1);
    expect(leerRiesgo('5')).toBe(5);
    for (const malo of ['', '0', '0,09', '5,01', '10', '-1', 'abc', '1e2', '1,2,3']) {
      expect(leerRiesgo(malo)).toBeNull();
    }
  });
});
