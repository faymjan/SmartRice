import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'

const root = path.resolve(import.meta.dirname, '..', '..')
const loader = fs.readFileSync(path.join(root, 'web/src/views/Screen/full-area-paddy-condition/paddy-preview-loader.ts'), 'utf8')
const component = fs.readFileSync(path.join(root, 'web/src/views/Screen/full-area-paddy-condition/PaddyThematicPreview.vue'), 'utf8')
const browserQa = fs.readFileSync(path.join(root, 'scripts/qa/local-paddy-jpg-browser.mjs'), 'utf8')

assert.match(loader, /import request from '@\/utils\/request'/)
assert.match(loader, /baseURL:\s*'\/'/)
assert.match(loader, /responseType:\s*'blob'/)
assert.match(loader, /signal/)
assert.doesNotMatch(loader, /getToken|cache:\s*'force-cache'/)

assert.match(component, /new AbortController\(\)/)
assert.match(component, /activeImageRequest\?\.abort\(\)/)
assert.match(component, /onBeforeUnmount/)
assert.ok((component.match(/URL\.revokeObjectURL/g) || []).length >= 3)

assert.doesNotMatch(browserQa, /Authorization\s*:\s*['"`]Bearer|satoken\s*:\s*auth\.getToken|getToken\(\)/)
assert.match(browserQa, /requestHeaderNames/)
assert.match(browserQa, /resourceType/)
assert.match(browserQa, /phase === 'anonymous'/)
assert.match(browserQa, /phase === 'loggedOut'/)

console.log('LOCAL_PADDY_JPG_AUTH_SOURCE_CONTRACT_GATE=PASS')
