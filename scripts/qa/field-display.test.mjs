import test from 'node:test'
import assert from 'node:assert/strict'
import { fieldDisplayNumber } from '../../web/src/utils/field-display.ts'

test('numeric codes lose display-only leading zeroes', () => {
  for (const n of [1, 2, 10, 36, 100, 115]) {
    const field = { code: String(n).padStart(4, '0'), displaySequence: n, id: `identity-${n}` }
    const before = structuredClone(field)
    assert.equal(fieldDisplayNumber(field), String(n))
    assert.deepEqual(field, before)
  }
})

test('prefixed canonical codes use supplied canonical sequence, never embedded digits', () => {
  assert.equal(fieldDisplayNumber({ code: 'CJ-2024-0008', displaySequence: 36 }), '36')
  assert.equal(fieldDisplayNumber({ code: 'CJ-2024-0008' }), '--')
  assert.equal(fieldDisplayNumber({ displaySequence: 115 }), '115')
})

test('invalid or absent sequence cannot invent identity', () => {
  for (const displaySequence of [undefined, null, -1, 1.5, 'not a number']) {
    assert.equal(fieldDisplayNumber({ code: 'CJ-0008', displaySequence }), '--')
  }
})
