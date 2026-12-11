export type FarmBoundaryStatus = 'VALID' | 'UNRESOLVED' | 'INVALID'

export interface AuthorizedFarm {
  id: string
  farmCode: string
  farmName: string
  locationName?: string | null
  identitySource?: string | null
  boundaryGeojson?: string | null
  boundaryStatus: FarmBoundaryStatus
  boundaryVersion: number
  boundaryHash?: string | null
  status: string
}

export interface SpatialScopeResult {
  classification: 'WITHIN' | 'PARTIAL_OVERLAP' | 'OUTSIDE' | 'UNKNOWN'
  eligible: boolean
  confirmationRequired: boolean
  scopedGeojson?: string | null
  reason?: string | null
}
