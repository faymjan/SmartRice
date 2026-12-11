import { constants, publicEncrypt } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'

const root = 'E:\\A-PL\\Ashanghai\\smart-rice'
const base = 'http://127.0.0.1:16539/api'
const mode = process.argv[2]
const evidencePath = process.env.TEST_ISOLATION_EVIDENCE
const runId = process.env.TEST_RUN_ID
if (!['create', 'after'].includes(mode)) throw new Error('mode must be create or after')
if (!evidencePath || !runId) throw new Error('TEST_ISOLATION_EVIDENCE and TEST_RUN_ID are required')

const rsaSource = readFileSync(`${root}\\web\\src\\utils\\rsa.ts`, 'utf8')
const publicKey = rsaSource.match(/`(-----BEGIN PUBLIC KEY-----[\s\S]*?-----END PUBLIC KEY-----)`/)?.[1]
if (!publicKey) throw new Error('Frontend public key missing')
const encrypt = (plain) => publicEncrypt(
  { key: publicKey, padding: constants.RSA_PKCS1_PADDING },
  Buffer.from(plain, 'utf8'),
).toString('base64')

async function login(account, password) {
  const response = await fetch(`${base}/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ userAccount: account, encryptedPassword: encrypt(password) }),
    signal: AbortSignal.timeout(15000),
  })
  const body = await response.json()
  if (response.status !== 200 || body.code !== 200 || !body.data?.tokenValue) {
    throw new Error(`LOCAL_ONLY login failed: ${account} ${response.status}/${body.code}`)
  }
  return body.data.tokenValue
}

async function api(path, token, options = {}) {
  const response = await fetch(base + path, {
    ...options,
    headers: {
      Authorization: `Bearer ${token}`, satoken: token,
      ...(options.body ? { 'Content-Type': 'application/json' } : {}),
      ...(options.headers || {}),
    },
    signal: AbortSignal.timeout(15000),
  })
  const text = await response.text()
  let body = null
  try { body = JSON.parse(text) } catch { body = null }
  return { http: response.status, body }
}

const commonPassword = process.env.SMART_RICE_COMMON_QA_PASSWORD
const adminPassword = process.env.SMART_RICE_ADMIN_QA_PASSWORD
if (!commonPassword || !adminPassword) throw new Error('QA passwords missing from process environment')
const [commonToken, adminToken] = await Promise.all([
  login('smartRiceLocalSmoke', commonPassword),
  login('smartRiceAdminLocalQa', adminPassword),
])
const taskName = `TEST_ONLY Phase7B self-clean ${runId}`
const rows = (result) => {
  const value = result?.body?.data ?? result?.body?.rows ?? result?.body?.list ?? []
  return Array.isArray(value) ? value : (Array.isArray(value?.records) ? value.records : [])
}

let evidence = {}
if (mode === 'create') {
  const created = await api('/business/busi/prescription-task', commonToken, {
    method: 'POST',
    body: JSON.stringify({
      taskName, taskDesc: 'LOCAL_ONLY ephemeral isolation verification', algorithmMode: 'rgb',
      inputParams: { testOnly: true, testRunId: runId }, fieldIds: [],
      testOnly: true, testRunId: runId,
    }),
  })
  const taskId = String(created.body?.data ?? '')
  if (created.http !== 200 || created.body?.code !== 200 || !taskId) throw new Error('TEST_ONLY create failed')
  const normal = await api(`/business/busi/prescription-task/page?pageNum=1&pageSize=100&taskName=${encodeURIComponent(taskName)}`, commonToken)
  const commonInclude = await api(`/business/busi/prescription-task/page?pageNum=1&pageSize=100&taskName=${encodeURIComponent(taskName)}&includeTestOnly=true`, commonToken)
  const adminInclude = await api(`/business/busi/prescription-task/page?pageNum=1&pageSize=100&taskName=${encodeURIComponent(taskName)}&includeTestOnly=true`, adminToken)
  evidence = {
    runId, taskId, taskName,
    create: { http: created.http, code: created.body?.code },
    normalVisible: rows(normal).some(row => String(row.id) === taskId),
    commonInclude: { http: commonInclude.http, code: commonInclude.body?.code },
    adminVisible: rows(adminInclude).some(row => String(row.id) === taskId),
  }
  const commonDenied = commonInclude.http === 403 || commonInclude.body?.code === 403
  if (evidence.normalVisible || !commonDenied || !evidence.adminVisible) {
    throw new Error(`Isolation pre-clean verification failed: ${JSON.stringify(evidence)}`)
  }
} else {
  const previous = JSON.parse(readFileSync(evidencePath, 'utf8'))
  const adminInclude = await api(`/business/busi/prescription-task/page?pageNum=1&pageSize=100&taskName=${encodeURIComponent(previous.taskName)}&includeTestOnly=true`, adminToken)
  evidence = {
    ...previous,
    afterCleanupVisible: rows(adminInclude).some(row => String(row.id) === previous.taskId),
    teardown: 'PASS',
  }
  if (evidence.afterCleanupVisible) throw new Error('TEST_ONLY task remained after scoped cleanup')
}

writeFileSync(evidencePath, JSON.stringify(evidence, null, 2))
console.log(JSON.stringify({ mode, runId, pass: true }))
