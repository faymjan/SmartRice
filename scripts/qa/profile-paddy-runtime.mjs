import fs from 'node:fs'
import path from 'node:path'

const outputDirectory = process.env.SMART_RICE_E2E_OUTPUT_DIR
const frontendUrl = process.env.SMART_RICE_FRONTEND_URL
const port = Number(process.env.SMART_RICE_CDP_PORT)
let password = process.env.SMART_RICE_E2E_PASSWORD
process.env.SMART_RICE_E2E_PASSWORD = ''
if (!outputDirectory || !frontendUrl || !port || !password) throw new Error('Profiler configuration is incomplete')

const delay = (milliseconds) => new Promise(resolve => setTimeout(resolve, milliseconds))
const pending = new Map()
const requests = new Map()
const network = []
const consoleErrors = []
let requestSequence = 0
let nextId = 0
let socket

const command = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++nextId
  pending.set(id, { resolve, reject })
  socket.send(JSON.stringify({ id, method, params }))
})

const connect = async () => {
  const tabs = await fetch(`http://127.0.0.1:${port}/json`).then(response => response.json())
  socket = new WebSocket(tabs.find(tab => tab.type === 'page').webSocketDebuggerUrl)
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true })
    socket.addEventListener('error', reject, { once: true })
  })
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(String(data))
    if (message.id) {
      const callback = pending.get(message.id)
      pending.delete(message.id)
      if (message.error) callback?.reject(new Error(message.error.message))
      else callback?.resolve(message.result)
      return
    }
    const params = message.params || {}
    if (message.method === 'Network.requestWillBeSent') {
      requests.set(params.requestId, {
        url: params.request.url,
        started: params.timestamp,
        sequence: ++requestSequence,
      })
    } else if (message.method === 'Network.responseReceived') {
      const item = requests.get(params.requestId) || {}
      Object.assign(item, {
        requestId: params.requestId,
        url: params.response.url,
        status: params.response.status,
        mimeType: params.response.mimeType,
        responseHeaders: params.response.headers,
        serverTiming: params.response.timing,
      })
      requests.set(params.requestId, item)
    } else if (message.method === 'Network.loadingFinished') {
      const item = requests.get(params.requestId)
      if (item) network.push({ ...item, finished: params.timestamp, durationMs: Math.round((params.timestamp - item.started) * 1000), responseBytes: params.encodedDataLength })
    } else if (message.method === 'Runtime.consoleAPICalled' && params.type === 'error') {
      consoleErrors.push(params.args.map(argument => argument.value ?? argument.description ?? argument.type).join(' '))
    } else if (message.method === 'Runtime.exceptionThrown') {
      consoleErrors.push(params.exceptionDetails?.exception?.description || params.exceptionDetails?.text || 'Runtime exception')
    }
  })
}

