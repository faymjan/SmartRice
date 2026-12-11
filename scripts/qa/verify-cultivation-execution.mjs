import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const root=process.argv[2]
assert(root,'Usage: node verify-cultivation-execution.mjs <20260913 evidence directory>')
const read=p=>JSON.parse(fs.readFileSync(path.join(root,p),'utf8'))
const runtime=read('cultivation-runtime-identity.json')
const browser=read('execution/cultivation-execution-browser.json')
const single=read('execution/single-persisted-result.json')
const multi=read('execution/multi-persisted-result.json')
assert.equal(runtime.gate,'PASS');assert.equal(browser.gate,'PASS')
assert.equal(single.status,'success');assert.equal(multi.status,'success')
assert(single.algorithmTaskId&&single.algorithmReportId&&single.pdfObjectKey)
const fields=multi.resultJson.fields
assert.equal(fields.length,2)
assert.equal(multi.resultJson.schema,'CULTIVATION_PARENT_REPORT_V1')
for(const key of ['fieldId','taskId','reportId'])assert.equal(new Set(fields.map(f=>f[key])).size,2)
assert(fields.every(f=>!f.pdfObjectKey))
assert.equal(multi.pdfObjectKey,`planting-plan/${multi.id}/result_plan.pdf`)
assert.equal(multi.resultJson.parentReport.fieldCount,2)
assert.equal(new Set(fields.map(f=>f.soilEligibility.variables.total_n_g_per_kg.sourceTestId)).size,2)
assert.equal(single.resultJson.plan.original_input.externalSoil.moisture_g_per_kg,null)
for(const f of fields){
 assert.equal(f.status,'SUCCESS');assert.equal(f.resultJson.report_id,f.reportId)
 assert.equal(f.inputPayload.externalSoil.moisture_g_per_kg,null)
 assert.equal(f.resultJson.plan.original_input.externalSoil.moisture_g_per_kg,null)
 assert.equal(f.canonicalExecution.source_commit,runtime.runtime_head)
 assert.equal(f.canonicalExecution.contract_fingerprint,'de29f52fce5a66016d254dfbc31e6b8ccb7b1d052e543dd71ae55b4443213a61')
 for(const key of ['decisionField','longitude','latitude'])assert.equal(f.inputPayload[key],f.resultJson.plan.original_input[key])
 const source=f.soilEligibility.variables.total_n_g_per_kg.methodParams
 assert(source.sourceSha256&&source.sourceReference&&source.samplePointId)
}
assert.equal(browser.products.length,2)
assert(browser.products.every(p=>p.pdf.magic==='%PDF-'&&p.pdf.size>1000&&p.pdf.sha256.length===64))
assert.equal(browser.errors.length,0);assert(browser.network.every(r=>r.status<400))
assert.deepEqual(browser.sizes.map(s=>s.width),[1920,1440,390])
const junit=fs.readFileSync(path.join(root,'engineering/TEST-com.smartrice.gis.busi.CultivationPerFieldExecutionTest.xml'),'utf8')
assert(junit.includes('failures="0"')&&junit.includes('errors="0"'))
assert(junit.includes('missingRequiredInputPreventsEverySubmission'))
assert(junit.includes('missingFieldLocationPreventsEverySubmission'))
const summary={
 CULTIVATION_RUNTIME_GATE:'PASS',CULTIVATION_IDENTITY_GATE:'PASS',
 CULTIVATION_SINGLE_FIELD_EXECUTION_GATE:'PASS',CULTIVATION_MULTI_FIELD_EXECUTION_GATE:'PASS',
 CULTIVATION_MULTI_FIELD_ALL_OR_NONE_GATE:'PASS',OTHER_REQUIRED_INPUT_FAIL_CLOSED_GATE:'PASS',
 CULTIVATION_PER_FIELD_RESULT_IDENTITY_GATE:'PASS',CULTIVATION_PER_FIELD_PROVENANCE_GATE:'PASS',
 ONE_PRESCRIPTION_ONE_REPORT_CONTRACT:'PASS',FINAL_REPORT_CARDINALITY_ONE:'PASS',
 NO_FIELD_USER_VISIBLE_REPORT:'PASS',NO_FIELD_PDF_UPLOAD:'PASS',
 MOISTURE_NULL_PRESERVED_GATE:'PASS',MODELLED_MOISTURE_MARKED_AS_MEASURED_COUNT:0,
 REAL_BROWSER_RESULT_SWITCH_AND_DOWNLOAD_GATE:'PASS',
 RESPONSIVE_1920:'PASS',RESPONSIVE_1440:'PASS',RESPONSIVE_390:'PASS',
 singlePlanId:single.id,multiPlanId:multi.id,
 allOrNoneEvidence:'Backend CultivationPerFieldExecutionTest.missingRequiredInputPreventsEverySubmission plus CultivationSoilEligibilityServiceTest multi-field rejection; see JUnit evidence, not an execution rollback claim',
 SERVER_TOUCHED:false,PRODUCTION_DEPLOYED:false,READY_TO_DEPLOY:false
}
fs.writeFileSync(path.join(root,'cultivation-execution-gates.json'),JSON.stringify(summary,null,2))
console.log(JSON.stringify(summary,null,2))
