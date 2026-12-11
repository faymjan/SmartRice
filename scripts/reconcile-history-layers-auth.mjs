import { constants, publicEncrypt } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import path from 'node:path'

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const base = 'http://127.0.0.1:12653'
const password = process.env.SMART_RICE_ADMIN_QA_PASSWORD
if (!password) throw new Error('LOCAL_ONLY ADMIN QA password is missing')
const rsa = readFileSync(path.join(root, 'web', 'src', 'utils', 'rsa.ts'), 'utf8')
const publicKey = rsa.match(/`(-----BEGIN PUBLIC KEY-----[\s\S]*?-----END PUBLIC KEY-----)`/)?.[1]
if (!publicKey) throw new Error('Frontend RSA public key missing')
const encryptedPassword = publicEncrypt(
  { key: publicKey, padding: constants.RSA_PKCS1_PADDING },
  Buffer.from(password, 'utf8')
).toString('base64')
delete process.env.SMART_RICE_ADMIN_QA_PASSWORD
const login = await fetch(`${base}/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ userAccount: 'smartRiceAdminLocalQa', encryptedPassword }),
  signal: AbortSignal.timeout(15000)
})
const body = await login.json()
if (login.status !== 200 || body?.code !== 200 || body?.data?.role !== 'ADMIN' || !body?.data?.tokenValue) {
  throw new Error(`LOCAL_ONLY ADMIN login denied: ${login.status}/${body?.code}`)
}
const token = body.data.tokenValue
const python = path.join(root, 'rice-algorithms-server', '.venv', 'Scripts', 'python.exe')
const cli = path.join(root, 'scripts', 'reconcile-history-layers.py')
const child = spawnSync(python, [cli, '--apply', ...process.argv.slice(2)], {
  cwd: root,
  stdio: 'inherit',
  env: { ...process.env, SMART_RICE_ADMIN_TOKEN: token }
})
process.exitCode = child.status ?? 1
