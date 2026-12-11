export const normalizeTdtBrowserKey = (value: unknown): string =>
  typeof value === 'string' ? value.trim() : ''

export const buildTdtUrlTemplate = (type: string, accessKey: unknown): string => {
  const key = normalizeTdtBrowserKey(accessKey)
  if (!key) {
    throw new Error('VITE_TDT_ACCESS_KEY is not configured')
  }
  return `http://t{s}.tianditu.gov.cn/DataServer?T=${type}&x={x}&y={y}&l={z}&tk=${encodeURIComponent(key)}`
}
