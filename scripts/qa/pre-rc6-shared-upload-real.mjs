import assert from 'node:assert/strict'
import crypto from 'node:crypto'
import fs from 'node:fs'

const backend = (process.env.SMART_RICE_BACKEND_URL || 'http://127.0.0.1:12654').replace(/\/$/, '')
const publicKeyPath = process.env.SMART_RICE_RSA_PUBLIC_KEY_FILE
const evidencePath = process.env.SMART_RICE_UPLOAD_OUTPUT
const backendLog = process.env.SMART_RICE_BACKEND_LOG
const resumeTaskId = process.env.SMART_RICE_UPLOAD_TASK_ID
const sourcePath = process.env.SMART_RICE_M3M_INPUT || 'G:/data/algorithm-output/2096847576595140610/image.tif'
let password = process.env.SMART_RICE_E2E_PASSWORD
delete process.env.SMART_RICE_E2E_PASSWORD
assert(publicKeyPath && evidencePath && backendLog && password)

const expectedBytes = 963404807
const expectedSha256 = '7C1711E653FF9078363979011E81860CD8D825CDEE259D614C323AB22ECFAF1A'
const partSize = 16 * 1024 * 1024
const partCount = Math.ceil(expectedBytes / partSize)
assert.equal(fs.statSync(sourcePath).size, expectedBytes)
const digest = crypto.createHash('sha256')
for await (const chunk of fs.createReadStream(sourcePath, { highWaterMark: 16 * 1024 * 1024 })) digest.update(chunk)
assert.equal(digest.digest('hex').toUpperCase(), expectedSha256)

const encryptedPassword = crypto.publicEncrypt(
  { key: fs.readFileSync(publicKeyPath, 'utf8'), padding: crypto.constants.RSA_PKCS1_PADDING },
  Buffer.from(password, 'utf8'),
).toString('base64')
password = ''

let headers = {}
const request = async (route, { method = 'GET', body, timeoutMs = 180_000, multipart } = {}) => {
  const response = await fetch(`${backend}${route}`, {
    method, headers: { ...headers, ...(body === undefined || multipart ? {} : { 'content-type': 'application/json' }) },
    body: multipart || (body === undefined ? undefined : JSON.stringify(body)),
    signal: AbortSignal.timeout(timeoutMs),
  })
  const raw = await response.text()
  let parsed
  try { parsed = JSON.parse(raw) } catch { parsed = null }
  assert.equal(response.status, 200, `${method} ${route}: HTTP ${response.status}; ${parsed?.msg || 'invalid response'}`)
  assert.equal(parsed?.code, 200, `${method} ${route}: ${parsed?.msg || 'invalid response'}`)
  return { data: parsed.data, raw }
}
const idFromResponse = (raw, key) => {
  const match = raw.match(new RegExp(`"${key}"\\s*:\\s*"?(\\d{16,})"?`))
  assert(match, `Missing exact ${key} identity in API response`)
  return match[1]
}
const farmId = '2100812920000000001'
const login = await request('/auth/login', { method: 'POST', timeoutMs: 30_000,
  body: { userAccount: 'smartRiceAdminLocalQa', encryptedPassword } })
const token = login.data.tokenValue
headers = { Authorization: `Bearer ${token}`, satoken: token, 'X-Farm-Id': farmId }

const startedAt = Date.now()
const runId = `pre-rc6-m3m-real-upload-${startedAt}`
const prefix = '/business/busi/prescription-task'
let taskId = resumeTaskId
let completed = null
if (!taskId) {
const created = await request(prefix, { method: 'POST', body: {
  farmId, taskName: `PRE-RC6-M3M-UPLOAD-${startedAt}`,
  taskDesc: 'Test-only exact 963404807-byte shared upload/COG lifecycle QA',
  algorithmMode: 'uav_multispectral', aoiGeojson: null, fieldIds: [],
  inputParams: { fertilizer_type: 'urea', nitrogen_percent: 46, levels: 5,
    classification_mode: 'quantile', Ns: 100, DAT: 30, band_order: 'AUTO', dose_control_mode: 'AUTO' },
  testOnly: true, testRunId: runId,
} })
taskId = idFromResponse(created.raw, 'data')
const init = await request(`${prefix}/${taskId}/upload/chunk/init`, { method: 'POST', body: {
  originalName: 'image.tif', fileSize: expectedBytes, contentType: 'image/tiff', fileRole: 'image', partSize,
} })
const uploadSessionId = idFromResponse(init.raw, 'uploadSessionId')
assert.equal(init.data.partCount, partCount)
const source = fs.openSync(sourcePath, 'r')
try {
  for (let index = 1; index <= partCount; index++) {
    const offset = (index - 1) * partSize
    const count = Math.min(partSize, expectedBytes - offset)
    const buffer = Buffer.allocUnsafe(count)
    assert.equal(fs.readSync(source, buffer, 0, count, offset), count)
    const form = new FormData()
    form.append('file', new Blob([buffer], { type: 'image/tiff' }), `${index}.part`)
    await request(`${prefix}/${taskId}/upload/chunk?uploadSessionId=${uploadSessionId}&chunkIndex=${index}`,
      { method: 'POST', multipart: form, timeoutMs: 120_000 })
    if (index % 10 === 0 || index === partCount) console.log(`UPLOAD_PROGRESS taskId=${taskId} chunk=${index}/${partCount}`)
  }
} finally { fs.closeSync(source) }
completed = await request(`${prefix}/${taskId}/upload/chunk/complete?uploadSessionId=${uploadSessionId}`,
  { method: 'POST', timeoutMs: 300_000 })
assert.equal(Number(completed.data.fileSize), expectedBytes)
}

