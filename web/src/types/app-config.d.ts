export type PrescriptionRgbExtentConfig = {
  extentWhiteboxMaxBytes: number
  extentGeotiffMaxBytes: number
  extentHeaderProbeMaxBytes: number
}

export type AppRuntimeConfig = {
  prescriptionRgb?: Partial<PrescriptionRgbExtentConfig>
}

declare global {
  interface Window {
    __APP_CONFIG__?: AppRuntimeConfig
  }
}

export {}
