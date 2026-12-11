import { readdir, readFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const dist = fileURLToPath(new URL('../dist/', import.meta.url))
const files = []

async function collect(dir) {
  for (const entry of await readdir(dir, { withFileTypes: true })) {
    const path = join(dir, entry.name)
    if (entry.isDirectory()) await collect(path)
    else files.push(path)
  }
}

await collect(dist)
const text = (await Promise.all(files.map((file) => readFile(file, 'utf8').catch(() => '')))).join('\n')
const required = {
  bucket: process.env.VITE_MINIO_BUCKET_NAME,
  tdt: process.env.VITE_TDT_ACCESS_KEY,
  rsa: process.env.VITE_SMART_RICE_RSA_PUBLIC_KEY,
}

const normalized = (value) => value.replaceAll('\\n', '').replace(/\s/g, '')
for (const [name, value] of Object.entries(required)) {
  const found = name === 'rsa'
    ? normalized(text).includes(normalized(value))
    : text.includes(value)
  if (!value || !found) {
    throw new Error(`production bundle is missing injected ${name} value`)
  }
}

if (text.includes('/oss-server/undefined') || text.includes('OWNER_REQUIRED_DOMAIN_RESTRICTED_BROWSER_KEY')) {
  throw new Error('production bundle contains an unresolved browser configuration value')
}
