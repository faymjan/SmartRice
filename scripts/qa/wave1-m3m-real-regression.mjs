import assert from 'node:assert/strict'
import crypto from 'node:crypto'
import fs from 'node:fs'

const backend = (process.env.SMART_RICE_BACKEND_URL || 'http://127.0.0.1:12653').replace(/\/$/, '')
const taskId = process.env.SMART_RICE_M3M_TASK_ID
const mode = (process.env.SMART_RICE_M3M_MODE || '').toUpperCase()
const outputPath = process.env.SMART_RICE_M3M_OUTPUT
const publicKeyPath = process.env.SMART_RICE_RSA_PUBLIC_KEY_FILE
const logoutAfterAccept = process.env.SMART_RICE_LOGOUT_AFTER_ACCEPT === '1'
const inputPath = process.env.SMART_RICE_M3M_INPUT || 'G:/data/algorithm-output/2096847576595140610/image.tif'
let password = process.env.SMART_RICE_E2E_PASSWORD
delete process.env.SMART_RICE_E2E_PASSWORD
assert(taskId && ['AUTO', 'USER_RANGE'].includes(mode) && outputPath && publicKeyPath && password)

const expectedBytes = 963404807
const expectedSha256 = '7C1711E653FF9078363979011E81860CD8D825CDEE259D614C323AB22ECFAF1A'
assert.equal(fs.statSync(inputPath).size, expectedBytes)
const hash = crypto.createHash('sha256')
const source = fs.openSync(inputPath, 'r')
try {
  const buffer = Buffer.allocUnsafe(16 * 1024 * 1024)
  let count
  while ((count = fs.readSync(source, buffer, 0, buffer.length, null)) > 0) hash.update(buffer.subarray(0, count))
} finally { fs.closeSync(source) }
assert.equal(hash.digest('hex').toUpperCase(), expectedSha256)

const encryptedPassword = crypto.publicEncrypt(
  { key: fs.readFileSync(publicKeyPath, 'utf8'), padding: crypto.constants.RSA_PKCS1_PADDING },
  Buffer.from(password, 'utf8'),
).toString('base64')
password = ''

const request = async (route, { method = 'GET', headers = {}, body, timeoutMs = 900_000 } = {}) => {
  const response = await fetch(`${backend}${route}`, {
    method,
    headers: { ...headers, ...(body === undefined ? {} : { 'content-type': 'application/json' }) },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  })
  let parsed = null
  try { parsed = await response.json() } catch { parsed = null }
  assert.equal(response.status, 200, `${method} ${route}: HTTP ${response.status}; ${parsed?.msg || 'invalid response'}`)
  assert.equal(parsed?.code, 200, `${method} ${route}: ${parsed?.msg || 'invalid response'}`)
  return parsed.data
}

const farmId = '2100812920000000001'
const login = await request('/auth/login', {
  method: 'POST', timeoutMs: 30_000,
  body: { userAccount: 'smartRiceAdminLocalQa', encryptedPassword },
})
const token = login.tokenValue
let headers = { Authorization: `Bearer ${token}`, satoken: token, 'X-Farm-Id': farmId }
const prefix = '/business/busi/prescription-task'
const before = await request(`${prefix}/${taskId}`, { headers })
assert.equal(before.hasInputImage, true, 'fingerprinted task has no completed raster input')

const startedAt = Date.now()
const runId = `wave1-m3m-${mode.toLowerCase().replaceAll('_', '-')}-${startedAt}`
const inputParams = {
  fertilizer_type: 'urea', nitrogen_percent: 46, levels: 5,
  classification_mode: 'quantile', Ns: 100, DAT: 30, band_order: 'AUTO',
  dose_control_mode: mode,
  ...(mode === 'USER_RANGE' ? { min_rate_kg_per_mu: 12, max_rate_kg_per_mu: 18 } : {}),
}
await request(`${prefix}/${taskId}`, {
  method: 'PUT', headers,
  body: {
    farmId, taskName: `WAVE1-M3M-${mode}-${startedAt}`,
    taskDesc: 'Test-only Wave 1 real 963MB regression; no task AOI and no selected field.',
    algorithmMode: 'uav_multispectral', aoiGeojson: null, fieldIds: [], inputParams,
    autoExecute: false, testOnly: true, testRunId: runId,
  },
})
const updated = await request(`${prefix}/${taskId}`, { headers })
assert.equal(updated.hasInputImage, true)
assert.equal(updated.aoiGeojson ?? null, null)
assert.equal(Array.isArray(updated.fields) ? updated.fields.length : -1, 0)
await request(`${prefix}/${taskId}/generate`, { method: 'POST', headers, body: {} })

const sessionContinuation = { logoutAfterAccept, submitSessionLogout: null, oldSessionRejected: null,
  continuationSessionDifferent: null }
