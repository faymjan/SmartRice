import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'

const out=process.env.SMART_RICE_E2E_OUTPUT_DIR
if(!out)throw Error('Evidence output directory required')
fs.mkdirSync(out,{recursive:true})
const base=process.env.SMART_RICE_E2E_URL||'http://127.0.0.1:16539'
const tabs=await fetch(`http://127.0.0.1:${process.env.SMART_RICE_CDP_PORT||19229}/json/list`).then(r=>r.json())
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl)
await new Promise((r,j)=>{ws.addEventListener('open',r,{once:true});ws.addEventListener('error',j,{once:true})})
let id=0;const pending=new Map(),errors=[],network=[]
ws.addEventListener('message',({data})=>{const m=JSON.parse(data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);if(p)m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}
 if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text)
 if(m.method==='Network.responseReceived'){const r=m.params.response;if(r.url.startsWith(base))network.push({path:new URL(r.url).pathname,status:r.status})}
})
const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))})
const evaluate=async expression=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
const delay=ms=>new Promise(r=>setTimeout(r,ms))
const until=async expression=>{for(let n=0;n<120;n++){if(await evaluate(expression))return;await delay(250)}throw Error('UI wait timed out: '+expression)}
const click=async selector=>{const p=await evaluate(`(()=>{const e=document.querySelector(${JSON.stringify(selector)});if(!e)throw Error('Missing control');e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);await send('Input.dispatchMouseEvent',{type:'mousePressed',...p,button:'left',clickCount:1});await send('Input.dispatchMouseEvent',{type:'mouseReleased',...p,button:'left',clickCount:1})}
const clickText=async text=>{const p=await evaluate(`(()=>{const e=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(text)}&&e.getBoundingClientRect().width);if(!e)throw Error('Missing button');const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`);await send('Input.dispatchMouseEvent',{type:'mousePressed',...p,button:'left',clickCount:1});await send('Input.dispatchMouseEvent',{type:'mouseReleased',...p,button:'left',clickCount:1})}
const screenshot=async name=>{const r=await send('Page.captureScreenshot',{format:'png',fromSurface:true});fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(r.data,'base64'))}
const report={gate:'BLOCKED',errors,network}
try{
 await send('Page.enable');await send('Runtime.enable');await send('Network.enable')
 await send('Emulation.setDeviceMetricsOverride',{width:1440,height:900,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:base+'/login'})
 await until("document.body.innerText.includes('立即登录')||location.pathname.startsWith('/screen/')")
 if(await evaluate("location.pathname==='/login'")){
 await clickText('立即登录')
 let password=process.env.SMART_RICE_E2E_PASSWORD;delete process.env.SMART_RICE_E2E_PASSWORD
 assert(password,'QA login credential required')
 await until("Boolean(document.querySelector('input[placeholder=\"请输入登录密码\"]'))")
 await evaluate(`(()=>{for(const [p,v] of ${JSON.stringify([['请输入系统账号','smartRiceAdminLocalQa'],['请输入登录密码',password]])}){const e=document.querySelector('input[placeholder="'+p+'"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,v);e.dispatchEvent(new Event('input',{bubbles:true}))}})()`)
 password='';await clickText('立 即 登 录');await delay(2200)
 }
 await send('Page.navigate',{url:base+'/screen/planting-plan'})
 await until("Boolean(document.querySelector('[data-testid=add-planting-plan]'))")
 await click('[data-testid=add-planting-plan]')
 await until("document.querySelector('[data-testid=cultivation-field-multi-select]')?.dataset.fieldOptionCount==='115'")
 report.visibleBusinessFieldCount=115
 await click('.field-multi-selector .el-select__wrapper')
 await until("document.querySelectorAll('.cultivation-field-select-popper .el-select-dropdown__item').length===115")
 await delay(600)
 for(const [index,kind] of [[0,'single'],[1,'multi']]){
   await click(`.cultivation-field-select-popper .el-select-dropdown__item:nth-child(${index+1})`)
   await until(`document.querySelector('[data-testid=cultivation-batch-preflight]')?.dataset.selectedFieldCount==='${index+1}'`)
   await until("document.querySelector('[data-testid=cultivation-batch-preflight]')?.dataset.batchSubmitAllowed==='true'")
   report[kind]=await evaluate(`(()=>{const e=document.querySelector('[data-testid=cultivation-batch-preflight]');return {selected:Number(e.dataset.selectedFieldCount),ready:Number(e.dataset.readyFieldCount),allowed:e.dataset.batchSubmitAllowed,reason:document.querySelector('[data-testid=cultivation-block-reason]')?.innerText||''}})()`)
   assert.equal(report[kind].ready,index+1);assert.equal(report[kind].reason,'')
   await screenshot('cultivation-'+kind+'-null-moisture-preflight')
   await delay(400)
 }
 await send('Input.dispatchKeyEvent',{type:'keyDown',key:'Escape',code:'Escape',windowsVirtualKeyCode:27});await send('Input.dispatchKeyEvent',{type:'keyUp',key:'Escape',code:'Escape',windowsVirtualKeyCode:27})
 report.readiness=await evaluate(`(async()=>{const api=await import('/src/api/business/planting-plan/index.ts');return Promise.all(['1','2'].map(id=>api.getCultivationSoilEligibility(id)))})()`)
 assert(report.readiness.every(r=>r.code===200&&r.data.status.startsWith('READY_')&&r.data.variables.moisture_g_per_kg.value==null&&!r.data.missingVariables.includes('moisture_g_per_kg')))
 report.allFields=await evaluate(`(async()=>{const api=await import('/src/api/business/planting-plan/index.ts');const fields=(await api.queryFieldsByBbox({minLng:120.85,minLat:30.69,maxLng:122.12,maxLat:31.87})).data;return (await api.preflightCultivationBatch({farmId:'2100812920000000001',fields:fields.map(f=>({fieldId:f.id}))})).data})()`)
 assert.equal(report.allFields.selectedFieldCount,115);assert.equal(report.allFields.readyFieldCount,115)
 assert.equal(new Set(report.allFields.fields.map(f=>f.primarySample.id)).size,115)
 assert(report.allFields.fields.every(f=>f.soilExecutionReadiness.variables.moisture_g_per_kg.value===null))
 report.gate='PASS';report.executionGate='NOT_RUN';report.missingMoistureWarningBlockingCount=0
}catch(e){report.failure=e.message;await screenshot('cultivation-failure').catch(()=>{})}
finally{fs.writeFileSync(path.join(out,'cultivation-browser.json'),JSON.stringify(report,null,2));ws.close()}
console.log(JSON.stringify({...report,readiness:undefined,allFields:report.allFields?{selected:report.allFields.selectedFieldCount,ready:report.allFields.readyFieldCount}:undefined,network:network.filter(r=>r.status>=400)},null,2));if(report.gate!=='PASS')process.exitCode=1
