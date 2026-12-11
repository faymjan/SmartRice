// Actual Smart Rice + accepted Canonical runtime. Creates only named local QA plans.
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const out=process.env.SMART_RICE_E2E_OUTPUT_DIR
const contextPath=process.env.SMART_RICE_CULTIVATION_INPUT_CONTEXT
assert(out&&contextPath,'Evidence directory and genuine saved input context required')
fs.mkdirSync(out,{recursive:true})
const context=JSON.parse(fs.readFileSync(contextPath,'utf8')).rows[0]
assert(context.id==='2096875145457532929','Use the existing user-authored scenario, not invented observations')
const base=process.env.SMART_RICE_E2E_URL||'http://127.0.0.1:16539'
const tabs=await fetch('http://127.0.0.1:19229/json/list').then(r=>r.json())
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl)
await new Promise((r,j)=>{ws.addEventListener('open',r,{once:true});ws.addEventListener('error',j,{once:true})})
let id=0;const pending=new Map(),errors=[],network=[]
ws.addEventListener('message',({data})=>{const m=JSON.parse(data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);if(p)m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}
 if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text)
 if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')errors.push(m.params.args.map(a=>a.description||a.value).join(' '))
 if(m.method==='Network.responseReceived'){const r=m.params.response;if(r.url.startsWith(base))network.push({path:new URL(r.url).pathname,status:r.status})}})
