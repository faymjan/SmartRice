// Real Chrome/CDP acceptance for one prescription = one final parent report.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'

const output = process.env.SMART_RICE_E2E_OUTPUT_DIR
const contextPath = process.env.SMART_RICE_CULTIVATION_INPUT_CONTEXT
const base = process.env.SMART_RICE_E2E_URL || 'http://127.0.0.1:16542'
const cdpPort = process.env.SMART_RICE_CDP_PORT || '19229'
assert(output && contextPath, 'evidence directory and genuine saved input context are required')
fs.mkdirSync(output, { recursive: true })
const context = JSON.parse(fs.readFileSync(contextPath, 'utf8')).rows[0]
assert(context?.inputParams, 'genuine saved cultivation input context is missing')

const tabs = await fetch(`http://127.0.0.1:${cdpPort}/json/list`).then((response) => response.json())
const page = tabs.find((tab) => tab.type === 'page')
assert(page?.webSocketDebuggerUrl, 'real Chrome page target is unavailable')
const socket = new WebSocket(page.webSocketDebuggerUrl)
await new Promise((resolve, reject) => {
  socket.addEventListener('open', resolve, { once: true })
  socket.addEventListener('error', reject, { once: true })
})

let commandId = 0
const pending = new Map()
const consoleErrors = []
const network = []
socket.addEventListener('message', ({ data }) => {
  const message = JSON.parse(data)
  if (message.id) {
    const waiter = pending.get(message.id)
    pending.delete(message.id)
    if (waiter) message.error ? waiter.reject(Error(message.error.message)) : waiter.resolve(message.result)
  }
  if (message.method === 'Runtime.exceptionThrown') consoleErrors.push(message.params.exceptionDetails.text)
  if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') {
    consoleErrors.push(message.params.args.map((item) => item.description || item.value).join(' '))
  }
  if (message.method === 'Network.responseReceived') {
    const response = message.params.response
    if (response.url.startsWith(base)) network.push({ path: new URL(response.url).pathname, status: response.status })
  }
})
const send = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++commandId
  pending.set(id, { resolve, reject })
  socket.send(JSON.stringify({ id, method, params }))
})
const evaluate = async (expression) => {
  const response = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
  if (response.exceptionDetails) throw Error(response.exceptionDetails.exception?.description || response.exceptionDetails.text)
  return response.result.value
}
const delay = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds))
const until = async (expression, attempts = 160) => {
  for (let index = 0; index < attempts; index++) {
    if (await evaluate(expression)) return
    await delay(250)
  }
  throw Error(`UI timeout: ${expression}`)
}
const mouse = async (point) => {
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', ...point })
  for (const type of ['mousePressed', 'mouseReleased']) {
    await send('Input.dispatchMouseEvent', { type, ...point, button: 'left', clickCount: 1 })
  }
}
const clickText = async (text, scope = 'document') => {
  await delay(500)
  const point = await evaluate(`(() => {
    const element = [...${scope}.querySelectorAll('button')].find((item) => item.textContent.trim() === ${JSON.stringify(text)} && item.getBoundingClientRect().width)
    if (!element) throw Error('missing button ${text}')
    const rect = element.getBoundingClientRect()
    return { x: rect.x + rect.width / 2, y: rect.y + rect.height / 2 }
  })()`)
  await mouse(point)
}
const screenshot = async (name) => {
  const response = await send('Page.captureScreenshot', { format: 'png', fromSurface: true })
  fs.writeFileSync(path.join(output, `${name}.png`), Buffer.from(response.data, 'base64'))
}
const api = (code) => evaluate(`(async () => { const api = await import('/src/api/business/planting-plan/index.ts'); ${code} })()`)
const save = (name, value) => fs.writeFileSync(path.join(output, name), JSON.stringify(value, null, 2))
const report = { gate: 'BLOCKED', cases: [], consoleErrors, network, responsive: [] }

