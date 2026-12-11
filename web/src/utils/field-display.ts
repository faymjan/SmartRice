/** Display only. Never use this value for API/GIS/foreign-key identity. */
export const fieldDisplayNumber = (field?: { code?: unknown; displaySequence?: unknown } | null): string => {
  const code = String(field?.code ?? '').trim()
  if (/^\d+$/.test(code)) return code.replace(/^0+(?=\d)/, '')
  const sequence = String(field?.displaySequence ?? '').trim()
  return /^[1-9]\d*$/.test(sequence) ? sequence : '--'
}
