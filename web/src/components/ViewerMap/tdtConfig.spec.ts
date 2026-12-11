import assert from 'node:assert/strict'
import { buildTdtUrlTemplate, normalizeTdtBrowserKey } from './tdtConfig'

assert.equal(normalizeTdtBrowserKey(undefined), '')
assert.equal(normalizeTdtBrowserKey('   '), '')
assert.throws(() => buildTdtUrlTemplate('img_w', ''), /not configured/)

const url = buildTdtUrlTemplate('img_w', 'local-browser-key')
assert.match(url, /T=img_w/)
assert.match(url, /tk=local-browser-key$/)
assert.doesNotMatch(url, /tk=$/)

console.log('TianDiTu browser configuration contract: PASS')