const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))})
const evaluate=async expression=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
const delay=ms=>new Promise(r=>setTimeout(r,ms))
const until=async expression=>{for(let n=0;n<160;n++){if(await evaluate(expression))return;await delay(250)}throw Error('UI timeout: '+expression)}
const mouse=async p=>{await send('Input.dispatchMouseEvent',{type:'mouseMoved',...p});for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,...p,button:'left',clickCount:1})}
const click=async selector=>mouse(await evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing control');e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`))
const clickText=async (text,scope='document')=>{
 await delay(850)
 return mouse(await evaluate(`(()=>{const e=[...${scope}.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(text)}&&e.getBoundingClientRect().width);if(!e)throw Error('Missing button '+${JSON.stringify(text)});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`))
}
const screenshot=async name=>{const r=await send('Page.captureScreenshot',{format:'png',fromSurface:true});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(r.data,'base64'))}
const api=code=>evaluate(`(async()=>{const api=await import('/src/api/business/planting-plan/index.ts');${code}})()`)
const save=(name,value)=>fs.writeFileSync(path.join(out,name),JSON.stringify(value,null,2))
const report={gate:'BLOCKED',createdPlans:[],products:[],errors,network}
const statePath=path.join(out,'execution-state.json')
const state=fs.existsSync(statePath)?JSON.parse(fs.readFileSync(statePath,'utf8')):{}
try{
 await send('Page.enable');await send('Runtime.enable');await send('Network.enable')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false})
 await send('Network.clearBrowserCookies')
 await send('Storage.clearDataForOrigin',{origin:base,storageTypes:'local_storage,session_storage'})
 await send('Page.navigate',{url:base+'/login'})
 await until("location.pathname==='/login'&&document.body.innerText.includes('立即登录')")
 if(await evaluate("location.pathname==='/login'")){
  let password=process.env.SMART_RICE_E2E_PASSWORD;delete process.env.SMART_RICE_E2E_PASSWORD;assert(password)
  await evaluate(`(async()=>{const api=await import('/src/api/auth/index.ts');const rsa=await import('/src/utils/rsa.ts');const auth=await import('/src/utils/auth.ts');const login=await api.postUserLogin({userAccount:'smartRiceAdminLocalQa',encryptedPassword:rsa.encryptByPublicKey(${JSON.stringify(password)})});if(login.code!==200||!login.data?.tokenValue)throw Error('Real QA authentication failed');auth.setToken(login.data.tokenValue);const me=await api.getCurrentUser();if(me.code!==200)throw Error('Real account lookup failed');return true})()`)
  password='';report.authenticationMethod='REAL_APP_AUTH_API'
 }
 for(const [kind,ids] of [['single',['1']],['multi',['1','2']]]){
  const name=`CULTIVATION-ACCEPTED-20260913-${kind.toUpperCase()}`
  if(!state[kind]){
   const body={farmId:'2100812920000000001',planName:name,planDesc:'Local real-field execution QA; scenario inputs from user plan 2096875145457532929. No soil reassignment or moisture estimates.',fieldIds:ids,inputParams:context.inputParams,autoExecute:false}
   const created=await api(`return api.createPlantingPlan(${JSON.stringify(body)})`)
   assert.equal(created.code,200);state[kind]={planId:String(created.data),name,fieldIds:ids};save('execution-state.json',state)
  }
  report.createdPlans.push(state[kind])
  await send('Page.navigate',{url:base+'/screen/planting-plan'})
  await until("Boolean(document.querySelector('input[placeholder=\"方案名称\"]'))")
  await evaluate(`(()=>{const e=document.querySelector('input[placeholder="方案名称"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,${JSON.stringify(name)});e.dispatchEvent(new Event('input',{bubbles:true}))})()`)
  await clickText('查询');await until(`document.querySelector('.history-card')?.innerText.includes(${JSON.stringify(name)})`)
  await delay(1200) // Wait for the real panel's slide-in transition before mouse hit-testing.
  const card=`[...document.querySelectorAll('.history-card')].find(e=>e.innerText.includes(${JSON.stringify(name)}))`
  let detail=(await api(`return api.getPlantingPlanById(${JSON.stringify(state[kind].planId)})`)).data
  if(detail.status==='draft'){
   await clickText('执行',card);await until("Boolean(document.querySelector('.el-message-box'))")
   await clickText('确定',"document.querySelector('.el-message-box')")
   state[kind].browserExecuteClicked=true;save('execution-state.json',state)
  }
  assert(state[kind].browserExecuteClicked,'Execution must be triggered by the real UI')
  await clickText('详情',card)
  for(let n=0;n<120;n++){
   detail=(await api(`return api.getPlantingPlanProgress(${JSON.stringify(state[kind].planId)})`)).data
   if(['success','failed'].includes(detail.status))break
   if(n%5===0)console.log(`${kind}: ${detail.progressMessage||detail.status}`)
   await delay(2000)
  }
  if(['success','failed'].includes(detail.status)) detail=(await api(`return api.getPlantingPlanById(${JSON.stringify(state[kind].planId)})`)).data
  save(kind+'-persisted-result.json',detail)
  assert.equal(detail.status,'success',detail.errorMessage||'execution incomplete')
  if(kind==='single'){
   assert(detail.pdfObjectKey&&detail.algorithmReportId)
   assert.equal(detail.resultJson.plan.original_input.externalSoil.moisture_g_per_kg,null)
   assert(detail.resultJson.plan.original_input.decisionField)
  }else{
   const fields=detail.resultJson.fields;assert.equal(fields.length,2)
   assert.equal(detail.resultJson.schema,'CULTIVATION_PARENT_REPORT_V1')
   assert.equal(detail.pdfObjectKey,`planting-plan/${state[kind].planId}/result_plan.pdf`)
   assert.equal(new Set(fields.map(f=>f.taskId)).size,2);assert.equal(new Set(fields.map(f=>f.reportId)).size,2)
   assert.equal(new Set(fields.map(f=>f.soilEligibility.variables.total_n_g_per_kg.sourceTestId)).size,2)
   for(const f of fields){
    assert.equal(f.status,'SUCCESS');assert.equal(f.inputPayload.externalSoil.moisture_g_per_kg,null)
    assert.equal(f.resultJson.plan.original_input.externalSoil.moisture_g_per_kg,null)
    assert.equal(f.resultJson.plan.original_input.decisionField,f.inputPayload.decisionField)
    assert.equal(f.resultJson.report_id,f.reportId);assert(!f.pdfObjectKey)
    assert.equal(f.canonicalExecution.source_commit,'f68bd7f0f2d8f33e28183f57e52d3063badfad2d')
    assert.equal(f.canonicalExecution.contract_fingerprint,'de29f52fce5a66016d254dfbc31e6b8ccb7b1d052e543dd71ae55b4443213a61')
   }
  }
  // Reload from persistence, not transient component state.
  await clickText('详情',card);await until("document.body.innerText.includes('分析结果摘要')")
  await delay(900)
  await clickText('分析结果摘要');await until("Boolean(document.querySelector('.result-summary-panel'))")
  await delay(700)
  const fieldIds=kind==='multi'?ids:[undefined]
  for(let i=0;i<fieldIds.length;i++){
   const fieldId=fieldIds[i]
   if(kind==='multi'&&i){
    await click('[data-testid=cultivation-field-result-selector] .el-select__wrapper')
    await until("[...document.querySelectorAll('.el-select-dropdown__item')].filter(e=>e.getBoundingClientRect().height>0).length>=2")
    await delay(400)
    await mouse(await evaluate(`(()=>{const e=[...document.querySelectorAll('.el-select-dropdown__item')].filter(e=>e.getBoundingClientRect().height>0)[${i}];const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`));await delay(500)
   }
   const text=await evaluate("document.querySelector('.result-summary-panel').innerText")
   const reportId=kind==='multi'?detail.resultJson.fields[i].reportId:detail.algorithmReportId
   assert(text.includes(reportId));assert(text.includes('南粳46'))
   await screenshot(`${kind}-field-${fieldId||'1'}-1440`)
  }
  const pdf=await api(`const b=await api.downloadPlantingPlanPdf(${JSON.stringify(state[kind].planId)});const a=await b.arrayBuffer();return {size:a.byteLength,magic:new TextDecoder().decode(a.slice(0,5)),sha256:[...new Uint8Array(await crypto.subtle.digest('SHA-256',a))].map(b=>b.toString(16).padStart(2,'0')).join('')}`)
  assert(pdf.size>1000&&pdf.magic==='%PDF-')
  report.products.push({kind,parentTaskId:state[kind].planId,reportId:detail.algorithmReportId,fieldCount:kind==='multi'?2:1,pdf})
 }
 report.sizes=[]
 for(const [width,height] of [[1920,1080],[1440,900],[390,844]]){
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});await delay(1200)
  const visual=await evaluate(`(()=>{const e=document.querySelector('.result-summary-panel');const r=e.getBoundingClientRect();return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,rect:{x:r.x,right:r.right,y:r.y,bottom:r.bottom},broken:[...document.images].filter(e=>e.complete&&!e.naturalWidth).length,text:e.innerText}})()`)
  await screenshot('cultivation-result-'+width);report.sizes.push(visual)
  assert(visual.scrollWidth<=width&&visual.rect.x>=0&&visual.rect.right<=width,'Result panel clips viewport')
  assert.equal(visual.broken,0)
 }
 assert.equal(errors.length,0);assert(network.every(r=>r.status<400));report.gate='PASS'
}catch(e){report.failure=e.message;await screenshot('execution-failure').catch(()=>{})}
finally{save('cultivation-execution-browser.json',report);ws.close()}
console.log(JSON.stringify({gate:report.gate,failure:report.failure,plans:report.createdPlans,products:report.products,errors,networkErrors:network.filter(r=>r.status>=400)},null,2))
if(report.gate!=='PASS')process.exitCode=1