const evaluate = async (expression) => {
  const result = await command('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true })
  if (result.exceptionDetails) throw new Error(result.exceptionDetails.exception?.description || result.exceptionDetails.text)
  return result.result.value
}

const waitFor = async (expression, label, timeout = 60_000) => {
  const started = Date.now()
  while (Date.now() - started < timeout) {
    if (await evaluate(expression)) return
    await delay(200)
  }
  throw new Error(`Timed out waiting for ${label}`)
}

const navigate = async (url) => {
  await command('Page.navigate', { url })
  await waitFor('document.readyState === "complete"', url)
}

const click = async (selector) => {
  const result = await evaluate(`(() => { const element=document.querySelector(${JSON.stringify(selector)}); if(!element)return false; element.click(); return true })()`)
  if (!result) throw new Error(`Missing click target: ${selector}`)
}

const setInput = async (selector, value) => {
  const result = await evaluate(`(() => { const input=document.querySelector(${JSON.stringify(selector)}); if(!input)return false; const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set; setter.call(input,${JSON.stringify(value)}); input.dispatchEvent(new Event('input',{bubbles:true})); input.dispatchEvent(new Event('change',{bubbles:true})); return true })()`)
  if (!result) throw new Error(`Missing input: ${selector}`)
}

const parseWms = (item) => {
  if (!/\/business\/paddy-condition\/wms\?/i.test(item.url || '')) return null
  const url = new URL(item.url)
  const requestType = url.searchParams.get('REQUEST') || url.searchParams.get('request')
  if (!/^GetMap$/i.test(requestType || '')) return null
  return {
    layerName: url.searchParams.get('LAYERS') || url.searchParams.get('layers') || url.searchParams.get('LAYER') || url.searchParams.get('layer'),
    requestType,
    urlPattern: `${url.origin}${url.pathname}`,
    width: Number(url.searchParams.get('WIDTH') || url.searchParams.get('width')),
    height: Number(url.searchParams.get('HEIGHT') || url.searchParams.get('height')),
    bbox: url.searchParams.get('BBOX') || url.searchParams.get('bbox'),
    format: url.searchParams.get('FORMAT') || url.searchParams.get('format'),
    style: url.searchParams.get('STYLES') || url.searchParams.get('styles') || url.searchParams.get('STYLE') || url.searchParams.get('style'),
    durationMs: item.durationMs,
    responseBytes: item.responseBytes,
    status: item.status,
    cacheHeaders: {
      cacheControl: item.responseHeaders?.['cache-control'],
      etag: item.responseHeaders?.etag,
      lastModified: item.responseHeaders?.['last-modified'],
      age: item.responseHeaders?.age,
    },
    serverTime: item.responseHeaders?.['server-timing'] || null,
  }
}

await connect()
await Promise.all([
  command('Page.enable'),
  command('Runtime.enable'),
  command('Network.enable'),
  command('Log.enable'),
])
try {
  await navigate(`${frontendUrl}/login`)
  await waitFor(`document.body.innerText.includes('立即登录')`, 'login landing')
  await click('.login-entry-btn')
  await waitFor(`document.querySelectorAll('input').length >= 2`, 'login form')
  await setInput('input[type="text"],input:not([type])', 'smartRiceAdminLocalQa')
  await setInput('input[type="password"]', password)
  password = ''
  await click('.btn-submit')
  await waitFor(`location.pathname === '/screen/digital-paddy'`, 'authenticated route')
  await navigate(`${frontendUrl}/screen/full-area-paddy-condition`)
  await waitFor(`document.querySelector('[data-testid="paddy-year-2026"]')`, 'paddy catalog')

  const controlled = await evaluate(`(async () => {
    const token=localStorage.getItem('Admin-Token')||'';
    const farm=localStorage.getItem('SmartRice-ActiveFarmId')||'';
    const headers={Authorization:'Bearer '+token,satoken:token,...(farm?{'X-Farm-Id':farm}:{})};
    const timed=async(url,options={})=>{const start=performance.now();const response=await fetch(url,{...options,headers:{...headers,...(options.headers||{})},cache:'reload'});const body=await response.arrayBuffer();return {url,status:response.status,durationMs:Math.round((performance.now()-start)*10)/10,responseBytes:body.byteLength,cacheHeaders:{cacheControl:response.headers.get('cache-control'),etag:response.headers.get('etag'),lastModified:response.headers.get('last-modified'),age:response.headers.get('age')},serverTime:response.headers.get('server-timing')}};
    const getCatalog=async(year)=>{const response=await fetch('/api/business/paddy-condition/catalog?year='+year,{headers});const json=await response.json();return json.data||json};
    const catalogs={};for(const year of [2024,2025,2026])catalogs[year]=await getCatalog(year);
    const jpg={};for(const year of [2024,2025]){const source=catalogs[year].products[0].preview.url;jpg[year]=[await timed(source),await timed(source)];}
    const wms=[];for(const product of catalogs[2026].products){const bbox=String(product.wms.bbox).replace(/^\\[|\\]$/g,'');const params=new URLSearchParams({SERVICE:'WMS',REQUEST:'GetMap',VERSION:'1.1.1',FORMAT:'image/png',TRANSPARENT:'true',SRS:'EPSG:4326',WIDTH:'512',HEIGHT:'512',LAYERS:product.wms.workspace+':'+product.wms.layerName,STYLES:product.wms.styleName||'',BBOX:bbox});const url='/api/business/paddy-condition/wms?'+params;const attempts=[];for(let index=0;index<3;index++)attempts.push(await timed(url));wms.push({semanticKey:product.semanticKey,layerName:product.wms.layerName,bbox,attempts});}
    return {jpg,wms};
  })()`)

  await click('[data-testid="paddy-year-2025"]')
  await waitFor(`document.querySelectorAll('.indicator-item').length > 0`, '2025 products')
  await delay(500)
  network.length = 0
  const captureAfterSequence = requestSequence

  await click('[data-testid="paddy-year-2026"]')
  await waitFor(`document.querySelectorAll('.indicator-item').length === 6`, '2026 products')
  for (const selector of await evaluate(`[...document.querySelectorAll('.indicator-item')].map(item=>'[data-semantic-key="'+item.dataset.semanticKey+'"]')`)) {
    await click(selector)
    await delay(3500)
  }
  await delay(1500)

  const wmsRequests = network
    .filter(item => item.sequence > captureAfterSequence)
    .map(parseWms)
    .filter(Boolean)
  const requestKey = request => JSON.stringify([request.layerName, request.bbox, request.width, request.height, request.style])
  const catalogBboxByLayer = new Map(controlled.wms.map(item => [item.layerName, String(item.bbox).split(',').map(Number)]))
  const isOutsideCatalogBbox = request => {
    const layerName = String(request.layerName || '').split(':').at(-1)
    const expected = catalogBboxByLayer.get(layerName)
    const actual = String(request.bbox || '').split(',').map(Number)
    if (!expected || expected.length !== 4 || actual.length !== 4 || actual.some(value => !Number.isFinite(value))) return true
    const epsilon = 1e-8
    return actual[0] < expected[0] - epsilon
      || actual[1] < expected[1] - epsilon
      || actual[2] > expected[2] + epsilon
      || actual[3] > expected[3] + epsilon
  }
  const counts = new Map()
  for (const request of wmsRequests) counts.set(requestKey(request), (counts.get(requestKey(request)) || 0) + 1)
  const result = {
    generatedAt: new Date().toISOString(),
    frontendUrl,
    controlled,
    browser: {
      wmsRequests,
      duplicateRequestCount: [...counts.values()].reduce((total, count) => total + Math.max(0, count - 1), 0),
      outsideCatalogBboxCount: wmsRequests.filter(isOutsideCatalogBbox).length,
      consoleErrors,
    },
  }
  fs.mkdirSync(outputDirectory, { recursive: true })
  fs.writeFileSync(path.join(outputDirectory, 'PADDY_RUNTIME_PROFILE.json'), JSON.stringify(result, null, 2) + '\n')
  process.stdout.write(JSON.stringify({ output: path.join(outputDirectory, 'PADDY_RUNTIME_PROFILE.json'), wmsRequests: wmsRequests.length, duplicates: result.browser.duplicateRequestCount, outsideCatalogBbox: result.browser.outsideCatalogBboxCount, consoleErrors: consoleErrors.length }) + '\n')
} finally {
  password = ''
  socket?.close()
}
