/** 配置参数行展示的共用小工具（不含各算法业务字段映射） */

export type ConfigParamRow = { label: string; value: string }

export const formatConfigNumber = (value: unknown, digits = 2): string => {
  const num = Number(value)
  if (!Number.isFinite(num)) return String(value ?? '—')
  return num.toFixed(digits)
}

export const pickParam = (
  primary: Record<string, unknown> | null | undefined,
  fallback: Record<string, unknown> | null | undefined,
  ...keys: string[]
): unknown => {
  for (const key of keys) {
    if (primary && primary[key] != null && primary[key] !== '') return primary[key]
  }
  for (const key of keys) {
    if (fallback && fallback[key] != null && fallback[key] !== '') return fallback[key]
  }
  return undefined
}

export const pushConfigRow = (
  rows: ConfigParamRow[],
  label: string,
  value: unknown,
  format?: (v: unknown) => string
) => {
  if (value == null || value === '') return
  rows.push({ label, value: format ? format(value) : String(value) })
}
