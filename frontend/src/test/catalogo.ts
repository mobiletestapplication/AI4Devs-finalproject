import type { EstrategiaCatalogo } from '../features/estrategias/api';

export const CATALOGO: EstrategiaCatalogo[] = [
  {
    id: 'rsi',
    nombre: 'RSI de Wilder',
    indicador: 'RSI',
    descripcion:
      'Compra si el RSI de la última sesión es inferior al umbral de sobreventa, Venta si es superior al de sobrecompra y Mantener en otro caso.',
    parametros: [
      { nombre: 'periodo', etiqueta: 'Periodo', defecto: 14, minimo: 2, maximo: 100 },
      { nombre: 'sobreventa', etiqueta: 'Sobreventa', defecto: 30, minimo: 1, maximo: 50 },
      { nombre: 'sobrecompra', etiqueta: 'Sobrecompra', defecto: 70, minimo: 50, maximo: 99 },
    ],
  },
  {
    id: 'cruce-medias',
    nombre: 'Cruce de medias',
    indicador: 'SMA',
    descripcion:
      'Compra si la media móvil simple corta está por encima de la larga en la última sesión, Venta si está por debajo y Mantener si son iguales.',
    parametros: [
      { nombre: 'media_corta', etiqueta: 'Media corta', defecto: 50, minimo: 2, maximo: 200 },
      { nombre: 'media_larga', etiqueta: 'Media larga', defecto: 200, minimo: 3, maximo: 400 },
    ],
  },
];
