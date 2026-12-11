#!/usr/bin/env node
/**
 * 前端发布前强制校验闸门（verify-dist）
 *
 * 背景：曾因误用旧基线快照（r4-src）构建，导致产物静默丢失
 *   - 天地图 https 模板（退化成 http → HTTPS 页面混合内容 → 卫星底图不显示）
 *   - VITE_TDT_ACCESS_KEY 为空
 *   - 7 秒进场飞行（runInitialFieldFlight / QUADRATIC_IN_OUT）
 *   - 全域稻情竞态修复
 * 也曾因 .env 里 key 为空 / 桶名写成 geo-show-hub 而发布出错误配置。
 *
 * 用法：node scripts/verify-dist.mjs <dist目录>
 * 退出码 0 = 通过；1 = 校验失败（禁止发布）。
 */

import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

const dist = process.argv[2]
if (!dist) {
  console.error('用法: node scripts/verify-dist.mjs <dist目录>')
  process.exit(2)
}

const files = []
// 只扫描应用产物 assets/，排除 cesium/ 等第三方库
//（否则 QUADRATIC_IN_OUT 等常量会被 Cesium 自身命中，造成"飞行存在"的假阳性）
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name).replace(/\\/g, '/')
    if (statSync(p).isDirectory()) {
      if (/(^|\/)(cesium|vendor|libs)(\/|$)/.test(p)) continue
      walk(p)
    } else if (p.endsWith('.js') && p.includes('/assets/')) {
      files.push(p)
    }
  }
}
walk(dist)

const blob = files.map((f) => readFileSync(f, 'utf8')).join('\n')

const checks = [
  {
    name: '底图模板必须为 https（高德瓦片，否则 HTTPS 页面混合内容被拦截）',
    pass: blob.includes('https://webst0{s}.is.autonavi.com/appmaptile'),
    failIf: blob.includes('http://webst0{s}.is.autonavi.com/appmaptile'),
    hint: '检查 src/components/ViewerMap/utils.ts',
  },
  {
    name: 'VITE_TDT_ACCESS_KEY 必须为 32 位非空 key',
    pass: /VITE_TDT_ACCESS_KEY:"[0-9a-f]{32}"/.test(blob),
    hint: '检查构建树 .env 的 VITE_TDT_ACCESS_KEY',
  },
  {
    name: 'VITE_MINIO_BUCKET_NAME 必须为 smart-rice-assets',
    pass: blob.includes('VITE_MINIO_BUCKET_NAME:"smart-rice-assets"'),
    hint: '检查构建树 .env 的 VITE_MINIO_BUCKET_NAME',
  },
  {
    name: '7 秒进场飞行存在（QUADRATIC_IN_OUT 缓动）',
    pass: blob.includes('QUADRATIC_IN_OUT'),
    hint: '检查 ScreenMainContent.vue 的 runInitialFieldFlight',
  },
  {
    name: '3D 地形接入代码存在（Cesium ion World Terrain）',
    pass: blob.includes('VITE_CESIUM_ION_TOKEN'),
    hint: '检查 ViewerMap/utils.ts 的 loadOnlineTerrainData',
  },
]

let failed = 0
console.log(`校验目录: ${dist}  (js 文件 ${files.length} 个)`)
for (const c of checks) {
  const bad = c.failIf ? c.failIf === true : false
  const ok = c.pass && !bad
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${c.name}${ok ? '' : '  <- ' + c.hint}`)
  if (!ok) failed++
}

if (failed) {
  console.error(`\n发布闸门拦截：${failed} 项不通过，禁止发布。`)
  process.exit(1)
}
console.log('\n全部通过：可以发布。')
process.exit(0)
