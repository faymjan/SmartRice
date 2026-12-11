/**
 * T1/B5：COG 运维与 AOI 须走 busi / 台账契约（无 DOM）。
 * 用法：node --experimental-strip-types src/api/business/prescription-task/busi-cog-aoi-contract.spec.ts
 * 或：node src/api/business/prescription-task/busi-cog-aoi-contract.spec.mjs
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))

function read(rel) {
  return readFileSync(join(here, rel), 'utf8')
}

function run() {
  const busiApi = read('./busi-api.ts')
  if (!busiApi.includes("url: '/admin/cog-transfer/page'")) {
    throw new Error('getBusiCogTransferPage must call /admin/cog-transfer/page')
  }
  if (!busiApi.includes('${BASE}/aoi/from-fields')) {
    throw new Error('buildBusiPrescriptionAoiFromFields missing')
  }

  const preview = read(
    '../../../views/system/task/cog-transfer/CogTransferPreviewDialog.vue'
  )
  if (!preview.includes('/business/busi/prescription-task/')) {
    throw new Error('COG preview URL must use busi prefix')
  }
  if (preview.includes('/business/prescription-task/${taskId}/input/cog')) {
    throw new Error('legacy COG preview prefix leaked')
  }

  const indexVue = read('../../../views/system/task/cog-transfer/index.vue')
  if (!indexVue.includes('getBusiCogTransferPage')) {
    throw new Error('cog-transfer index must use getBusiCogTransferPage')
  }

  const createHook = read(
    '../../../views/Screen/prescription-gen/hooks/usePrescriptionCreate.ts'
  )
  if (!createHook.includes('buildBusiPrescriptionAoiFromFields')) {
    throw new Error('create hook must use busi AOI API')
  }

  console.log('busi-cog-aoi-contract ok')
}

run()
