/** 雪花 ID 在 JSON 中应以 string 传递，避免 Number() 精度丢失（> 2^53-1）。 */

export const normalizeFieldId = (value: unknown): string | null => {
  if (value == null || value === '') return null
  const text = String(value).trim()
  if (!/^\d+$/.test(text) || text === '0') return null
  return text
}

export const isSameFieldId = (
  a: unknown,
  b: unknown
): boolean => {
  const left = normalizeFieldId(a)
  const right = normalizeFieldId(b)
  return left != null && right != null && left === right
}
