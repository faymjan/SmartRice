// Real, isolated Chrome acceptance. No mocked responses, auth bypass, or generated images.
import fs from 'node:fs'
import path from 'node:path'
const out = process.env.SMART_RICE_E2E_OUTPUT_DIR
const root = process.env.SMART_RICE_PROJECT_ROOT
const port = Number(process.env.SMART_RICE_CDP_PORT)
let password = process.env.SMART_RICE_E2E_PASSWORD
delete process.env.SMART_RICE_E2E_PASSWORD
const expectFailure = process.env.SMART_RICE_JPG_EXPECT_FAILURE === 'True'
const base = 'http://127.0.0.1:16539'
if (!out || !root || !port || !password) throw Error('Missing controlled QA configuration')
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'deploy/paddy/preview-manifest.json'), 'utf8'))
const anonymousAssetUrl = `${base}/paddy-assets/smart-rice-images/${manifest.assets[0].displayObjectKey}`
const tabs = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
const tab = tabs.find(t => t.type === 'page' && t.url === 'about:blank')
if (!tab) throw Error('Expected dedicated blank QA tab')
const socket = new WebSocket(tab.webSocketDebuggerUrl)
await new Promise((resolve, reject) => { socket.addEventListener('open', resolve); socket.addEventListener('error', reject) })
let sequence = 0
const pending = new Map(), requests = new Map()
let phase = 'anonymous'
let nextPageLoad = null
const evidence = { cases: [], network: [], failures: [], refresh: false }
const headerNames = headers => Object.keys(headers || {}).map(name => name.toLowerCase()).sort()
socket.addEventListener('message', ({ data }) => {
  const message = JSON.parse(String(data))
  if (message.id) {
    const callback = pending.get(message.id); pending.delete(message.id)
    if (callback) message.error ? callback.reject(Error(message.error.message)) : callback.resolve(message.result)
  } else if (message.method === 'Page.loadEventFired' && nextPageLoad) {
    const resolve = nextPageLoad
    nextPageLoad = null
    resolve()
  } else if (message.method === 'Network.requestWillBeSent') {
    const p = message.params
    if (p.request.url.includes('/paddy-assets/') || p.request.url.includes('/business/paddy-condition/')) {
      requests.set(p.requestId, {
        url: p.request.url, phase, method: p.request.method, resourceType: p.type,
        initiatorType: p.initiator?.type || null,
        requestHeaderNames: headerNames(p.request.headers),
        cookiePresent: headerNames(p.request.headers).includes('cookie')
      })
    }
  } else if (message.method === 'Network.requestWillBeSentExtraInfo' && requests.has(message.params.requestId)) {
    const record = requests.get(message.params.requestId)
    record.requestHeaderNames = [...new Set([...record.requestHeaderNames, ...headerNames(message.params.headers)])].sort()
    record.cookiePresent = record.requestHeaderNames.includes('cookie')
  } else if (message.method === 'Network.responseReceived') {
    const record = requests.get(message.params.requestId)
    if (record) Object.assign(record, {
      status: message.params.response.status,
      mimeType: message.params.response.mimeType,
      fromDiskCache: message.params.response.fromDiskCache
    })
  } else if (message.method === 'Network.loadingFailed') {
    const record = requests.get(message.params.requestId)
    if (record?.url.includes('/paddy-assets/')) evidence.failures.push({ url: record.url, phase: record.phase, error: message.params.errorText })
  }
})
const command = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++sequence; pending.set(id, { resolve, reject }); socket.send(JSON.stringify({ id, method, params }))
})
const evaluate = async expression => {
  const r = await command('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true, userGesture: true })
  if (r.exceptionDetails) throw Error('QA page evaluation failed') // Never print evaluated credential expressions.
  return r.result.value
}
const delay = ms => new Promise(resolve => setTimeout(resolve, ms))
const wait = async (expression, label, timeout = 45000) => {
  const deadline = Date.now() + timeout
  while (Date.now() < deadline) { if (await evaluate(expression)) return; await delay(200) }
  throw Error(`Timed out: ${label}`)
}
const waitRequest = async (predicate, label, timeout = 15000) => {
  const deadline = Date.now() + timeout
  while (Date.now() < deadline) {
    const record = [...requests.values()].find(predicate)
    if (record?.status) return record
    await delay(100)
  }
  throw Error(`Timed out: ${label}`)
}
const click = selector => evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`)
const ensurePaddyPanel = async label => {
  await wait(`!!document.querySelector('[data-testid="full-area-paddy-header-trigger"]')`, `${label} control`)
  const alreadyOpen = await evaluate(`!!document.querySelector('[data-testid="paddy-year-2024"]')`)
  if (!alreadyOpen) await click('[data-testid="full-area-paddy-header-trigger"]')
  await wait(`!!document.querySelector('[data-testid="paddy-year-2024"]')`, `${label} panel`)
}
const screenshot = async name => {
  await evaluate(`document.querySelector('[data-testid="paddy-thematic-preview"]')?.scrollIntoView({block:'center'})`)
  const r = await command('Page.captureScreenshot', { format: 'png' })
  fs.writeFileSync(path.join(out, name), Buffer.from(r.data, 'base64'))
}
await command('Page.enable'); await command('Runtime.enable'); await command('Network.enable')
try {
  await command('Page.navigate', { url: anonymousAssetUrl })
  const anonymous = await waitRequest(r => r.phase === 'anonymous' && r.url === anonymousAssetUrl, 'anonymous denial')
  if (anonymous.status !== 401 && anonymous.status !== 403) throw Error('Anonymous asset access was not denied')
  await command('Page.navigate', { url: `${base}/login` })
  await wait(`!!document.querySelector('.login-entry-btn')`, 'login landing')
  await click('.login-entry-btn')
  await wait(`!!document.querySelector('input[type="password"]')`, 'login form')
  await evaluate(`(()=>{for(const [selector,value] of ${JSON.stringify([
    ['input[type="text"],input:not([type])', 'smartRiceAdminLocalQa'], ['input[type="password"]', password]
  ])}){const e=document.querySelector(selector);Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(e,value);e.dispatchEvent(new Event('input',{bubbles:true}))}})()`)
  password = ''
  await click('.btn-submit')
  await wait(`location.pathname==='/screen/digital-paddy'`, 'normal login redirect')
  phase = 'authenticated'
  await ensurePaddyPanel('Paddy')
  for (const year of [2024, 2025, 2026]) {
    for (const key of ['yield', year === 2024 ? 'grainQuality' : 'grainProteinContent']) {
      await click(`[data-testid="paddy-year-${year}"]`)
      await wait(`!!document.querySelector('[data-semantic-key="${key}"]') && !document.querySelector('.catalog-refresh-state')`, `${year} ${key} catalog`)
      await click(`[data-semantic-key="${key}"]`)
      const catalog = await evaluate(`(async()=>{const api=await import('/src/api/paddy-condition.ts');return (await api.getPaddyConditionCatalog(${year})).data})()`)
      const product = catalog.products.find(p => p.semanticKey === key)
      const asset = product.preview
      if (expectFailure) {
        await wait(`document.querySelector('.thematic-thumbnail__state--error')?.textContent.includes('加载失败')`, 'original JPG failure')
        await screenshot('before-jpg-failure.png')
        evidence.expectedFailure = true
        break
      }
      const expectedAlt = `${year} 年${product.displayLabel}专题图`
      await wait(`document.querySelector('[data-testid="paddy-preview-safe-crop"]')?.getAttribute('aria-label') === ${JSON.stringify(expectedAlt)} && document.querySelector('[data-testid="paddy-preview-safe-crop"] image')?.getAttribute('href')?.startsWith('blob:') && !document.querySelector('.thematic-thumbnail__state--error')`, `${year} ${key} decoded image`)
      const loaded = await evaluate(`(async()=>{const e=document.querySelector('[data-testid="paddy-preview-safe-crop"] image');const img=new Image();img.src=e.getAttribute('href');await img.decode();const bytes=await (await fetch(img.src)).arrayBuffer();const hash=[...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))].map(x=>x.toString(16).padStart(2,'0')).join('');return {width:img.naturalWidth,height:img.naturalHeight,hash}})()`)
      if (loaded.width !== asset.width || loaded.height !== asset.height || loaded.hash !== asset.displayChecksumSha256) throw Error('Decoded preview identity mismatch')
      evidence.cases.push({ year, key, ...loaded, url: asset.displayPreviewUrl })
      await screenshot(`${year}-${key}.png`)
    }
    if (expectFailure) break
  }
  if (!expectFailure) {
    const pageLoaded = new Promise((resolve, reject) => {
      nextPageLoad = resolve
      globalThis.setTimeout(() => {
        if (nextPageLoad === resolve) nextPageLoad = null
        reject(Error('Timed out: page reload'))
      }, 45000)
    })
    await command('Page.reload', { ignoreCache: true })
    await pageLoaded
    await ensurePaddyPanel('Paddy after refresh')
    await wait(`document.querySelector('[data-testid="paddy-preview-safe-crop"] image')?.getAttribute('href')?.startsWith('blob:') && !document.querySelector('.thematic-thumbnail__state--error')`, 'refresh persistence')
    evidence.refresh = true
    await screenshot('after-refresh.png')
    const authenticatedAssets = [...requests.values()].filter(r => r.phase === 'authenticated' && r.url.includes('/paddy-assets/') && r.status)
    if (authenticatedAssets.length < 6 || authenticatedAssets.some(r => r.status !== 200 || r.mimeType !== 'image/jpeg')) throw Error('Authenticated JPG HTTP contract failed')
    if (authenticatedAssets.some(r => !r.requestHeaderNames.includes('authorization') || !r.requestHeaderNames.includes('satoken'))) throw Error('Application auth client headers missing on JPG request')
    if (authenticatedAssets.some(r => !['XHR', 'Fetch'].includes(r.resourceType))) throw Error('JPG request bypassed the application HTTP client')
    const unexpectedFailures = evidence.failures.filter(r => r.phase === 'authenticated' && r.error !== 'net::ERR_ABORTED')
    if (unexpectedFailures.length) throw Error('JPG Network failures')
    evidence.cancelledRequests = evidence.failures.filter(r => r.error === 'net::ERR_ABORTED').length

    await evaluate(`(async()=>{const api=await import('/src/api/auth/index.ts');await api.postUserLogout()})()`)
    phase = 'loggedOut'
    await command('Page.navigate', { url: anonymousAssetUrl })
    const loggedOut = await waitRequest(r => r.phase === 'loggedOut' && r.url === anonymousAssetUrl, 'logged-out denial')
    if (loggedOut.status !== 401 && loggedOut.status !== 403) throw Error('Logged-out asset access was not denied')
  }
  evidence.network = [...requests.values()].filter(record => record.status).map(record => ({
    ...record,
    requestHeaderNames: record.requestHeaderNames.filter(name => !name.startsWith('sec-ch-'))
  }))
  const successfulApis = evidence.network.filter(r => r.phase === 'authenticated' && r.status === 200 && r.url.includes('/business/paddy-condition/'))
  const api = successfulApis.find(r => r.cookiePresent) || successfulApis[0]
  const asset = evidence.network.find(r => r.phase === 'authenticated' && r.status === 200 && r.url.includes('/paddy-assets/'))
  evidence.authComparison = {
    successApiAuthHeaderNames: api?.requestHeaderNames.filter(name => name === 'authorization' || name === 'satoken') || [],
    paddyAssetAuthHeaderNames: asset?.requestHeaderNames.filter(name => name === 'authorization' || name === 'satoken') || [],
    authHeaderMissingOnImgRequest: asset?.resourceType === 'Image' && !asset.requestHeaderNames.includes('authorization'),
    cookiePresentOnApi: Boolean(api?.cookiePresent),
    cookiePresentOnAsset: Boolean(asset?.cookiePresent),
    assetResourceType: asset?.resourceType || null,
    assetInitiatorType: asset?.initiatorType || null
  }
  evidence.result = 'PASS'
} catch (error) {
  evidence.result = 'FAIL'; evidence.error = error.message
  await screenshot('failure.png').catch(() => {})
  process.exitCode = 1
} finally {
  if (evidence.network.length === 0) evidence.network = [...requests.values()].filter(record => record.status).map(record => ({ ...record, requestHeaderNames: record.requestHeaderNames.filter(name => !name.startsWith('sec-ch-')) }))
  fs.writeFileSync(path.join(out, 'result.json'), JSON.stringify(evidence, null, 2))
  if (phase === 'authenticated') await evaluate(`(async()=>{const api=await import('/src/api/auth/index.ts');await api.postUserLogout()})()`).catch(() => {})
  socket.close()
  console.log(JSON.stringify({ result: evidence.result, cases: evidence.cases.length, authenticatedAssets: evidence.network.filter(r => r.phase === 'authenticated' && r.url.includes('/paddy-assets/')).length, expectedFailure: evidence.expectedFailure || false, error: evidence.error }))
}
