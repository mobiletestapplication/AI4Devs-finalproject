import { porcentaje, puntos, tendenciaDeProporcion, usd, usdConSigno } from './formatoEs';

describe('formato de la rentabilidad', () => {
  it('porcentaje con dos decimales y coma', () => {
    expect(porcentaje(0.21)).toBe('21,00 %');
    expect(porcentaje(0.1)).toBe('10,00 %');
    expect(porcentaje(1.2345)).toBe('123,45 %');
    expect(porcentaje(0)).toBe('0,00 %');
  });

  it('el negativo lleva el signo menos de Unicode y un cero redondeado no lleva signo', () => {
    expect(porcentaje(-0.05)).toBe('−5,00 %');
    expect(porcentaje(-0.00001)).toBe('0,00 %');
  });

  it('diferencia en puntos porcentuales con signo explícito', () => {
    expect(puntos(0.11)).toBe('+11,00 pp');
    expect(puntos(-0.034)).toBe('−3,40 pp');
    expect(puntos(0)).toBe('0,00 pp');
  });

  it('la tendencia decide el color y no se confunde con el cero redondeado', () => {
    expect(tendenciaDeProporcion(0.11)).toBe('positivo');
    expect(tendenciaDeProporcion(-0.02)).toBe('negativo');
    expect(tendenciaDeProporcion(0.00001)).toBe('neutro');
  });

  it('importes en USD con punto de millares también desde cuatro cifras', () => {
    expect(usd(1000)).toBe('1.000,00 USD');
    expect(usd(1234.5)).toBe('1.234,50 USD');
    expect(usd(1234567.891)).toBe('1.234.567,89 USD');
    expect(usdConSigno(100)).toBe('+100,00 USD');
    expect(usdConSigno(-2343.1)).toBe('\u22122.343,10 USD');
    expect(usdConSigno(0)).toBe('0,00 USD');
  });
});
