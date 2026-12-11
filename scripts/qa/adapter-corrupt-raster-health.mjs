// Real Adapter gate: corrupt TIFF terminates while lightweight health stays responsive.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'

const base = (process.env.SMART_RICE_ADAPTER_URL || 'http://127.0.0.1:18089').replace(/\/$/, '')
const evidencePath = process.env.SMART_RICE_RASTER_HEALTH_EVIDENCE
assert(evidencePath, 'SMART_RICE_RASTER_HEALTH_EVIDENCE is required')
fs.mkdirSync(path.dirname(evidencePath), { recursive: true })
const fixtureDir = fs.mkdtempSync(path.join(os.tmpdir(), 'smart-rice-corrupt-raster-'))
const inputPath = path.join(fixtureDir, 'corrupt.tif')
const outputPath = path.join(fixtureDir, 'partial-output.tif')
fs.writeFileSync(inputPath, Buffer.from([0x49, 0x49, 0x2a, 0x00, 0x08, 0x00, 0x00, 0x00]))

const requestJson = async (route, options = {}, timeoutMs = 5000) => {
  const started = performance.now()
  try {
    const response = await fetch(`${base}${route}`, {
      ...options,
      signal: AbortSignal.timeout(timeoutMs),
      headers: { 'content-type': 'application/json', ...(options.headers || {}) },
    })
    const body = await response.json()
    return { ok: response.ok && body?.code === 200, status: response.status, body, ms: performance.now() - started }
  } catch (error) {
    return { ok: false, status: null, body: null, ms: performance.now() - started, error: error?.name || 'Error' }
  }
}

try {
  const submitted = await requestJson('/rgb/cog/convert', {
    method: 'POST',
    body: JSON.stringify({ input_path: inputPath, output_path: outputPath }),
  })
  assert(submitted.ok, `submission failed: ${JSON.stringify(submitted)}`)
  const taskId = submitted.body?.data?.cog_task_id
  assert(taskId, 'COG task identity missing')

  const health = []
  let terminal = null
  const deadline = Date.now() + 15_000
  while (Date.now() < deadline) {
    const [system, rgb, status] = await Promise.all([
      requestJson('/system/health'),
      requestJson('/rgb/health'),
      requestJson(`/rgb/cog/status/${encodeURIComponent(taskId)}`),
    ])
    health.push({ system: { ok: system.ok, ms: system.ms }, rgb: { ok: rgb.ok, ms: rgb.ms } })
    assert(system.ok, `system health failed: ${JSON.stringify(system)}`)
    assert(rgb.ok, `RGB health failed: ${JSON.stringify(rgb)}`)
    assert(status.ok, `status request failed: ${JSON.stringify(status)}`)
    if (['success', 'failed'].includes(status.body?.data?.status)) {
      terminal = status.body.data
      break
    }
    await new Promise((resolve) => setTimeout(resolve, 50))
  }
  assert(terminal, 'corrupt COG task did not become terminal')
  assert.equal(terminal.status, 'failed')
  assert.match(terminal.error_class || '', /^RASTER_(OPEN|READ)_FAILED$/)
  assert.equal(fs.existsSync(outputPath), false, 'failed task retained a partial output')

  const samples = health.flatMap((sample) => [sample.system.ms, sample.rgb.ms])
  const evidence = {
    schema: 'smart-rice-adapter-corrupt-raster-health-v1',
    generatedAt: new Date().toISOString(),
    adapter: base,
    taskStatus: terminal.status,
    errorClass: terminal.error_class,
    partialOutputExists: false,
    healthSampleCount: health.length,
    healthFailureCount: 0,
    healthMaxMs: Number(Math.max(...samples).toFixed(3)),
    gate: 'PASS',
  }
  fs.writeFileSync(evidencePath, `${JSON.stringify(evidence, null, 2)}\n`, 'utf8')
  console.log(JSON.stringify(evidence, null, 2))
} finally {
  fs.rmSync(fixtureDir, { recursive: true, force: true })
}
