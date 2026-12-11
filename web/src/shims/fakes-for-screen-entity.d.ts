declare module '@/api/entity-management/types' {
  export interface AddEntityFormData { [k: string]: any }
  export interface EditEntityFormData { [k: string]: any }
  export interface CountBySideQuery { [k: string]: any }
  export interface EntityVO { id?: string | number; typeId?: string | number; [k: string]: any }
}

declare module '@/api/entity-management' {
  import type { AddEntityFormData, EditEntityFormData } from '@/api/entity-management/types'
  export function addEntity(data: AddEntityFormData): Promise<{ code: number; msg?: string; data?: any }>
  export function updateEntityById(data: EditEntityFormData): Promise<{ code: number; msg?: string; data?: any }>
  export function deleteEntity(id: string | number): Promise<{ code: number; msg?: string; data?: any }>
}

declare module '@/components/viewer-map' {
  export function showLoading(): { close: () => void }
}

declare module '@/hooks/useDownloadZip' {
  export function downloadZip(opts: {
    url: string
    typeName?: string
    onProgress?: (p: number) => void
    onSuccess?: (fileName: string) => void
    onError?: (err: any) => void
  }): Promise<void>
}

declare module '@/api/model-resource/model-url' {
  export function getWeaponResource(id: string | number | undefined): Promise<{ code: number; data?: any; msg?: string }>
}

declare module '@/api/model-resource/model-url/types' {
  export interface WeaponResourceVo { name?: string; compressUrl?: string }
}

declare module '@/common' {
  export const loadingSvg: string
}

declare module 'lodash-es' {
  export function omitBy<T extends object>(obj: T, predicate: (v: any, k: keyof T) => boolean): Partial<T>
  export function isNil(v: any): v is null | undefined
}