let detail
let cog
const deadline = Date.now() + 30 * 60 * 1000
do {
  await new Promise((resolve) => setTimeout(resolve, 2000))
  detail = (await request(`${prefix}/${taskId}`)).data
  cog = typeof detail?.cogTransfer === 'string' ? JSON.parse(detail.cogTransfer) : detail?.cogTransfer
} while (!['success', 'failed', 'registration_indeterminate'].includes(cog?.status) && Date.now() < deadline)

const log = fs.readFileSync(backendLog, 'utf8')
const taskLines = log.split(/\r?\n/).filter((line) => line.includes(`taskId=${taskId}`))
const initLine = taskLines.find((line) => line.includes('operation=CHUNK_INIT'))
const completeLine = taskLines.find((line) => line.includes('operation=CHUNK_COMPLETE'))
const confirmedCount = taskLines.filter((line) => line.includes('operation=ENSURE_COG outcome=CONFIRMED')).length
const unexpectedRgbCount = taskLines.filter((line) => /algorithm=RGB|RGB chunk uploaded/.test(line)).length
const attempts = Array.isArray(cog?.attemptHistory) ? cog.attemptHistory : []
const cogArtifact = cog?.cogPath && fs.existsSync(cog.cogPath) ? fs.statSync(cog.cogPath).size : 0
const gate = detail?.hasInputImage === true && cog?.status === 'success' && confirmedCount === 1
  && attempts.length === 0 && unexpectedRgbCount === 0 && cogArtifact > 0
  && initLine?.includes('algorithm=M3M') && completeLine?.includes('algorithm=M3M')
  && cog?.fileRole === 'image' && cog?.cogPurpose === 'INPUT_COG'
const evidence = { schema: 'smart-rice-pre-rc6-shared-upload-real-v1', runId, taskId,
  startedAtUtc: new Date(startedAt).toISOString(), endedAtUtc: new Date().toISOString(),
  input: { bytes: expectedBytes, sha256: expectedSha256, partCount },
  scope: { manualAoiRequired: false, fieldRequired: false, source: 'UPLOADED_RASTER_FOOTPRINT' },
  upload: { resumedUpload: Boolean(resumeTaskId), fileId: String(completed?.data.fileId || cog?.sourceFileId || ''),
    fileSize: Number(completed?.data.fileSize || expectedBytes),
    scopeStatus: completed?.data.scopeStatus || detail?.scopeStatus },
  cog: { status: cog?.status, cogTaskId: cog?.cogTaskId, sourceFileId: String(cog?.sourceFileId || ''),
    fileRole: cog?.fileRole, purpose: cog?.cogPurpose, sourceFingerprint: cog?.sourceFingerprint,
    outputBytes: cogArtifact, attemptHistoryCount: attempts.length, confirmedCount },
  logs: { m3mInit: Boolean(initLine?.includes('algorithm=M3M')),
    m3mComplete: Boolean(completeLine?.includes('algorithm=M3M')), unexpectedRgbCount },
  elapsedSeconds: Math.round((Date.now() - startedAt) / 1000), gate: gate ? 'PASS' : 'FAIL' }
fs.writeFileSync(evidencePath, `${JSON.stringify(evidence, null, 2)}\n`)
console.log(JSON.stringify(evidence, null, 2))
if (!gate) process.exitCode = 1
