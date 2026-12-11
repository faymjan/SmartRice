// Repeatable real-backend cultivation performance harness.
// It creates LOCAL_ONLY test plans from one frozen genuine input context and
// records persisted per-field instrumentation; it never rebinds soil samples.
import assert from 'node:assert/strict'
import crypto from 'node:crypto'
import fs from 'node:fs'
import path from 'node:path'

const backend = (process.env.SMART_RICE_PERF_BACKEND_URL || 'http://127.0.0.1:12656').replace(/\/$/, '')
const outputDir = process.env.SMART_RICE_PERF_OUTPUT_DIR
const contextPath = process.env.SMART_RICE_CULTIVATION_INPUT_CONTEXT
const publicKeyPath = process.env.SMART_RICE_RSA_PUBLIC_KEY_FILE
const label = process.env.SMART_RICE_PERF_LABEL || 'C1'
const formalRuns = Number(process.env.SMART_RICE_PERF_FORMAL_RUNS || 3)
const fieldIds = (process.env.SMART_RICE_PERF_FIELD_IDS || '1,2,3,4,5,6,7,8,9,10').split(',')
assert(outputDir && contextPath && publicKeyPath, 'output, input context and RSA public key are required')
fs.mkdirSync(outputDir, { recursive: true })

let password = process.env.SMART_RICE_E2E_PASSWORD
delete process.env.SMART_RICE_E2E_PASSWORD
assert(password, 'real local QA account password is required')
const publicKey = fs.readFileSync(publicKeyPath, 'utf8')
const encryptedPassword = crypto.publicEncrypt(
  { key: publicKey, padding: crypto.constants.RSA_PKCS1_PADDING },
  Buffer.from(password, 'utf8'),
).toString('base64')
password = ''

const context = JSON.parse(fs.readFileSync(contextPath, 'utf8')).rows[0]
assert(context?.inputParams, 'genuine saved cultivation input context is missing')
const farmId = '2100812920000000001'
const request = async (route, options = {}) => {
  const response = await fetch(`${backend}${route}`, {
    ...options,
    signal: AbortSignal.timeout(120_000),
    headers: { 'content-type': 'application/json', ...options.headers },
  })
  const body = await response.json()
  assert.equal(response.ok, true, `${route}: HTTP ${response.status}`)
  assert.equal(body.code, 200, `${route}: ${body.msg || body.message || 'request failed'}`)
  return body.data
}

const login = await request('/auth/login', {
  method: 'POST',
  body: JSON.stringify({ userAccount: 'smartRiceAdminLocalQa', encryptedPassword }),
})
const token = login.tokenValue
assert(token, 'QA login did not return token')
const authHeaders = { Authorization: `Bearer ${token}`, satoken: token, 'X-Farm-Id': farmId }
const api = (route, options = {}) => request(route, { ...options, headers: { ...authHeaders, ...options.headers } })

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const stable = (value) => {
  if (Array.isArray(value)) return value.map(stable)
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.keys(value).sort().map((key) => [key, stable(value[key])]))
  }
  return value
}
const sha256 = (value) => crypto.createHash('sha256').update(JSON.stringify(stable(value))).digest('hex')
const percentile = (values, quantile) => {
  const sorted = [...values].sort((a, b) => a - b)
  return sorted[Math.min(sorted.length - 1, Math.ceil(sorted.length * quantile) - 1)]
}

