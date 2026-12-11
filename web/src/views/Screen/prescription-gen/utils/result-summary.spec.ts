import assert from 'node:assert/strict'
import { getStatisticsRows } from './result-summary.util'

const row = (stats: Record<string, unknown>) => getStatisticsRows({ stats }).find(r => r.label === '各级施肥量')?.value
assert.equal(row({level_rates:[11.7,13],dose_control:{actual_execution:{level_rates_kg_ha:[174.8,195.6]}}}), '174.8 / 195.6 kg/ha')
assert.equal(row({level_rates:[0,25],dose_control:{actual_execution:{level_rates_kg_ha:[0,375]}}}), '0.0 / 375.0 kg/ha')
assert.equal(row({level_rates:[525,600]}),'525.0 / 600.0 kg/ha')
assert.equal(row({levelRates:[525,600]}),'525.0 / 600.0 kg/ha')
assert.equal(row({level_rates:[],dose_control:{actual_execution:{level_rates_kg_ha:[]}}}),undefined)
console.log('Prescription summary explicit kg/ha and legacy contract: PASS')
