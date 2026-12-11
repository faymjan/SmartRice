import assert from 'node:assert/strict'
import { buildOptionalObjectSource } from './avatarSource'

assert.equal(buildOptionalObjectSource('/oss-server/geo-show-hub', undefined), '')
assert.equal(buildOptionalObjectSource('/oss-server/geo-show-hub', '   '), '')
assert.equal(
  buildOptionalObjectSource('/oss-server/geo-show-hub', 'avatars/admin.png'),
  '/oss-server/geo-show-hub/avatars/admin.png'
)

console.log('Optional avatar object source contract: PASS')
