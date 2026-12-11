import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const output = process.argv[2]
assert(output, 'Pass the real browser evidence directory')
const qa = JSON.parse(fs.readFileSync(path.join(output, 'VISUAL_QA_RESULT.json'), 'utf8'))
assert(!qa.failure, qa.failure)
assert(qa.login && qa.logout && qa.plantingPlan, 'Login/logout/route regression incomplete')
assert.equal(qa.products.length, 16)
assert.equal(new Set(qa.products.map(p => `${p.year}/${p.semanticKey}`)).size, 16)
const names = {yield:'籽粒产量', grainQuality:'籽粒蛋白质含量', grainProteinContent:'籽粒蛋白质含量',
  tilleringLai:'分蘖期叶面积指数', jointingLai:'拔节期叶面积指数', bootingLai:'孕穗期叶面积指数',
  tilleringLna:'分蘖期叶片氮积累量', jointingLna:'拔节期叶片氮积累量', bootingLna:'孕穗期叶片氮积累量'}
assert.deepEqual(qa.products.filter(p=>p.year===2026).map(p=>p.semanticKey),
  ['grainProteinContent','yield','bootingLai','jointingLai','bootingLna','jointingLna'])
for (const [year, count] of [[2024, 6], [2025, 4], [2026, 6]]) {
  assert.equal(qa.products.filter(p => p.year === year).length, count)
}
for (const product of qa.products) {
  const unit = product.semanticKey.endsWith('Lai') ? 'm²/m²' : product.semanticKey.endsWith('Lna') ? 'kg/ha' : product.semanticKey==='yield' ? '公斤/亩' : '%'
  assert.equal(product.label,names[product.semanticKey])
  assert.equal(product.unit,unit)
  assert.equal(product.legend.legendTitle,product.label)
  assert.equal(product.legend.legendUnit,unit)
  assert.equal(product.map.activeLayers.length, 1)
  assert(product.map.nonempty > 0)
  assert.equal(product.map.noncanonical, 0)
  assert.equal(product.legend.legendClasses.length, 4)
  assert.equal(product.legend.legendLongDecimalCount, 0)
  assert.equal(product.legend.legendTrailingZeroCount, 0)
  assert.equal(product.legend.legendNodataCount, 0)
  assert.equal(product.legend.brokenLegendCount, 0)
  assert.equal(product.legend.topicInfoCount, 0)
  assert.equal(product.legend.panelScrollTop, 0)
  assert(product.legend.legendRect.bottom <= product.legend.panelRect.bottom + 0.5)
  assert.equal(product.legend.separateLegendToggleCount, 0)
  assert.equal(product.legend.legendProduct, `${product.year}/${product.semanticKey}`)
  assert(fs.statSync(path.join(output, `product-${product.year}-${product.semanticKey}.png`)).size > 0)
}
for (const width of [1920, 1440]) {
  const desktop = qa.desktop[width]
  assert(desktop.open2024.triggerInLeftWing && !desktop.open2024.triggerInRightNav)
  assert(desktop.open2024.titleCenterDelta <= 1)
  assert.equal(desktop.open2024.panelLeftGap, 12)
  assert.equal(desktop.open2024.panelTopGap, 12)
  assert.equal(desktop.collapsed.legendCount, 0)
  assert.equal(desktop.collapsed.triggerExpanded, 'false')
}
assert.equal(qa.mobile.open.viewport.documentWidth, 390)
for (const state of [qa.desktop[1920].open2024, qa.desktop[1440].open2024, qa.mobile.open, ...Object.values(qa.mobile.years)]) {
  assert.equal(state.panelScrollTop, 0)
  assert(state.legendRect.bottom <= state.panelRect.bottom + 0.5)
  assert(state.legendRect.bottom <= state.viewport.height)
  assert(state.legendClasses.every(c => c.rect.width >= 48 && c.rect.height >= 22))
}
assert.equal(qa.mobile.collapsed.legendCount, 0)
assert.equal(qa.mobile.digital.legacyCount, 0)
assert(qa.mobile.digitalTools.toolbar.y>=qa.mobile.digitalTools.sidebar.bottom)
assert(qa.mobile.digitalTools.toolbar.right<=390)
assert.equal(qa.fields.apiTotal, 115)
assert.equal(qa.fields.visibleIds.length, 115)
assert.equal(qa.fields.results.length, 115)
assert.equal(new Set(qa.fields.results.map(f => f.id)).size, 115)
assert(qa.fields.results.every(f => f.locatable && f.visible && f.clickable && f.popup))
assert.equal(qa.fields.listSamples.length, 8)
assert.equal(qa.popupPolish.length,9)
for (const width of [1920,1440,390]) {
  const samples=qa.popupPolish.filter(s=>s.width===width)
  assert.deepEqual(samples.map(s=>s.position),['center','left','right'])
  for (const sample of samples) {
    assert(sample.rect.x>=0&&sample.rect.y>=0&&sample.rect.right<=width&&sample.rect.bottom<=sample.height)
    assert(!sample.anchorObstructed)
    assert(sample.blur!=='none'&&!sample.body.includes('--'))
    assert(!/[-_－]0\d{2,}/.test(sample.body))
    assert(sample.coordinates.length===2&&sample.coordinates.every(c=>c.scrollWidth<=c.clientWidth&&/^\d+\.\d{5}$/.test(c.text)))
    assert(sample.scrollHeight<=sample.clientHeight+1)
    assert(sample.position==='right'?sample.animation==='none':sample.animation.startsWith('field-popup-appear')&&sample.duration==='0.18s')
    assert(fs.statSync(path.join(output,`popup-${width}-${sample.position}-field-${sample.id}.png`)).size>0)
  }
}
assert.equal(qa.plantingPlan.visibleBusinessFieldCount,115)
assert.equal(qa.plantingPlan.single.selected,1)
assert.equal(qa.plantingPlan.multi.selected,2)
assert.equal(qa.plantingPlan.multi.ready,2)
assert.equal(qa.plantingPlan.multi.allowed,'true')
assert.equal(qa.plantingPlan.multi.blockReason,'')
assert.equal(qa.plantingPlan.hiddenBecauseMoisture,0)
assert.equal(qa.plantingPlan.hiddenBecauseBlocked,0)
assert.equal(new Set(qa.fields.results.map(f=>f.displayNumber)).size,115)
assert(qa.fields.results.every(f=>/^[1-9]\d*$/.test(f.displayNumber)&&Number(f.displayNumber)<=115))
assert.equal(new Set(qa.fields.results.map(f=>f.primarySampleId)).size,115)
assert.equal(qa.soil.fields.length,115)
assert.equal(qa.soil.batch.readyFieldCount,115)
assert.equal(qa.soil.batch.batchSubmitAllowed,true)
assert(qa.soil.fields.every(f=>f.samples.length===1&&f.samples[0].primarySample&&f.readiness.missingVariables.length===0&&f.readiness.variables.moisture_g_per_kg.value===null))
const repairedIds = ['61', '92', '14', '15', '21', '23', '25', '32', '12', '38', '46']
const repaired = repairedIds.map(id => qa.fields.results.find(f => f.id === id))
assert(repaired.every(f => f?.popup), 'Original 11 repaired fields must all be clicked')
assert.equal(qa.errors.legendHttpErrorCount, 0)
assert.equal(qa.errors.totalHttpErrorCount, 0)
assert.equal(qa.errors.exceptionErrors.length, 0)
assert.equal(qa.errors.consoleErrors.length, 0)
assert.equal(qa.errors.unexpectedWmsLoadingFailures.length, 0)
assert(qa.wmsResponses.length > 16 && qa.wmsResponses.every(r => r.status === 200))
const imageResponses = qa.wmsResponses.filter(r => /request=(GetMap|GetLegendGraphic)(?:&|$)/i.test(r.url))
assert(imageResponses.length > 16 && imageResponses.every(r => r.mimeType.startsWith('image/')))
fs.writeFileSync(path.join(output, '11-repaired-fields-regression.json'), JSON.stringify(repaired, null, 2))
const gates = {
  RESPONSIVE_1920: 'PASS', RESPONSIVE_1440: 'PASS', RESPONSIVE_390: 'PASS',
  BROWSER_PRODUCT_PASS_COUNT: qa.products.length, FIELD_VISIBLE_COUNT: qa.fields.visibleIds.length,
  FIELD_CLICK_POPUP_PASS_COUNT: qa.fields.results.length, ORIGINAL_REPAIRED_FIELD_PASS_COUNT: repaired.length,
  CULTIVATION_SINGLE_FIELD_SUPPORTED: 'YES', CULTIVATION_MULTI_FIELD_SUPPORTED: 'YES',
  CULTIVATION_FIELD_SELECTOR_MODE: 'MULTI_SELECT_CAPABLE',
  LEGEND_LONG_FLOAT_VISIBLE_COUNT: 0, LEGEND_NODATA_VISIBLE_COUNT: 0,
  LEGEND_BROKEN_IMAGE_COUNT: 0, LEGEND_HTTP_ERROR_COUNT: 0,
  PADDY_PRODUCT_NAME_CONSISTENCY_GATE:'PASS', PADDY_UNIT_CONSISTENCY_GATE:'PASS',
  USER_VISIBLE_DIMENSIONLESS_LABEL_COUNT:0, FIELD_POPUP_VISUAL_SAMPLE_COUNT:qa.popupPolish.length,
  FIELD_POPUP_VIEWPORT_CONTAINMENT_GATE:'PASS', FIELD_POPUP_TARGET_OBSTRUCTION_GATE:'PASS',
  FIELD_POPUP_MOTION_GATE:'PASS', FIELD_POPUP_REDUCED_MOTION_GATE:'PASS',
  BROWSER_AUTOMATED_GATE: 'PASS', HUMAN_SCREENSHOT_REVIEW: 'REQUIRED_SEPARATELY'
}
fs.writeFileSync(path.join(output, 'BROWSER_GATE_SUMMARY.json'), JSON.stringify(gates, null, 2))
console.log(JSON.stringify(gates, null, 2))
