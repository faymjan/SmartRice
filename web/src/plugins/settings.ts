import type { PrescriptionRgbExtentConfig } from '@/types/app-config'

const MB = 1024 * 1024

/** whitebox-wasm 策略上限默认值：2048MB */
const DEFAULT_WHITEBOX_MAX_BYTES = 2048 * MB
/** geotiff.js 兜底上限默认值：128MB */
const DEFAULT_GEOTIFF_MAX_BYTES = 128 * MB
/** 单次头探测 slice 上限默认值：8MB */
const DEFAULT_HEADER_PROBE_MAX_BYTES = 8 * MB

const ABS_MIN_BYTES = 1024
const ABS_WHITEBOX_MAX = 4096 * MB
const ABS_GEOTIFF_MAX = 512 * MB
const ABS_HEADER_PROBE_MAX = 16 * MB

function clampInt(raw: unknown, fallback: number, min: number, max: number): number {
  const n = Number(raw)
  if (!Number.isFinite(n) || n <= 0) return fallback
  return Math.min(max, Math.max(min, Math.floor(n)))
}

function readRuntimeConfig(): Window['__APP_CONFIG__'] {
  if (typeof window === 'undefined') return undefined
  return window.__APP_CONFIG__
}

/**
 * RGB 选文件本地范围解析阈值（来自 public/config.js，缺省用内置默认）。
 */
export function getPrescriptionRgbExtentSettings(): PrescriptionRgbExtentConfig {
  const fromRuntime = readRuntimeConfig()?.prescriptionRgb ?? {}

  let whiteboxMax = clampInt(
    fromRuntime.extentWhiteboxMaxBytes,
    DEFAULT_WHITEBOX_MAX_BYTES,
    ABS_MIN_BYTES,
    ABS_WHITEBOX_MAX
  )
  let geotiffMax = clampInt(
    fromRuntime.extentGeotiffMaxBytes,
    DEFAULT_GEOTIFF_MAX_BYTES,
    ABS_MIN_BYTES,
    ABS_GEOTIFF_MAX
  )
  const headerProbeMax = clampInt(
    fromRuntime.extentHeaderProbeMaxBytes,
    DEFAULT_HEADER_PROBE_MAX_BYTES,
    64 * 1024,
    ABS_HEADER_PROBE_MAX
  )

  // geotiff 兜底不应大于 whitebox 主路径上限
  if (geotiffMax > whiteboxMax) {
    geotiffMax = whiteboxMax
  }

  return {
    extentWhiteboxMaxBytes: whiteboxMax,
    extentGeotiffMaxBytes: geotiffMax,
    extentHeaderProbeMaxBytes: headerProbeMax
  }
}

export function formatBytesAsMb(bytes: number): string {
  return `${Math.round(bytes / MB)}MB`
}
