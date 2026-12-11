// Real local Adapter responsiveness gate during one controlled background COG conversion.
import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'
import { promisify } from 'node:util'

const execFileAsync = promisify(execFile)
const base = (process.env.SMART_RICE_ADAPTER_URL || 'http://127.0.0.1:18089').replace(/\/$/, '')
const inputPath = process.env.SMART_RICE_COG_FIXTURE
const outputPath = process.env.SMART_RICE_COG_OUTPUT
const evidencePath = process.env.SMART_RICE_HEALTH_EVIDENCE
const ensureScript = process.env.SMART_RICE_ENSURE_ADAPTER_SCRIPT
const adapterVenv = process.env.SMART_RICE_ADAPTER_VENV
const pwsh = process.env.SMART_RICE_PWSH || 'pwsh.exe'
const port = new URL(base).port
assert(inputPath && outputPath && evidencePath && ensureScript && adapterVenv && port)
assert(fs.existsSync(inputPath), `COG fixture missing: ${inputPath}`)
assert(!fs.existsSync(outputPath), `refusing to overwrite COG output: ${outputPath}`)
fs.mkdirSync(path.dirname(outputPath), { recursive: true })
fs.mkdirSync(path.dirname(evidencePath), { recursive: true })

const requestJson = async (route, options = {}, timeoutMs = 15_000) => {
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

const start = await requestJson('/rgb/cog/convert', {
  method: 'POST',
  body: JSON.stringify({ input_path: inputPath, output_path: outputPath }),
}, 30_000)
assert(start.ok, `COG submission failed: ${JSON.stringify(start)}`)
const taskId = start.body?.data?.cog_task_id
assert(taskId, 'COG task id missing')

const systemSamples = []
const rgbSamples = []
let ensurePromise = null
let status = null
const deadline = Date.now() + 240_000
while (Date.now() < deadline) {
  const [system, rgb] = await Promise.all([
    requestJson('/system/health'),
    requestJson('/rgb/health'),
  ])
  systemSamples.push(system)
  rgbSamples.push(rgb)
  if (!ensurePromise && systemSamples.length >= 3) {
    ensurePromise = execFileAsync(pwsh, [
      '-NoLogo', '-NoProfile', '-ExecutionPolicy', 'Bypass',
      '-File', ensureScript,
      '-Port', port,
      '-VenvPath', adapterVenv,
    ], { windowsHide: true, timeout: 60_000, maxBuffer: 1024 * 1024 })
  }
  const polled = await requestJson(`/rgb/cog/status/${encodeURIComponent(taskId)}`)
  assert(polled.ok, `COG status failed: ${JSON.stringify(polled)}`)
  status = polled.body?.data
  if (status?.status === 'success' || status?.status === 'failed') break
  await new Promise((resolve) => setTimeout(resolve, 200))
}
assert(status, 'COG status missing')
assert.equal(status.status, 'success', `COG did not succeed: ${status.error || status.message}`)
const ensure = await ensurePromise
assert.match(ensure.stdout, new RegExp(`ADAPTER_${port}=REUSED`))

const percentile = (samples, fraction) => {
  const values = samples.filter((sample) => sample.ok).map((sample) => sample.ms).sort((a, b) => a - b)
  assert(values.length, 'no successful health samples')
  return values[Math.min(values.length - 1, Math.ceil(values.length * fraction) - 1)]
}
const summarize = (samples) => ({
  count: samples.length,
  failureCount: samples.filter((sample) => !sample.ok).length,
  p50Ms: Number(percentile(samples, 0.5).toFixed(3)),
  p95Ms: Number(percentile(samples, 0.95).toFixed(3)),
  maxMs: Number(Math.max(...samples.filter((sample) => sample.ok).map((sample) => sample.ms)).toFixed(3)),
})
const evidence = {
  gate: 'PASS',
  adapter: base,
  cog: {
    taskId,
    inputPath,
    outputPath,
    status: status.status,
    width: status.result?.width,
    height: status.result?.height,
    crs: status.result?.crs,
  },
  healthSampleCount: Math.min(systemSamples.length, rgbSamples.length),
  system: summarize(systemSamples),
  rgb: summarize(rgbSamples),
  ensure: {
    reused: true,
    stdout: ensure.stdout.trim().split(/\r?\n/).filter((line) => !line.includes('SECRET')),
  },
}
assert.equal(evidence.system.failureCount, 0, 'system health failed during COG')
assert.equal(evidence.rgb.failureCount, 0, 'RGB health failed during COG')
fs.writeFileSync(evidencePath, `${JSON.stringify(evidence, null, 2)}\n`, 'utf8')
console.log(JSON.stringify(evidence, null, 2))
