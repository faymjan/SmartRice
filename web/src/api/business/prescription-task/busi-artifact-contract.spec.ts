/**
 * 前端 busi 产物 URL 契约冒烟（无 DOM）。
 * 用法：与 busi-events-contract.spec.ts 相同；亦可 vitest run。
 */
import { assertBusiArtifactContract } from './busi-artifact-contract'

function run() {
  const paths = assertBusiArtifactContract('1234567890123456789')
  if (!paths.downloadTif.includes('/business/busi/prescription-task/')) {
    throw new Error(`unexpected tif url: ${paths.downloadTif}`)
  }
  if (paths.downloadTif.includes('/business/prescription-task/')) {
    throw new Error('legacy prefix leaked')
  }
  console.log('busi-artifact-contract ok', paths.downloadTif)
}

run()