if (logoutAfterAccept) {
  const submitHeaders = headers
  await request('/auth/logout', { method: 'POST', headers: submitHeaders, body: {} })
  sessionContinuation.submitSessionLogout = 'PASS'
  const rejected = await fetch(`${backend}${prefix}/${taskId}`, {
    headers: submitHeaders, signal: AbortSignal.timeout(30_000),
  })
  sessionContinuation.oldSessionRejected = rejected.status === 401
  assert.equal(rejected.status, 401, 'logged-out submit session was still accepted')
  const continuationLogin = await request('/auth/login', {
    method: 'POST', timeoutMs: 30_000,
    body: { userAccount: 'smartRiceAdminLocalQa', encryptedPassword },
  })
  assert.notEqual(continuationLogin.tokenValue, token, 'continuation login reused logged-out token')
  sessionContinuation.continuationSessionDifferent = true
  headers = { Authorization: `Bearer ${continuationLogin.tokenValue}`,
    satoken: continuationLogin.tokenValue, 'X-Farm-Id': farmId }
}

let detail
const deadline = Date.now() + 30 * 60 * 1000
do {
  await new Promise((resolve) => setTimeout(resolve, 2000))
  detail = await request(`${prefix}/${taskId}`, { headers })
} while (!['success', 'failed', 'cancelled'].includes(detail?.status) && Date.now() < deadline)
assert(detail && ['success', 'failed', 'cancelled'].includes(detail.status), 'task did not become terminal')

// ZIP packaging is an independently persisted post-success phase.  Wait for
// that bounded phase rather than racing the first terminal task snapshot.
if (detail.status === 'success') {
  const zipDeadline = Date.now() + 180_000
  while (!['ready', 'failed'].includes(detail.zipPackageStatus) && Date.now() < zipDeadline) {
    await new Promise((resolve) => setTimeout(resolve, 2000))
    detail = await request(`${prefix}/${taskId}`, { headers })
  }
}

const artifact = async (route) => {
  const response = await fetch(`${backend}${route}`, { headers, signal: AbortSignal.timeout(180_000) })
  const bytes = new Uint8Array(await response.arrayBuffer())
  return { status: response.status, bytes: bytes.length, contentType: response.headers.get('content-type') || '',
    sha256: crypto.createHash('sha256').update(bytes).digest('hex') }
}
const artifacts = {}
if (detail.status === 'success') {
  artifacts.pdf = await artifact(`${prefix}/${taskId}/download/pdf`)
  artifacts.zip = await artifact(`${prefix}/${taskId}/download/zip`)
  artifacts.tif = await artifact(`${prefix}/${taskId}/download/tif`)
  const map = detail.artifactManifest?.mapService
  const bbox = map?.latLonBbox || map?.lat_lon_bbox
  if (map?.layerName && Array.isArray(bbox) && bbox.length === 4) {
    const query = new URLSearchParams({ SERVICE: 'WMS', VERSION: '1.1.1', REQUEST: 'GetMap',
      LAYERS: `${map.workspace}:${map.layerName}`, STYLES: '', FORMAT: 'image/png', TRANSPARENT: 'true',
      SRS: 'EPSG:4326', BBOX: bbox.join(','), WIDTH: '128', HEIGHT: '128' })
    artifacts.wms = await artifact(`${prefix}/${taskId}/map/wms?${query}`)
  }
}
const stats = detail?.resultSummary?.stats || {}
const dose = stats.dose_control || {}
const dji = stats.dji_machine_export || {}
const artifactGate = ['pdf', 'zip', 'tif', 'wms'].every((key) => artifacts[key]?.status === 200 && artifacts[key]?.bytes > 0)
const modeGate = dose.mode === mode && (mode === 'AUTO' || dose.user_range_overrides_auto_stage === true)
const gate = detail.status === 'success' && !detail.errorMessage && detail.scopeStatus === 'VALID'
  && (Array.isArray(detail.fields) ? detail.fields.length : -1) === 0 && modeGate
  && dji.unit === 'kg_product_per_mu' && dji.georeference_matches_internal === true && artifactGate
  && (!logoutAfterAccept || (sessionContinuation.submitSessionLogout === 'PASS'
    && sessionContinuation.oldSessionRejected === true
    && sessionContinuation.continuationSessionDifferent === true))
const result = {
  schema: 'smart-rice-wave1-m3m-real-v1', taskId, runId, mode,
  startedAtUtc: new Date(startedAt).toISOString(), endedAtUtc: new Date().toISOString(),
  elapsedSeconds: Math.round((Date.now() - startedAt) / 1000),
  input: { bytes: expectedBytes, sha256: expectedSha256, completedUploadReused: true },
  scope: { manualAoiRequired: false, fieldRequired: false, source: 'UPLOADED_RASTER_FOOTPRINT' },
  outcome: { status: detail.status, errorMessage: detail.errorMessage || null, scopeStatus: detail.scopeStatus,
    persistedFieldCount: Array.isArray(detail.fields) ? detail.fields.length : null,
    doseControlMode: dose.mode || null, userRangeOverridesAutoStage: dose.user_range_overrides_auto_stage ?? null,
    djiUnit: dji.unit || null, georeferenceMatchesInternal: dji.georeference_matches_internal ?? null,
    zipPackageStatus: detail.zipPackageStatus || null },
  sessionContinuation, artifacts, gate: gate ? 'PASS' : 'FAIL',
}
fs.writeFileSync(outputPath, `${JSON.stringify(result, null, 2)}\n`)
console.log(JSON.stringify(result, null, 2))
if (!gate) process.exitCode = 1