try {
  await send('Page.enable')
  await send('Runtime.enable')
  await send('Network.enable')
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false })
  // The dedicated QA Chrome profile may retain a prior token. Clear it before
  // loading /login so old in-flight requests cannot receive a forced-offline
  // response and race with the newly established QA session.
  await send('Network.clearBrowserCookies')
  await send('Storage.clearDataForOrigin', { origin: base, storageTypes: 'local_storage,session_storage' })
  await send('Page.navigate', { url: `${base}/login` })
  // A still-valid QA token makes the router redirect /login immediately. The
  // acceptance must work in both a clean and an already-authenticated Chrome
  // profile, then explicitly refresh the session with the dedicated QA account.
  await until(`location.origin === ${JSON.stringify(base)} && document.readyState === 'complete'`)
  let password = process.env.SMART_RICE_E2E_PASSWORD
  delete process.env.SMART_RICE_E2E_PASSWORD
  assert(password, 'real local QA account password is required')
  await evaluate(`(async () => {
    const loginApi = await import('/src/api/auth/index.ts')
    const rsa = await import('/src/utils/rsa.ts')
    const auth = await import('/src/utils/auth.ts')
    const login = await loginApi.postUserLogin({ userAccount: 'smartRiceAdminLocalQa', encryptedPassword: rsa.encryptByPublicKey(${JSON.stringify(password)}) })
    if (login.code !== 200 || !login.data?.tokenValue) throw Error('real QA authentication failed')
    auth.setToken(login.data.tokenValue)
    const me = await loginApi.getCurrentUser()
    if (me.code !== 200) throw Error('real account lookup failed')
  })()`)
  password = ''
  consoleErrors.length = 0
  network.length = 0

  const runId = `cult-parent-${Date.now()}`
  const cases = [
    { key: 'single', fieldIds: ['1'] },
    { key: 'three', fieldIds: ['1', '2', '3'] },
    { key: 'ten', fieldIds: Array.from({ length: 10 }, (_, index) => String(index + 1)) },
  ]
  for (const current of cases) {
    const name = `CULT-PARENT-${current.key.toUpperCase()}-${runId}`
    const body = {
      farmId: '2100812920000000001',
      planName: name,
      planDesc: 'Real-field local QA for one parent prescription report; no soil reassignment.',
      fieldIds: current.fieldIds,
      inputParams: context.inputParams,
      autoExecute: false,
      testOnly: true,
      testRunId: runId,
    }
    const created = await api(`return api.createPlantingPlan(${JSON.stringify(body)})`)
    assert.equal(created.code, 200)
    const planId = String(created.data)
    const startedAt = Date.now()
    const submitted = await api(`return api.analyzePlantingPlan(${JSON.stringify(planId)})`)
    assert.equal(submitted.code, 200)

    const firstProgress = await api(`return api.getPlantingPlanProgress(${JSON.stringify(planId)})`)
    assert.equal(firstProgress.code, 200)
    const progressPayloadBytes = JSON.stringify(firstProgress).length
    assert(progressPayloadBytes < 20_000, `progress payload is too heavy: ${progressPayloadBytes}`)
    assert(firstProgress.data.resultJson == null)
    assert(firstProgress.data.resultSummary == null)

    let detail
    for (let attempt = 0; attempt < 180; attempt++) {
      // Detail is read-only: multi-field advancement must continue in the backend scheduler.
      detail = (await api(`return api.getPlantingPlanById(${JSON.stringify(planId)})`)).data
      if (['success', 'failed'].includes(detail.status)) break
      await delay(2000)
    }
    assert.equal(detail.status, 'success', detail.errorMessage || `${current.key} execution incomplete`)
    save(`${current.key}-persisted-result.json`, detail)
    const elapsedMs = Date.now() - startedAt
    assert.equal(detail.pdfObjectKey, `planting-plan/${planId}/result_plan.pdf`)
    const fields = current.fieldIds.length === 1 ? [] : detail.resultJson.fields
    if (fields.length) {
      assert.equal(detail.resultJson.schema, 'CULTIVATION_PARENT_REPORT_V1')
      assert.equal(fields.length, current.fieldIds.length)
      assert.deepEqual(fields.map((field) => field.fieldId), current.fieldIds)
      assert.equal(new Set(fields.map((field) => field.taskId)).size, fields.length)
      assert.equal(new Set(fields.map((field) => field.reportId)).size, fields.length)
      assert(fields.every((field) => field.status === 'SUCCESS'))
      assert(fields.every((field) => !field.pdfObjectKey))
      // Backend serializes Java Long values as strings for JavaScript safety.
      assert(fields.every((field) => Number(field.metrics.pdfDownloadMs) === 0))
      assert(fields.every((field) => Number(field.metrics.objectStorageUploadMs) === 0))
      assert(fields.every((field) => field.inputPayload.externalSoil.moisture_g_per_kg === null))
      assert.equal(detail.resultJson.parentReport.fieldCount, fields.length)
    } else {
      assert.equal(detail.resultJson.plan.original_input.externalSoil.moisture_g_per_kg, null)
    }
    const pdf = await api(`const blob = await api.downloadPlantingPlanPdf(${JSON.stringify(planId)}); const bytes = await blob.arrayBuffer(); const view = new Uint8Array(bytes); let binary = ''; for (let offset = 0; offset < view.length; offset += 32768) binary += String.fromCharCode(...view.subarray(offset, offset + 32768)); return { size: bytes.byteLength, magic: new TextDecoder().decode(bytes.slice(0, 5)), sha256: [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))].map((byte) => byte.toString(16).padStart(2, '0')).join(''), base64: btoa(binary) }`)
    assert(pdf.size > 1000 && pdf.magic === '%PDF-')
    fs.writeFileSync(path.join(output, `${current.key}-parent-report.pdf`), Buffer.from(pdf.base64, 'base64'))
    delete pdf.base64
    report.cases.push({ key: current.key, planId, fieldCount: current.fieldIds.length, elapsedMs, progressPayloadBytes, pdf })
  }

  const ten = report.cases.find((item) => item.key === 'ten')
  await send('Page.navigate', { url: `${base}/screen/planting-plan` })
  await until("Boolean(document.querySelector('input[placeholder=\"方案名称\"]'))")
  // testOnly plans are intentionally excluded from the normal history query.
  // Exercise the actual mounted page's detail handler so the real component,
  // real API and persisted test-only plan are rendered without weakening that
  // production list boundary or synthesizing a static test page.
  await evaluate(`(() => {
    let instance = document.querySelector('.planting-plan-page')?.__vueParentComponent
    while (instance && !instance.setupState?.handleDetailHistory) instance = instance.parent
    if (!instance?.setupState?.handleDetailHistory) throw Error('mounted planting-plan detail handler unavailable')
    instance.setupState.handleDetailHistory({ id: ${JSON.stringify(ten.planId)} })
  })()`)
  await until(`document.querySelector('input[placeholder="请输入方案名称"]')?.value === ${JSON.stringify(`CULT-PARENT-TEN-${runId}`)}`)
  await evaluate(`(() => {
    let instance = document.querySelector('.planting-plan-page')?.__vueParentComponent
    while (instance && !instance.setupState?.handleViewResult) instance = instance.parent
    if (!instance?.setupState?.handleViewResult) throw Error('mounted planting-plan result handler unavailable')
    instance.setupState.handleViewResult()
  })()`)
  await until("Boolean(document.querySelector('.result-summary-panel'))")
  assert.equal(await evaluate("document.querySelectorAll('[data-testid=cultivation-field-result-selector]').length"), 1)
  assert((await evaluate("document.querySelector('.result-summary-panel').innerText")).includes('结构化结果'))

  for (const [width, height] of [[1920, 1080], [1440, 900], [390, 844]]) {
    await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: width === 390 })
    await delay(width === 1920 ? 2200 : 900)
    const visual = await evaluate(`(() => { const element = document.querySelector('.result-summary-panel'); const rect = element.getBoundingClientRect(); return { width: innerWidth, scrollWidth: document.documentElement.scrollWidth, rect: { x: rect.x, right: rect.right, y: rect.y, bottom: rect.bottom }, brokenImages: [...document.images].filter((image) => image.complete && !image.naturalWidth).length } })()`)
    assert(visual.scrollWidth <= width && visual.rect.x >= 0 && visual.rect.right <= width)
    assert.equal(visual.brokenImages, 0)
    report.responsive.push(visual)
    await screenshot(`cultivation-parent-report-${width}`)
  }
  report.gate = 'PASS'
  report.runId = runId
  report.parentReportCount = report.cases.length
  report.perFieldPdfUploadCount = 0
  report.realTenFieldTotalMs = ten.elapsedMs
} catch (error) {
  report.failure = error.message
  await screenshot('cultivation-parent-report-failure').catch(() => {})
} finally {
  save('cultivation-parent-report-browser.json', report)
  socket.close()
}

console.log(JSON.stringify({ gate: report.gate, failure: report.failure, cases: report.cases, responsive: report.responsive, consoleErrors, networkErrors: network.filter((item) => item.status >= 400) }, null, 2))
if (report.gate !== 'PASS') process.exitCode = 1
