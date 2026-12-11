/**
 * 前端 busi SSE 契约冒烟（无 DOM）：node 可跑。
 * 用法：pnpm exec tsx src/api/business/prescription-task/busi-events-contract.spec.ts
 * 或在无 tsx 时由构建期人工核对 assertBusiEventsContract。
 */
import { assertBusiEventsContract } from './busi-events-contract'

function run() {
  // getToken 可能为空，Authorization 仍以 Bearer 开头
  const { url, headers } = assertBusiEventsContract('1234567890123456789')
  if (!url.includes('/business/busi/prescription-task/1234567890123456789/events')) {
    throw new Error(`unexpected url: ${url}`)
  }
  if (!headers.Authorization.startsWith('Bearer ')) {
    throw new Error('missing Bearer')
  }
  console.log('busi-events-contract ok', url)
}

run()
