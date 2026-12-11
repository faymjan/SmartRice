import assert from 'node:assert/strict'
import { buildM3MFeatureInfoQuery, extractM3MRateLegend, interpretM3MPixelRate,
  parseM3MFeatureInfo, rateForUnit } from './m3m-rate-legend.util'

const ha = [173.94290161132812, 175.13270568847656, 211.58444213867188,
  258.19256591796875, 268.1039733886719]
const mu = [11.596193440755208, 11.675513712565104, 14.105629475911458,
  17.212837727864585, 17.873598225911458]
const zones = ha.map((rate, index) => ({ id: index + 1, label: `等级${index + 1}`,
  color: ['#2d2a7f', '#3a6bbf', '#36c2c4', '#f3c64e', '#de6a29'][index], rate }))
const summary = { stats: { dose_control: { actual_execution: { level_rates_kg_per_mu: mu } } } }
const manifest = { mapService: { wmsUrl: 'http://127.0.0.1:8080/geoserver/wms',
  wmsGetmapLayers: 'rice_algorithm_server:uav_rx_test', layerKind: 'prescription_map',
  latLonBbox: [121.556807, 31.660834, 121.558491, 31.664950],
  legendSnapshot: { kind: 'dose_threshold', unit: 'kg/ha', zones } } }

const legend = extractM3MRateLegend(summary, manifest)
assert(legend)
assert.equal(legend.levels.length, 5)
assert.equal(legend.kgMuAvailable, true)
assert.equal(rateForUnit(legend.levels[2], 'kg/亩'), mu[2])
assert.equal(rateForUnit(legend.levels[2], 'kg/ha'), ha[2])
assert.deepEqual(interpretM3MPixelRate(0, legend), { kind: 'nodata' })
assert.equal(interpretM3MPixelRate(ha[3], legend).kind, 'rate')
assert.equal((interpretM3MPixelRate(ha[3], legend) as { level: { id: string } }).level.id, '4')
assert.equal(parseM3MFeatureInfo({ features: [{ properties: { GRAY_INDEX: ha[1] } }] }), ha[1])
assert.equal(buildM3MFeatureInfoQuery(legend, 121.5576, 31.663)?.get('REQUEST'), 'GetFeatureInfo')
assert.equal(buildM3MFeatureInfoQuery(legend, 120, 31.663), null)
assert.equal(extractM3MRateLegend(summary, { mapService: { ...manifest.mapService,
  legendSnapshot: { kind: 'dose_threshold', unit: 'kg/ha', zones: [] } } }), null)
assert.equal(extractM3MRateLegend(summary, { mapService: { ...manifest.mapService,
  legendSnapshot: { kind: 'dose_threshold', unit: 'kg/ha', zones: [{ id: 1, rate: 99 }] } } }), null)
assert.equal(extractM3MRateLegend(null, manifest)?.kgMuAvailable, false)
console.log('M3M authoritative rate legend, units, GetFeatureInfo, nodata: PASS')
