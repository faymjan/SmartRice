export interface EntityVO {
  id?: string | number
  typeId?: string | number
  name?: string
  code?: string
  status?: string
}

export interface MilitaryEntityCount {
  weaponId: string
  weaponAlias: string
  count: number
}

export type EntitySelectedEmit = (e: 'entity-selected', side: string, entity?: EntityVO) => void
