import type { DistrictTreeNode } from '@/api/geo/geo-service/types'

export interface DistrictTreeOption {
  id: string
  code: string
  name: string
  path: string
  children?: DistrictTreeOption[]
}

export const SHANGHAI_DISTRICT_CODE = '156310000'
export const DEFAULT_LOCATION = '上海市'

export const buildDistrictTreeOptions = (
  nodes: DistrictTreeNode[],
  parentPath = ''
): DistrictTreeOption[] => {
  return nodes.map((node) => {
    const path = parentPath ? `${parentPath}/${node.name}` : node.name
    const id = `${node.code}::${path}`
    return {
      id,
      code: node.code,
      name: node.name,
      path,
      children: node.children?.length ? buildDistrictTreeOptions(node.children, path) : undefined
    }
  })
}

/** 直辖市等场景下去重：上海市/上海市/黄浦区 → 上海市/黄浦区 */
export const formatLocationPath = (path: string): string => {
  const parts = path.split('/').filter(Boolean)
  const result: string[] = []
  for (const part of parts) {
    if (result[result.length - 1] !== part) {
      result.push(part)
    }
  }
  return result.join('/') || path
}

export const flattenDistrictOptions = (nodes: DistrictTreeOption[]): DistrictTreeOption[] => {
  const result: DistrictTreeOption[] = []
  const walk = (list: DistrictTreeOption[]) => {
    for (const node of list) {
      result.push(node)
      if (node.children?.length) {
        walk(node.children)
      }
    }
  }
  walk(nodes)
  return result
}

const findShanghaiKey = (flat: DistrictTreeOption[]): string | undefined => {
  return (
    flat.find((n) => n.path === DEFAULT_LOCATION && n.code === SHANGHAI_DISTRICT_CODE)?.id ||
    flat.find((n) => n.name === DEFAULT_LOCATION && n.code === SHANGHAI_DISTRICT_CODE)?.id
  )
}

export const resolveDistrictKeyByLocation = (
  nodes: DistrictTreeOption[],
  location?: string
): string | undefined => {
  if (!nodes.length) return undefined

  const flat = flattenDistrictOptions(nodes)
  const loc = String(location || '').trim()

  if (!loc) {
    return findShanghaiKey(flat)
  }

  const byFormattedPath = flat.find((n) => formatLocationPath(n.path) === loc)
  if (byFormattedPath) return byFormattedPath.id

  const byRawPath = flat.find((n) => n.path === loc)
  if (byRawPath) return byRawPath.id

  const byName = flat.filter((n) => n.name === loc)
  if (byName.length === 1) return byName[0].id
  if (byName.length > 1) {
    const shanghai = byName.find((n) => n.path === DEFAULT_LOCATION)
    if (shanghai) return shanghai.id
    return [...byName].sort((a, b) => a.path.length - b.path.length)[0]?.id
  }

  const bySuffix = flat.filter((n) => loc === n.name || loc.endsWith(`/${n.name}`))
  if (bySuffix.length === 1) return bySuffix[0].id
  if (bySuffix.length > 1) {
    return [...bySuffix].sort((a, b) => b.path.length - a.path.length)[0]?.id
  }

  return findShanghaiKey(flat)
}

export const findDistrictOptionById = (
  nodes: DistrictTreeOption[],
  id?: string
): DistrictTreeOption | undefined => {
  if (!id) return undefined
  return flattenDistrictOptions(nodes).find((n) => n.id === id)
}
