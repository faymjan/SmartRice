// View the already-accepted M3M result only. Never execute or download again.
import fs from 'node:fs'
import path from 'node:path'
import assert from 'node:assert/strict'
const out=process.env.SMART_RICE_E2E_OUTPUT_DIR;if(!out)throw Error('Evidence directory required')
fs.mkdirSync(out,{recursive:true})
const tabs=await fetch('http://127.0.0.1:19229/json/list').then(r=>r.json())
const ws=new WebSocket(tabs.find(t=>t.type==='page').webSocketDebuggerUrl)
await new Promise(r=>ws.addEventListener('open',r,{once:true}))
let id=0;const pending=new Map(),errors=[],network=[]
ws.addEventListener('message',({data})=>{const m=JSON.parse(data);if(m.id){const p=pending.get(m.id);pending.delete(m.id);if(p)m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}
if(m.method==='Runtime.exceptionThrown')errors.push(m.params.exceptionDetails.text)
if(m.method==='Runtime.consoleAPICalled'&&m.params.type==='error')errors.push(m.params.args.map(a=>a.description||a.value).join(' '))
if(m.method==='Network.responseReceived'){const r=m.params.response;if(r.url.includes('/api/'))network.push({path:new URL(r.url).pathname,status:r.status,mime:r.mimeType})}})
const send=(method,params={})=>new Promise((resolve,reject)=>{const n=++id;pending.set(n,{resolve,reject});ws.send(JSON.stringify({id:n,method,params}))})
const evaluate=async expression=>{const r=await send('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);return r.result.value}
const delay=ms=>new Promise(r=>setTimeout(r,ms))
const until=async expression=>{for(let n=0;n<120;n++){if(await evaluate(expression))return;await delay(250)}throw Error('UI timeout: '+expression)}
const click=async text=>{const p=await evaluate(`(()=>{const e=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()===${JSON.stringify(text)}&&e.getBoundingClientRect().width);if(!e)throw Error('Missing '+${JSON.stringify(text)});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`);for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,...p,button:'left',clickCount:1})}
const result={gate:'BLOCKED',taskId:'2098765616596893697',executionRerun:false,sizes:[],errors,network}
try{
 await send('Page.enable');await send('Runtime.enable');await send('Network.enable')
 await send('Emulation.setDeviceMetricsOverride',{width:1920,height:1080,deviceScaleFactor:1,mobile:false})
 await send('Page.navigate',{url:'http://127.0.0.1:16539/screen/prescription-gen'})
 await until("Boolean(document.querySelector('input[placeholder=\"任务名称\"]'))")
 await evaluate(`(()=>{const e=document.querySelector('input[placeholder="任务名称"]');Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,'E2E-20260912-212251-uav_multispectral');e.dispatchEvent(new Event('input',{bubbles:true}))})()`)
 await delay(400);await click('查询');await delay(1500)
 const detailPoint=await evaluate(`(()=>{const card=[...document.querySelectorAll('.history-card')].find(e=>e.innerText.includes('E2E-20260912-212251-uav_multispectral'));if(!card)throw Error('Accepted M3M task not in real history');const e=[...card.querySelectorAll('button')].find(e=>e.textContent.trim()==='详情');e.scrollIntoView({block:'center'});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`)
 for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,...detailPoint,button:'left',clickCount:1})
 await until("document.body.innerText.includes('下载 ZIP')")
 await until("document.querySelector('.result-summary-panel .panel-title')?.innerText.includes('uav_multispectral')")
 await delay(4000)
 for(const [width,height] of [[1920,1080],[1440,900],[390,844]]){
  await send('Emulation.setDeviceMetricsOverride',{width,height,deviceScaleFactor:1,mobile:width===390});await delay(1700)
  const state=await evaluate(`(()=>{const button=[...document.querySelectorAll('button')].find(e=>e.textContent.trim()==='下载 ZIP'&&e.getBoundingClientRect().width);const panel=button?.closest('.result-summary-panel');const rect=e=>{const r=e.getBoundingClientRect();return{x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height}};return {width:innerWidth,scrollWidth:document.documentElement.scrollWidth,panel:panel?rect(panel):null,buttons:[...document.querySelectorAll('button')].filter(e=>/下载 ZIP|下载 TIF/.test(e.textContent)&&e.getBoundingClientRect().width).map(e=>({text:e.textContent.trim(),disabled:e.disabled,...rect(e)})),brokenImages:[...document.images].filter(e=>e.complete&&!e.naturalWidth).length,text:document.body.innerText.slice(0,15000)}})()`)
  const shot=await send('Page.captureScreenshot',{format:'png',fromSurface:true});fs.writeFileSync(path.join(out,`prescription-${width}.png`),Buffer.from(shot.data,'base64'))
  result.sizes.push(state)
  assert(state.scrollWidth<=width,'Document horizontal overflow'); assert(state.panel&&state.panel.x>=0&&state.panel.right<=width,'Panel clipped')
  assert(state.buttons.length===2&&state.buttons.every(b=>b.x>=0&&b.right<=width&&b.y>=0&&b.bottom<=height&&!b.disabled),'Download control clipping')
  assert.equal(state.brokenImages,0)
  state.tabs=[]
  for(const label of ['处方摘要','结果图层']){
   const point=await evaluate(`(()=>{const e=[...document.querySelectorAll('.result-summary-panel [role=tab]')].find(e=>e.textContent.trim()===${JSON.stringify(label)});const r=e.getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`)
   for(const type of ['mousePressed','mouseReleased'])await send('Input.dispatchMouseEvent',{type,...point,button:'left',clickCount:1})
   await delay(700)
   const tabState=await evaluate(`(()=>{const e=[...document.querySelectorAll('.result-summary-scroll')].find(e=>e.getBoundingClientRect().height>0);return {text:e?.innerText,clientWidth:e?.clientWidth,scrollWidth:e?.scrollWidth,clientHeight:e?.clientHeight,scrollHeight:e?.scrollHeight,brokenImages:[...document.images].filter(e=>e.complete&&!e.naturalWidth).length}})()`)
   state.tabs.push({label,...tabState});assert(tabState.clientWidth>0&&tabState.scrollWidth<=tabState.clientWidth,'Tab horizontal clipping');assert.equal(tabState.brokenImages,0)
   const shot=await send('Page.captureScreenshot',{format:'png',fromSurface:true});fs.writeFileSync(path.join(out,`prescription-${width}-${label==='处方摘要'?'summary':'layers'}.png`),Buffer.from(shot.data,'base64'))
  }
 }
 assert.equal(errors.length,0);assert(network.every(r=>r.status<400));result.gate='PASS'
}catch(e){result.failure=e.message}
finally{fs.writeFileSync(path.join(out,'prescription-responsive.json'),JSON.stringify(result,null,2));ws.close()}
console.log(JSON.stringify({...result,network:network.filter(r=>r.status>=400),sizes:result.sizes.map(({text,tabs,...s})=>({...s,tabs:tabs?.map(({text,...t})=>t)}))},null,2));if(result.gate!=='PASS')process.exitCode=1