const runOne = async (runType, runIndex) => {
  const runId = `cult-perf-${label.toLowerCase()}-${Date.now()}-${runIndex}`
  const created = await api('/business/planting-plan', {
    method: 'POST',
    body: JSON.stringify({
      farmId,
      planName: `CULT-PERF-${label}-${runType.toUpperCase()}-${runIndex}-${runId}`,
      planDesc: 'Bounded-concurrency performance evidence; genuine inputs; no soil rebinding.',
      fieldIds,
      inputParams: context.inputParams,
      autoExecute: false,
      testOnly: true,
      testRunId: runId,
    }),
  })
  const planId = String(created)
  const startedAt = Date.now()
  await api(`/business/planting-plan/${planId}/analyze`, { method: 'POST' })
  let detail
  for (let attempt = 0; attempt < 900; attempt += 1) {
    detail = await api(`/business/planting-plan/${planId}`)
    if (detail.status === 'success' || detail.status === 'failed') break
    await sleep(500)
  }
  const observedWallMs = Date.now() - startedAt
  assert.equal(detail?.status, 'success', detail?.errorMessage || 'cultivation run incomplete')
  const result = typeof detail.resultJson === 'string' ? JSON.parse(detail.resultJson) : detail.resultJson
  const resultFields = result.schema === 'CULTIVATION_PARENT_REPORT_V1'
    ? result.fields
    : [{
        fieldId: fieldIds[0],
        taskId: detail.algorithmTaskId,
        reportId: detail.algorithmReportId,
        status: 'SUCCESS',
        inputPayload: result.plan?.original_input,
        canonicalExecution: null,
        metrics: {},
      }]
  assert.equal(fieldIds.length === 1 || result.schema === 'CULTIVATION_PARENT_REPORT_V1', true)
  assert.deepEqual(resultFields.map((field) => String(field.fieldId)), fieldIds)
  assert.equal(new Set(resultFields.map((field) => field.taskId)).size, fieldIds.length)
  assert.equal(new Set(resultFields.map((field) => field.reportId)).size, fieldIds.length)
  assert(resultFields.every((field) => field.status === 'SUCCESS'))
  assert(resultFields.every((field) => field.inputPayload.externalSoil.moisture_g_per_kg === null))
  const inputFingerprint = sha256(resultFields.map((field) => ({ fieldId: field.fieldId, input: field.inputPayload })))
  const childMetrics = resultFields.map((field) => ({ fieldId: String(field.fieldId), ...field.metrics }))
  const record = {
    runType, runIndex, runId, planId, observedWallMs, inputFingerprint,
    canonicalCommits: [...new Set(resultFields.map((field) => field.canonicalExecution?.source_commit).filter(Boolean))],
    canonicalFingerprints: [...new Set(resultFields.map((field) => field.canonicalExecution?.contract_fingerprint).filter(Boolean))],
    taskIds: resultFields.map((field) => field.taskId),
    reportIds: resultFields.map((field) => field.reportId),
    childMetrics,
    parentMetrics: result.metrics,
    result,
  }
  fs.writeFileSync(path.join(outputDir, `${label.toLowerCase()}-${runType}-${runIndex}.json`), JSON.stringify(record, null, 2))
  return record
}

const runs = []
runs.push(await runOne('warmup', 0))
for (let index = 1; index <= formalRuns; index += 1) runs.push(await runOne('formal', index))
const formal = runs.filter((run) => run.runType === 'formal')
const walls = formal.map((run) => Number(run.parentMetrics?.totalWallMs || run.observedWallMs))
const childTotals = formal.flatMap((run) => run.childMetrics
  .map((metric) => Number(metric.childTotalMs)).filter(Number.isFinite))
const summary = {
  label,
  fieldIds,
  formalRunCount: formal.length,
  inputFingerprints: [...new Set(formal.map((run) => run.inputFingerprint))],
  canonicalCommits: [...new Set(formal.flatMap((run) => run.canonicalCommits))],
  runTotalsMs: walls,
  totalMinMs: Math.min(...walls),
  totalMedianMs: percentile(walls, 0.5),
  totalMaxMs: Math.max(...walls),
  childP50Ms: childTotals.length ? percentile(childTotals, 0.5) : null,
  childP95Ms: childTotals.length ? percentile(childTotals, 0.95) : null,
  childMaxMs: childTotals.length ? Math.max(...childTotals) : null,
  errorCount: 0,
  runs: formal.map((run) => ({
    planId: run.planId,
    observedWallMs: run.observedWallMs,
    parentMetrics: run.parentMetrics,
    childMetrics: run.childMetrics,
  })),
}
fs.writeFileSync(path.join(outputDir, `${label.toLowerCase()}-summary.json`), JSON.stringify(summary, null, 2))
console.log(JSON.stringify(summary, null, 2))
