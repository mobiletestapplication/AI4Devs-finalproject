import { cantidad, porcentajeConSigno, tendencia, usd, usdConSigno } from './formato';

describe('formato de la Watchlist', () => {
  it('formatea precios en USD con dos decimales', () => {
    expect(usd(1234.5)).toBe('1.234,50 USD');
    expect(usd(0.1)).toBe('0,10 USD');
  });

  it('pone signo + o − a los importes y deja el cero sin signo', () => {
    expect(usdConSigno(200)).toBe('+200,00 USD');
    expect(usdConSigno(-100)).toBe('−100,00 USD');
    expect(usdConSigno(0)).toBe('0,00 USD');
  });

  it('formatea porcentajes con signo', () => {
    expect(porcentajeConSigno(20)).toBe('+20,00 %');
    expect(porcentajeConSigno(-25)).toBe('−25,00 %');
    expect(porcentajeConSigno(0)).toBe('0,00 %');
  });

  it('muestra la cantidad con hasta 6 decimales', () => {
    expect(cantidad(10)).toBe('10');
    expect(cantidad(2.5)).toBe('2,5');
    expect(cantidad(0.123456)).toBe('0,123456');
    expect(cantidad(1500)).toBe('1.500');
  });

  it('clasifica la tendencia', () => {
    expect([tendencia(1), tendencia(-1), tendencia(0)]).toEqual(['positivo', 'negativo', 'neutro']);
  });
});
