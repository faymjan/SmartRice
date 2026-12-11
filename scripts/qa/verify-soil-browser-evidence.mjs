import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const output=process.argv[2]
assert(output,'Pass the completed real browser evidence directory')
const read=(file)=>JSON.parse(fs.readFileSync(file,'utf8'))
const qa=read(path.join(output,'VISUAL_QA_RESULT.json'))
assert(!qa.failure,qa.failure)
const before=read(path.join(output,'..','soil-primary-apply-v1','before.json'))
const plan=read(path.join(output,'..','soil-primary-apply-v1','assignment-plan.json'))
const distribution=read(path.join(output,'..','soil-appendix-preflight','field-sample-spatial-distribution.json'))
const originals=new Map(before.tb_soil_nutrient.map(r=>[String(r.id),r]))
const mappings={rawNo:'raw_no',longitude:'longitude',latitude:'latitude',ph:'ph',
  organicMatterGKg:'organic_matter_g_kg',alkaliNMgKg:'alkali_n_mg_kg',
  availableKMgKg:'available_k_mg_kg',availablePMgKg:'available_p_mg_kg',
  totalNGKg:'total_n_g_kg',totalKGKg:'total_k_g_kg',totalPGKg:'total_p_g_kg'}
for(const field of qa.soil.fields){
  assert.equal(field.samples.length,1)
  const sample=field.samples[0],original=originals.get(String(sample.id))
  assert(original&&original.remark==='UT_CSV_IMPORT','Only authentic reconciled source records may be primary')
  for(const [api,db] of Object.entries(mappings)){
    assert.equal(Number(sample[api]),Number(original[db]),`${field.id}/${api}: raw source value/coordinate changed`)
  }
  const expected=plan.assignments.find(p=>String(p.fieldId)===field.id)
  assert.equal(sample.assignmentType,expected.assignmentType)
  assert.equal(String(sample.originalContainingFieldId),String(expected.originalContainingFieldId))
  for(const variable of Object.values(field.readiness.variables)){
    assert.deepEqual(variable.sourceSampleIds.map(String),[String(sample.id)])
    assert.equal(variable.methodParams.assignmentType,sample.assignmentType)
    assert.equal(variable.methodParams.sourceSha256,plan.sourceSha256)
    assert.equal(variable.interpolationMethod,null)
  }
  const clicked=qa.fields.results.find(f=>f.id===field.id)
  assert(clicked?.popup&&clicked.primarySampleId===String(sample.id))
}
const cohorts={single:[],multiple:[],previouslyMissing:[]}
for(const screenshot of qa.fields.listSamples){
  const row=distribution.find(r=>String(r[0])===screenshot.id)
  const cohort=row[2]===0?'previouslyMissing':row[2]===1?'single':'multiple'
  cohorts[cohort].push(screenshot.id)
}
assert(Object.values(cohorts).every(ids=>ids.length>0),'Browser examples must cover all original soil cohorts')
const fields=qa.soil.fields,unique=new Set(fields.map(f=>String(f.samples[0].id)))
const gates={
  SOIL_PRIMARY_BINDING_COUNT:fields.length,SOIL_PRIMARY_BINDING_UNIQUE_SAMPLE_COUNT:unique.size,
  SOIL_DUPLICATE_PRIMARY_SAMPLE_USE_COUNT:fields.length-unique.size,
  BROWSER_SOIL_VALUE_AND_COORDINATE_PRESERVATION_GATE:'PASS',
  BROWSER_SOIL_COHORT_EXAMPLES:cohorts,
  CULTIVATION_SOIL_BINDING_COVERAGE:`${fields.length}/${qa.fields.apiTotal}`,
  CULTIVATION_SIX_FIELD_COMPLETE_COUNT:fields.filter(f=>Object.values(f.readiness.variables).length===6&&Object.values(f.readiness.variables).every(v=>v.value!=null)).length,
  CULTIVATION_MISSING_MEASURED_MOISTURE_COUNT:fields.filter(f=>f.readiness.variables.moisture_g_per_kg.value===null).length,
  CULTIVATION_SINGLE_FIELD_SAMPLE_GATE:'PASS',CULTIVATION_MULTI_FIELD_SAMPLE_GATE:'PASS',
  CULTIVATION_PER_FIELD_PROVENANCE_GATE:'PASS',CULTIVATION_EXECUTION_PREFLIGHT_GATE:'READY_PRIMARY_SAMPLE'
}
assert.equal(fields.length,115);assert.equal(unique.size,115)
assert.equal(gates.CULTIVATION_SIX_FIELD_COMPLETE_COUNT,0)
assert.equal(gates.CULTIVATION_MISSING_MEASURED_MOISTURE_COUNT,115)
assert.equal(qa.soil.batch.batchSubmitAllowed,true)
fs.writeFileSync(path.join(output,'SOIL_BROWSER_GATE_SUMMARY.json'),JSON.stringify(gates,null,2))
console.log(JSON.stringify(gates,null,2))
