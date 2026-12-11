export const buildOptionalObjectSource = (basePath: string, objectName: unknown): string => {
  const name = typeof objectName === 'string' ? objectName.trim() : ''
  if (!name) return ''
  return `${basePath.replace(/\/+$/, '')}/${name.replace(/^\/+/, '')}`
}
