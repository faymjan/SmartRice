/**
 * TIFFImageryProvider v2.17.5（hongfaqiu）本地 vendor。
 * @see https://github.com/hongfaqiu/TIFFImageryProvider/tree/v2.17.5
 * @see ./README.md
 */
export {
  default,
  TIFFImageryProvider,
  colorscales,
  renderColorScaleToCanvas
} from './dist/index.js'

export type {
  TIFFImageryProviderOptions,
  TIFFImageryProviderRenderOptions,
  MultiBandRenderOptions,
  SingleBandRenderOptions
} from './dist/index.js'

import type { ImageryProvider } from 'cesium'
import type { TIFFImageryProvider as TIFFImageryProviderClass } from './dist/index.js'

/** Convenience cast for Cesium.imageryLayers.addImageryProvider */
export type TIFFImageryProviderLike = TIFFImageryProviderClass & ImageryProvider
