import request from '@/utils/request'
import type { ResponseData } from '@/api/types'
import type { AuthorizedFarm, SpatialScopeResult } from './types'

export const getAuthorizedFarms = (): Promise<ResponseData<AuthorizedFarm[]>> =>
  request({ url: '/business/farms', method: 'GET', headers: { skipFarmContext: true } })

export const getAuthorizedFarm = (farmId: string): Promise<ResponseData<AuthorizedFarm>> =>
  request({ url: `/business/farms/${encodeURIComponent(farmId)}`, method: 'GET' })

export const getAdminFarms = (): Promise<ResponseData<AuthorizedFarm[]>> =>
  request({ url: '/admin/farm-scope/farms', method: 'GET', headers: { skipFarmContext: true } })

export const getAdminUserFarmIds = (userId: string): Promise<ResponseData<string[]>> =>
  request({
    url: `/admin/farm-scope/users/${encodeURIComponent(userId)}/farms`,
    method: 'GET',
    headers: { skipFarmContext: true }
  })

export const replaceAdminUserFarms = (userId: string, farmIds: string[]): Promise<ResponseData<void>> =>
  request({
    url: `/admin/farm-scope/users/${encodeURIComponent(userId)}/farms`,
    method: 'PUT',
    headers: { skipFarmContext: true },
    data: { userId, farmIds, confirmed: true }
  })

export const classifyFarmAoi = (data: {
  farmId: string
  geojson: string
  clipConfirmed?: boolean
}): Promise<ResponseData<SpatialScopeResult>> =>
  request({ url: '/business/farms/aoi/classify', method: 'POST', data })

export const classifyServiceAreaAoi = (data: {
  geojson: string
  clipConfirmed?: boolean
}): Promise<ResponseData<SpatialScopeResult>> =>
  request({
    url: '/business/service-area/scope/aoi',
    method: 'POST',
    headers: { skipFarmContext: true },
    data
  })
