import fs from 'node:fs'
import path from 'node:path'
import { isDeepStrictEqual } from 'node:util'

const outDir = process.env.SMART_RICE_E2E_OUTPUT_DIR
const port = Number(process.env.SMART_RICE_CDP_PORT)
let password = process.env.SMART_RICE_E2E_PASSWORD
process.env.SMART_RICE_E2E_PASSWORD = ''
if (!outDir || !port || !password) throw new Error('Visual QA runtime configuration is incomplete')

const baseUrl = 'http://127.0.0.1:16540'
const assets = JSON.parse(fs.readFileSync(new URL('../../deploy/paddy/manifest.json', import.meta.url),'utf8')).assets
const soilPlan = JSON.parse(fs.readFileSync(path.join(outDir, '..', 'soil-primary-apply-v1', 'assignment-plan.json'), 'utf8'))
const soilAssignments = new Map(soilPlan.assignments.map(a => [String(a.fieldId), a]))
const consoleErrors = []
const exceptionErrors = []
const fieldsOnly = process.env.SMART_RICE_QA_SCOPE === 'fields'
const screenshotsOnly = process.env.SMART_RICE_QA_SCOPE === 'screenshots'
const resumeChecks = process.env.SMART_RICE_QA_SCOPE === 'resume'
const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
let socket
let nextId = 0
const pending = new Map()
const events = new Map()
const responses = []
const requestUrls = new Map()
const loadingFailures = []

const connect = async (url) => {
  socket = new WebSocket(url)
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true })
    socket.addEventListener('error', reject, { once: true })
  })
  socket.addEventListener('message', ({ data }) => {
    const message = JSON.parse(String(data))
    if (message.id) {
      const callback = pending.get(message.id)
      pending.delete(message.id)
      if (!callback) return
      if (message.error) callback.reject(new Error(message.error.message))
      else callback.resolve(message.result)
      return
    }
    if (message.method === 'Runtime.exceptionThrown') exceptionErrors.push(message.params.exceptionDetails)
    if (message.method === 'Runtime.consoleAPICalled' && message.params.type === 'error') consoleErrors.push(message.params.args.map(arg=>arg.value ?? arg.description ?? arg.type).join(' '))
    if (message.method === 'Log.entryAdded' && message.params.entry.level === 'error') consoleErrors.push(message.params.entry.text)
    if (message.method === 'Network.responseReceived') {
      responses.push({
        url: message.params.response.url,
        status: message.params.response.status,
        mimeType: message.params.response.mimeType,
        type: message.params.type
      })
    }
    if (message.method === 'Network.requestWillBeSent') requestUrls.set(message.params.requestId,message.params.request.url)
    if (message.method === 'Network.loadingFailed') loadingFailures.push({...message.params,url:requestUrls.get(message.params.requestId)})
    const listeners = events.get(message.method) || []
    events.delete(message.method)
    listeners.forEach((resolve) => resolve(message.params))
  })
}

const command = (method, params = {}) => new Promise((resolve, reject) => {
  const id = ++nextId
  pending.set(id, { resolve, reject })
  socket.send(JSON.stringify({ id, method, params }))
})
const waitEvent = (method, timeoutMs = 20000) => Promise.race([
  new Promise((resolve) => events.set(method, [...(events.get(method) || []), resolve])),
  delay(timeoutMs).then(() => { throw new Error(`Timed out waiting for ${method}`) })
])
const navigate = async (url) => {
  const loaded = waitEvent('Page.loadEventFired')
  await command('Page.navigate', { url })
  await loaded
}
const evaluate = async (expression, awaitPromise = true) => {
  const result = await command('Runtime.evaluate', {
    expression,
    awaitPromise,
    returnByValue: true,
    userGesture: true
  })
  if (result.exceptionDetails) throw new Error((result.exceptionDetails.exception?.description || result.exceptionDetails.text || 'Browser evaluation failed').slice(0,1200))
  return result.result.value
}
const waitFor = async (expression, label, timeoutMs = 30000) => {
  const started = Date.now()
  while (Date.now() - started < timeoutMs) {
    if (await evaluate(expression)) return
    await delay(150)
  }
  throw new Error(`Timed out waiting for ${label}`)
}
const setViewport = async (width, height, mobile = false) => {
  await command('Emulation.setDeviceMetricsOverride', {
    width,
    height,
    deviceScaleFactor: 1,
    mobile,
    screenWidth: width,
    screenHeight: height
  })
  await delay(500)
}
const screenshot = async (name) => {
  if (!name.startsWith('failure') && !name.includes('logout') && !name.includes('planting-plan')) await waitForMap()
  const { data } = await command('Page.captureScreenshot', {
    format: 'png',
    fromSurface: true,
    captureBeyondViewport: false
  })
  fs.writeFileSync(path.join(outDir, name), Buffer.from(data, 'base64'))
}
const clickSelector = async (selector) => {
  const clicked = await evaluate(`(() => { const e=document.querySelector(${JSON.stringify(selector)}); if(!e)return false; e.click(); return true })()`)
  if (!clicked) throw new Error(`Missing click target ${selector}`)
}
const clickText = async (text) => {
  const clicked = await evaluate(`(() => { const e=[...document.querySelectorAll('button,[role="tab"]')].find((n)=>(n.textContent||'').trim()===${JSON.stringify(text)}&&n.getBoundingClientRect().width>0&&n.getBoundingClientRect().height>0); if(!e)return false; e.click(); return true })()`)
  if (!clicked) throw new Error(`Missing visible text target ${text}`)
}
const setInput = async (selector, value) => {
  const ok = await evaluate(`(() => { const input=document.querySelector(${JSON.stringify(selector)}); if(!input)return false; const setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set; setter.call(input,${JSON.stringify(value)}); input.dispatchEvent(new Event('input',{bubbles:true})); input.dispatchEvent(new Event('change',{bubbles:true})); return true })()`)
  if (!ok) throw new Error(`Missing input ${selector}`)
}
const pressEscape = async () => {
  await command('Input.dispatchKeyEvent', { type: 'keyDown', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
  await command('Input.dispatchKeyEvent', { type: 'keyUp', key: 'Escape', code: 'Escape', windowsVirtualKeyCode: 27 })
}
const mouseClick = async (x, y) => {
  await command('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y })
  await command('Input.dispatchMouseEvent', { type: 'mousePressed', x, y, button: 'left', clickCount: 1 })
  await command('Input.dispatchMouseEvent', { type: 'mouseReleased', x, y, button: 'left', clickCount: 1 })
}
const findAndClickField = async () => {
  const candidates = []
  for (let y = 210; y <= 780; y += 30) {
    for (let x = 440; x <= 1080; x += 30) candidates.push({ x, y })
  }
  for (const point of candidates) {
    await mouseClick(point.x, point.y)
    await delay(45)
    if (await evaluate(`Boolean(document.querySelector('[data-testid="soil-field-map-popup"]'))`)) return point
  }
  return null
}

const collectState = async () => evaluate(`(() => {
  const rect=(e)=>e?{x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,width:e.getBoundingClientRect().width,height:e.getBoundingClientRect().height,right:e.getBoundingClientRect().right,bottom:e.getBoundingClientRect().bottom}:null;
  const panel=document.querySelector('[data-testid="paddy-year-catalog"]');
  const panelRect=rect(panel); const panelStyle=panel?getComputedStyle(panel):null;
  const main=document.querySelector('.app-main'); const trigger=document.querySelector('[data-testid="full-area-paddy-header-trigger"]');
  const leftWing=document.querySelector('[data-testid="header-left-wing"]'); const rightNav=document.querySelector('[data-testid="header-right-nav-zone"]');
  const title=document.querySelector('[data-testid="header-center-title-zone"]'); const titleRect=rect(title);
  const bodyText=document.body.innerText; const items=[...document.querySelectorAll('.indicator-item')];
  const legends=[...document.querySelectorAll('[data-testid="paddy-legend"]')];
  const classes=[...document.querySelectorAll('[data-testid="paddy-legend-class"]')];
  const legacyCount=document.querySelectorAll('.legend-collapsible,.legend-panel-wrap,.legend-select,.legend-indicator-select-popper').length;
  const topicInfoCount=document.querySelectorAll('.product-detail,[data-testid="paddy-product-detail"]').length;
  const legendText=legends.map(e=>e.innerText).join(' ');
  const popup=document.querySelector('[data-testid="soil-field-map-popup"]'); const popupRect=rect(popup);
  return {
    route:location.pathname,
    viewport:{width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth},
    panelVisible:Boolean(panel), panelRect, mainRect:rect(main),
    panelWidth:panelRect?.width||0, panelClientHeight:panel?.clientHeight||0, panelScrollHeight:panel?.scrollHeight||0,
    panelScrollTop:panel?.scrollTop||0, panelMaxHeight:panelStyle?.maxHeight||null,
    panelOverflowX:panelStyle?.overflowX||null, panelOverflowY:panelStyle?.overflowY||null,
    panelBackdropFilter:panelStyle?.backdropFilter||null, panelBoxShadow:panelStyle?.boxShadow||null,
    panelLeftGap:panelRect?.x??null, panelTopGap:panelRect&&main?panelRect.y-rect(main).y:null,
    panelBlocksMapCenter:panelRect?panelRect.right>=innerWidth/2:false,
    triggerCount:document.querySelectorAll('[data-testid="full-area-paddy-header-trigger"]').length,
    triggerExpanded:trigger?.getAttribute('aria-expanded')||null,
    triggerInLeftWing:Boolean(trigger&&leftWing?.contains(trigger)), triggerInRightNav:Boolean(trigger&&rightNav?.contains(trigger)),
    titleCenterDelta:titleRect?Math.abs((titleRect.x+titleRect.width/2)-(innerWidth/2)):null,
    selectedYear:document.querySelector('[role="tab"][aria-selected="true"]')?.textContent?.trim()||'',
    productCount:items.length, semanticKeys:items.map((e)=>e.getAttribute('data-semantic-key')),
    metadataPending:Boolean(document.querySelector('[data-testid="paddy-2026-metadata-pending"]')),
    legendCount:legends.length, legendRect:rect(legends[0]),
    brokenLegendCount:[...document.querySelectorAll('[data-testid="paddy-legend"] img')].filter(img=>img.complete&&!img.naturalWidth).length,
    legendReady:legends.length===1&&classes.length===4,
    legacyCount, topicInfoCount,
    legendProduct:legends[0]?.getAttribute('data-product')||'',
    legendTitle:document.querySelector('[data-testid="paddy-legend-title"]')?.textContent,
    legendUnit:document.querySelector('[data-testid="paddy-legend-unit"]')?.textContent,
    legendClasses:classes.map(e=>({label:e.querySelector('.legend-range').textContent.trim(),color:e.querySelector('.legend-swatch').dataset.color,rect:rect(e.querySelector('.legend-swatch')),borderRadius:getComputedStyle(e.querySelector('.legend-swatch')).borderRadius})),
    legendLongDecimalCount:(legendText.match(/\\d+\\.\\d{2,}/g)||[]).length,
    legendTrailingZeroCount:(legendText.match(/\\d+\\.0(?:\\D|$)/g)||[]).length,
    legendNodataCount:(legendText.match(/nodata|no data|无数据|空值|透明区|背景值/gi)||[]).length,
    separateLegendToggleCount:legends.reduce((n,e)=>n+e.querySelectorAll('button,select,.el-select').length,0),
    farmChangjiangVisible:bodyText.includes('长江农场'), farmGuangmingVisible:bodyText.includes('光明农场'),
    districtChongmingVisible:bodyText.includes('崇明区'), districtGuangmingVisible:bodyText.includes('光明区'),
    popupVisible:Boolean(popup&&popupRect?.width>0&&popupRect?.height>0), popupRect,
    popupText:popup?.innerText||'', popupFieldId:popup?.getAttribute('data-field-id')||'',
    popupDisplayNumber:document.querySelector('[data-testid="field-display-number"]')?.textContent?.replace('田块 ','').trim(),
    popupPrimarySampleId:document.querySelector('[data-testid="primary-soil-provenance"]')?.getAttribute('data-sample-id'),
    popupAssignmentType:document.querySelector('[data-testid="primary-soil-provenance"]')?.getAttribute('data-assignment-type')
  }
})()`)

const assert = (condition, message) => { if (!condition) throw new Error(message) }
const inViewport = (r, width, height) => r && r.x >= -0.5 && r.y >= -0.5 && r.right <= width + 0.5 && r.bottom <= height + 0.5
const assertLegendFits = (state) => {
  assert(state.panelScrollTop === 0, 'Legend requires scrolling from initial panel position')
  assert(inViewport(state.legendRect, state.viewport.width, state.viewport.height), 'Legend is not fully visible in viewport')
  assert(state.legendRect.bottom <= state.panelRect.bottom + 0.5, 'Legend is clipped by dock panel')
  assert(state.legendClasses.every(c => c.rect.width >= 48 && c.rect.height >= 22), 'V4 legend swatches were not enlarged')
}
const assertDesktopOpen = (state, width, height) => {
  assert(state.panelVisible, `${width}: panel is not visible`)
  assert(state.panelLeftGap >= 8 && state.panelLeftGap <= 20, `${width}: panel left breathing space is outside 8-20px`)
  assert(state.panelTopGap >= 8 && state.panelTopGap <= 20, `${width}: panel top breathing space is outside 8-20px`)
  assert(state.panelWidth >= 360 && state.panelWidth <= 420, `${width}: panel width is outside 360-420px`)
  assert(state.panelOverflowY === 'auto', `${width}: panel vertical overflow is not auto`)
  assert(state.panelOverflowX === 'hidden', `${width}: panel horizontal overflow is not hidden`)
  assert(inViewport(state.panelRect, width, height), `${width}: panel escapes the viewport`)
  assert(state.panelRect.height < state.mainRect.height - 12, `${width}: panel is stretched to full map height`)
  assert(!state.panelBlocksMapCenter, `${width}: panel blocks the map center`)
  assert(state.titleCenterDelta <= 1, `${width}: Header title lost true center`)
  assert(state.triggerInLeftWing && !state.triggerInRightNav, `${width}: Header trigger ownership regressed`)
  assert(state.panelBackdropFilter !== 'none' && state.panelBoxShadow !== 'none', `${width}: restrained glass/glow styling is absent`)
  assertLegendFits(state)
}
const waitFor2024Legend = async () => {
  await clickText('2024')
  await waitFor(`document.querySelectorAll('.indicator-item').length===6`, '2024 product catalog')
  await waitFor(`document.querySelectorAll('[data-testid="paddy-legend-class"]').length===4`, '2024 legend image', 45000)
}
const checkYear = async (year, expectedCount) => {
  await clickText(String(year))
  await waitFor(`document.querySelectorAll('.indicator-item').length===${expectedCount}`, `${year} product catalog`)
  await waitFor(`document.querySelectorAll('[data-testid="paddy-legend-class"]').length===4`, `${year} legend image`, 45000)
  if(screenshotsOnly) await waitForMap()
  return collectState()
}
const waitForMap = async()=>{
  await delay(1800)
  await waitFor(`(async()=>{const v=(await import('/src/hooks/useScreenCesiumViewer.ts')).useScreenCesiumViewer().getScreenViewer();return v&&v.scene.globe.tilesLoaded})()`, 'finished map tiles',60000)
  await delay(600)
}

const created = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: 'PUT' })).json()
await connect(created.webSocketDebuggerUrl)
await command('Page.enable')
await command('Runtime.enable')
await command('Network.enable')
await command('Log.enable')
await command('Storage.clearDataForOrigin', { origin: baseUrl, storageTypes: 'all' })

const result = resumeChecks ? JSON.parse(fs.readFileSync(path.join(outDir,'VISUAL_QA_RESULT.json'),'utf8')) : { login: false, desktop: {}, mobile: {}, regression: {}, legend: {}, errors: {} }
const completedFieldClicks = resumeChecks ? result.fields.results : []
if(resumeChecks){assert(completedFieldClicks.length===115,'Cannot resume without the completed 115 field clicks');fs.copyFileSync(path.join(outDir,'VISUAL_QA_RESULT.json'),path.join(outDir,'FIELD_CLICK_BASELINE.json'));}
try {
  await setViewport(1440, 900)
  if(screenshotsOnly) await command('Emulation.setEmulatedMedia', { features: [{ name:'prefers-reduced-motion', value:'reduce' }] })
  await navigate(`${baseUrl}/login`)
  await waitFor(`document.body.innerText.includes('立即登录')`, 'login landing')
  await clickSelector('.login-entry-btn')
  await waitFor(`document.querySelectorAll('input').length>=2`, 'login form')
  await setInput('input[type="text"], input:not([type])', 'smartRiceAdminLocalQa')
  await setInput('input[type="password"]', password)
  password = ''
  await clickSelector('.btn-submit')
  await waitFor(`location.pathname==='/screen/digital-paddy'`, 'login redirect')
  await waitFor(`document.body.innerText.includes('长江农场')`, 'farm display copy')
  result.login = true

  if(process.env.SMART_RICE_QA_SCOPE==='ownership') {
    await waitFor(`['COMPLETE','REDUCED'].includes(document.querySelector('.screen-view')?.dataset.initialFieldFit)`, 'ownership digital map',60000)
    await waitForMap()
    const inventory=await evaluate(`(()=>({buttons:[...document.querySelectorAll('button,[role="button"]')].filter(e=>e.getBoundingClientRect().width>0).map(e=>({text:e.textContent.trim(),title:e.title,aria:e.getAttribute('aria-label'),className:e.className})),body:document.body.innerText,legacyDom:[...document.querySelectorAll('[class*="legend"],[class*="Legend"],[data-testid*="legend"]')].map(e=>e.outerHTML)}))()`)
    assert(inventory.legacyDom.length===0&&!/图例|请选择指标类型|指标类型/.test(inventory.body),'Digital Paddy retains a legacy legend DOM entry')
    assert(!inventory.buttons.some(b=>/legend|图例/i.test([b.text,b.title,b.aria,b.className].join(' '))),'Digital Paddy retains a legend button')
    const point=await evaluate(`(()=>{const r=document.querySelector('.map-toolbar__btn[aria-label="图层切换"]').getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2}})()`)
    await mouseClick(point.x,point.y)
    await waitFor(`Boolean(document.querySelector('.layer-panel'))`, 'basemap tool open')
    const choices=await evaluate(`[...document.querySelectorAll('.layer-panel__name')].map(e=>e.textContent.trim())`)
    assert(isDeepStrictEqual(choices,['影像地图','矢量地图','地形图']),'Map tool contains unexpected thematic controls')
    await screenshot('1440-digital-basemap-control-not-legend.png')
    await clickSelector('[aria-label="关闭图层面板"]')
    await waitFor(`!document.querySelector('.layer-panel')`, 'basemap tool close')
    const headerChecks = []
    for (const width of [1920, 1440]) {
      await setViewport(width, width === 1920 ? 1080 : 900)
      await navigate(`${baseUrl}/screen/digital-paddy`)
      await waitFor(`Boolean(document.querySelector('[data-testid="full-area-paddy-header-trigger"]'))`, 'Header ownership')
      const header = await evaluate(`(()=>{
        const rect=e=>{const r=e.getBoundingClientRect();return {left:r.left,right:r.right,cy:r.y+r.height/2,width:r.width,height:r.height}};
        const style=e=>{const s=getComputedStyle(e);return Object.fromEntries(['fontFamily','fontSize','fontWeight','lineHeight','letterSpacing','color'].map(k=>[k,s[k]]))};
        const trigger=document.querySelector('[data-testid="full-area-paddy-header-trigger"]');
        const right=document.querySelector('[data-testid="header-right-nav-zone"]');
        const reference=right.querySelector('a[href="/screen/planting-plan"]');
        const status=document.querySelector('[data-testid="header-left-info-zone"]');
        const title=document.querySelector('[data-testid="header-center-title-zone"]');
        return {trigger:rect(trigger),reference:rect(reference),triggerText:style(trigger.querySelector('.dock-label')),referenceText:style(reference.querySelector('.dock-label')),triggerIcon:rect(trigger.querySelector('.dock-icon')),referenceIcon:rect(reference.querySelector('.dock-icon')),statusGap:rect(trigger).left-rect(status).right,titleGap:rect(title).left-rect(trigger).right,titleCenterDelta:Math.abs((rect(title).left+rect(title).right)/2-innerWidth/2),rightNavLabels:[...right.querySelectorAll('.dock-label')].map(e=>e.textContent),bodyHasLegacyMenu:/军事实体|仿真推演|种植规划/.test(document.body.innerText)};
      })()`)
      assert(isDeepStrictEqual(header.triggerText, header.referenceText), 'Header navigation typography differs')
      assert(header.triggerIcon.width === header.referenceIcon.width && header.triggerIcon.height === header.referenceIcon.height, 'Header icon sizes differ')
      assert(Math.abs(header.trigger.cy-header.reference.cy)<=2 && header.titleCenterDelta<=1, 'Header alignment regressed')
      assert(header.statusGap>=32 && header.statusGap<=48 && header.titleGap>=32, 'Header left-wing breathing room regressed')
      assert(!header.bodyHasLegacyMenu && isDeepStrictEqual(header.rightNavLabels,['数字稻田','播栽方案','无人机处方','卫星处方','运维管理']), 'Official navigation regressed')
      await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
      await waitFor(`Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, 'Header-triggered panel mount')
      await waitFor2024Legend()
      assert(await evaluate(`document.querySelector('[data-testid="full-area-paddy-header-trigger"]').classList.contains('is-active')`), 'Header selected state missing')
      headerChecks.push({width,...header,selectedState:'PASS'})
      await screenshot(`${width}-header-left-wing-style.png`)
    }
    const errors={http:responses.filter(r=>r.status>=400),consoleErrors,exceptionErrors}
    assert(errors.http.length===0&&consoleErrors.length===0&&exceptionErrors.length===0,'Ownership supplemental browser errors')
    fs.writeFileSync(path.join(outDir,'OWNERSHIP_DOM_QA.json'),JSON.stringify({gate:'PASS',inventory,retainedBasemapChoices:choices,headerChecks,errors},null,2))
    console.log('DIGITAL_PADDY_ALL_LEGEND_DOM_AND_TOGGLE_REMOVED=PASS; RETAINED_CONTROL=BASEMAP_ONLY')
    socket.close();process.exit(0)
  }

  if (!fieldsOnly) {
  for (const viewport of resumeChecks ? [] : [{ width: 1920, height: 1080 }, { width: 1440, height: 900 }]) {
    const { width, height } = viewport
    await setViewport(width, height)
    if (await evaluate(`location.pathname !== '/screen/digital-paddy'`)) await navigate(`${baseUrl}/screen/digital-paddy`)
    await waitFor(`document.querySelector('[data-testid="full-area-paddy-header-trigger"]')&&document.querySelector('[data-testid="header-center-title-zone"]')`, `${width} header mounted`)
    await waitFor(`['COMPLETE','REDUCED'].includes(document.querySelector('.screen-view')?.dataset.initialFieldFit)`, 'settled digital map',60000)
    await waitForMap()
    await waitFor(`!document.querySelector('[data-testid="paddy-year-catalog"]')`, `${width} closed panel`)
    let state = await collectState()
    assert(state.legacyCount===0 && !state.panelVisible && state.legendCount===0, 'Digital Paddy legacy legend/handle remains')
    assert(state.viewport.documentWidth <= width, `${width}: horizontal overflow while closed`)
    assert(state.titleCenterDelta <= 1 && state.triggerInLeftWing && !state.triggerInRightNav, `${width}: Header regression while closed`)
    await screenshot(`${width}-01-panel-closed.png`)

    await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
    await waitFor(`location.pathname==='/screen/full-area-paddy-condition'&&Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, `${width} Header trigger open`)
    await waitFor2024Legend()
    if(screenshotsOnly) await waitForMap()
    state = await collectState()
    assertDesktopOpen(state, width, height)
    assert(state.topicInfoCount===0 && state.separateLegendToggleCount===0, 'Topic info or extra legend selector/toggle remains')
    assert(state.productCount === 6 && state.legendReady && state.brokenLegendCount === 0, `${width}: 2024 catalog or legend failed`)
    await mouseClick(Math.round(width * 0.76), Math.round(height * 0.55))
    await delay(300)
    assert((await collectState()).panelVisible, `${width}: map interaction incorrectly closed the dock`)
    result.desktop[width] = { closed: result.desktop[width]?.closed || null, open2024: state }
    await screenshot(`${width}-02-panel-open-2024-legend.png`)

    state = await checkYear(2025, 4)
    assertDesktopOpen(state, width, height)
    assert(state.productCount === 4 && state.semanticKeys.join(',') === 'grainProteinContent,yield,tilleringLai,tilleringLna', `${width}: 2025 catalog failed`)
    assert(!state.semanticKeys.includes('riceDistribution'), `${width}: riceDistribution is visible in 2025`)
    result.desktop[width].year2025 = state
    await screenshot(`${width}-03-panel-open-2025.png`)

    state = await checkYear(2026, 6)
    assertDesktopOpen(state, width, height)
    assert(state.productCount === 6 && !state.metadataPending, `${width}: 2026 authentic catalog failed`)
    result.desktop[width].year2026 = state
    await screenshot(`${width}-04-panel-open-2026.png`)

    await clickSelector('[data-testid="paddy-panel-collapse"]')
    await waitFor(`!document.querySelector('[data-testid="paddy-year-catalog"]')`, `${width} internal collapse`)
    state = await collectState()
    assert(state.legendCount === 0, 'Legend did not collapse with panel')
    assert(state.triggerExpanded === 'false', `${width}: trigger state did not follow internal collapse`)
    result.desktop[width].collapsed = state
    await screenshot(`${width}-05-panel-collapsed-map-restored.png`)

    await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
    await waitFor(`Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, `${width} panel reopen`)
    await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
    await waitFor(`!document.querySelector('[data-testid="paddy-year-catalog"]')`, `${width} Header trigger close`)
    await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
    await waitFor(`Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, `${width} panel reopen before Escape`)
    await pressEscape()
    await waitFor(`!document.querySelector('[data-testid="paddy-year-catalog"]')`, `${width} Escape close`)
  }

  if(screenshotsOnly){
    fs.writeFileSync(path.join(outDir,'SCREENSHOT_QA_RESULT.json'),JSON.stringify(result,null,2));
    console.log('DESKTOP_SETTLED_SCREENSHOTS=PASS');socket.close();process.exit(0);
  }
  result.products = []
  await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
  await waitFor(`Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, 'paddy panel for product checks')
  for (const year of [2024,2025,2026]) {
    await checkYear(year, year===2025?4:6)
    const catalog = await evaluate(`(async()=>(await (await import('/src/api/paddy-condition.ts')).getPaddyConditionCatalog(${year})).data)()`)
    assert(catalog.products.every(p=>p.available&&p.status==='ACTIVE_VERIFIED'), `${year}: unavailable product`)
    for (const product of catalog.products) {
      await clickSelector(`.indicator-item[data-semantic-key="${product.semanticKey}"]`)
      await waitFor(`document.querySelector('[data-testid="paddy-legend"]')?.dataset.product===${JSON.stringify(year+'/'+product.semanticKey)}`, 'active legend identity')
      await waitFor(`(async()=>{const viewer=(await import('/src/hooks/useScreenCesiumViewer.ts')).useScreenCesiumViewer().getScreenViewer();const layers=[];if(!viewer)return false;for(let i=0;i<viewer.imageryLayers.length;i++){const l=viewer.imageryLayers.get(i);if(l.show&&String(l.imageryProvider?.layers||'').includes('paddy_condition:'))layers.push(l.imageryProvider.layers);}return layers.length===1&&layers[0]===${JSON.stringify(product.wms.workspace+':'+product.wms.layerName)};})()`, 'active WMS layer identity')
      await waitForMap()
      await waitFor(`document.querySelectorAll('[data-testid="paddy-legend-class"]').length===4`, `${year}/${product.semanticKey} legend`)
      const map = await evaluate(`(async()=>{
        const p=${JSON.stringify(product)};
        const request=(await import('/src/utils/request.ts')).default;
        const blob=await request.get('/business/paddy-condition/wms',{params:{SERVICE:'WMS',VERSION:'1.1.1',REQUEST:'GetMap',LAYERS:p.wms.workspace+':'+p.wms.layerName,STYLES:p.wms.styleName,FORMAT:'image/png',TRANSPARENT:true,SRS:'EPSG:4326',BBOX:p.wms.bbox,WIDTH:768,HEIGHT:768},responseType:'blob'});
        if(!blob.type.startsWith('image/'))throw Error('Proxy returned non-image');
        const bitmap=await createImageBitmap(blob);const c=document.createElement('canvas');c.width=bitmap.width;c.height=bitmap.height;const ctx=c.getContext('2d');ctx.drawImage(bitmap,0,0);const data=ctx.getImageData(0,0,c.width,c.height).data;let nonempty=0;const colors=new Set();for(let i=0;i<data.length;i+=4){if(data[i+3]){nonempty++;colors.add(data[i]+','+data[i+1]+','+data[i+2]);}}bitmap.close();
        const viewer=(await import('/src/hooks/useScreenCesiumViewer.ts')).useScreenCesiumViewer().getScreenViewer();
        const palette=p.legend.legend_classes.map(x=>x.color.slice(1).match(/../g).map(v=>parseInt(v,16)));
        let noncanonical=0;for(let i=0;i<data.length;i+=4){if(data[i+3]===255&&!palette.some(rgb=>rgb.every((v,j)=>Math.abs(v-data[i+j])<=1)))noncanonical++;}
        const activeLayers=[];for(let i=0;i<viewer.imageryLayers.length;i++){const l=viewer.imageryLayers.get(i);if(l.show&&String(l.imageryProvider?.layers||'').includes('paddy_condition:'))activeLayers.push(l.imageryProvider.layers);}
        return {nonempty,colors:colors.size,imageryLayers:viewer.imageryLayers.length,noncanonical,activeLayers};
      })()`)
      assert(map.nonempty>0&&map.colors>=1&&map.noncanonical===0&&map.activeLayers.length===1&&map.activeLayers[0]===product.wms.workspace+':'+product.wms.layerName,`${year}/${product.semanticKey}: map failed ${JSON.stringify(map)}`)
      await delay(1800)
      const productState=await collectState()
      assert(productState.legendReady&&productState.brokenLegendCount===0,'Legend failed after map render')
      assertLegendFits(productState)
      const expected=assets.find(a=>a.year===year&&a.semanticKey===product.semanticKey).legend
      assert(isDeepStrictEqual(product.legend.legend_classes,expected.legend_classes),'API registry classes differ from formal manifest')
      assert(productState.legendTitle===expected.legend_title&&productState.legendUnit===expected.legend_unit,'Legend title/unit stale')
      assert(product.displayLabel===expected.legend_title&&product.unit===expected.legend_unit,'Registry/API naming or unit mismatch')
      const listLabel=await evaluate(`document.querySelector('.indicator-item[data-semantic-key="${product.semanticKey}"] .indicator-copy strong')?.textContent?.trim()`)
      assert(listLabel===product.displayLabel,'Product list name differs from catalog/legend')
      assert(productState.legendClasses.length===4&&productState.legendClasses.every((c,i)=>c.color===expected.legend_classes[i].color&&c.label===expected.legend_classes[i].label&&c.rect.width>c.rect.height&&c.borderRadius==='0px'),'PPT swatch/range/registry mismatch')
      assert(productState.legendLongDecimalCount===0&&productState.legendTrailingZeroCount===0&&productState.legendNodataCount===0,'Legend number/NoData rule failed')
      assert(productState.topicInfoCount===0&&productState.separateLegendToggleCount===0,'Legend ownership violation')
      result.products.push({year,semanticKey:product.semanticKey,label:product.displayLabel,unit:product.unit,stage:product.growthStage,map,legend:productState})
      fs.writeFileSync(path.join(outDir,'16-product-matrix.json'),JSON.stringify(result.products,null,2))
      await screenshot(`product-${year}-${product.semanticKey}.png`)
      console.log(`BROWSER_PRODUCT_PASS ${year}/${product.semanticKey}`)
    }
  }
  await clickSelector('[data-testid="paddy-panel-collapse"]')

  await setViewport(390, 844, true)
  await clickSelector('[data-testid="full-area-paddy-header-trigger"]')
  await waitFor(`Boolean(document.querySelector('[data-testid="paddy-year-catalog"]'))`, '390 panel open')
  await waitFor2024Legend()
  await waitFor(`(()=>{const p=document.querySelector('[data-testid="paddy-year-catalog"]');return p&&Math.abs(p.getBoundingClientRect().x-8)<0.6&&!p.classList.contains('paddy-panel-enter-active')})()`, '390 drawer transition settled')
  let state = await collectState()
  result.mobile.open = state
  assert(state.panelVisible && state.panelLeftGap >= 6 && state.panelLeftGap <= 12 && state.panelTopGap >= 6 && state.panelTopGap <= 12, '390: panel breathing space is outside 6-12px')
  assert(state.panelWidth <= 390 && state.panelRect.right <= 390.5 && state.viewport.documentWidth <= 390, '390: panel or document overflows horizontally')
  assert(state.panelOverflowY === 'auto', '390: panel cannot scroll when needed')
  assert(state.legendReady && state.brokenLegendCount === 0, '390: legend is not visible')
  assertLegendFits(state)
  result.mobile.open = state
  await screenshot('390-01-panel-open.png')

  result.mobile.years = {}
  for (const year of [2025, 2026]) {
    await checkYear(year, year === 2025 ? 4 : 6)
    state = await collectState()
    assertLegendFits(state)
    result.mobile.years[year] = state
    await screenshot(`390-02-panel-${year}-legend-no-scroll.png`)
  }

  await clickSelector('[data-testid="paddy-panel-collapse"]')
  await waitFor(`!document.querySelector('[data-testid="paddy-year-catalog"]')`, '390 internal collapse')
  state = await collectState()
  assert(state.viewport.documentWidth <= 390 && state.triggerExpanded === 'false', '390: collapse did not restore map/header state')
  result.mobile.collapsed = state
  assert(state.legendCount===0,'390 legend remained after panel collapse')
  await screenshot('390-03-panel-collapsed-map-restored.png')
  await navigate(`${baseUrl}/screen/digital-paddy`)
  await waitFor(`document.querySelector('.screen-view')?.dataset.initialFieldFit`, '390 digital paddy')
  const digital390=await collectState()
  assert(digital390.legacyCount===0&&digital390.legendCount===0&&digital390.viewport.documentWidth<=390,'390 Digital Paddy legend/overflow regression')
  result.mobile.digital=digital390
  result.mobile.digitalTools=await evaluate(`(()=>{const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height}};return {toolbar:rect(document.querySelector('.map-toolbar')),sidebar:rect(document.querySelector('.digital-field-sidebar')),collapse:rect(document.querySelector('.digital-field-sidebar .screen-collapsible-panel__toggle'))}})()`)
  assert(result.mobile.digitalTools.toolbar.y>=result.mobile.digitalTools.sidebar.bottom&&result.mobile.digitalTools.toolbar.right<=390,'390 map tools cover field sidebar')
  assert(inViewport(result.mobile.digitalTools.collapse,390,844),'390 field sidebar collapse control is not reachable')
  await screenshot('390-04-digital-paddy-no-legend.png')
  await clickSelector('.digital-field-sidebar .screen-collapsible-panel__toggle')
  await waitFor(`!document.querySelector('.digital-field-sidebar .screen-collapsible-panel__content')`, '390 digital field sidebar collapse')
  await screenshot('390-05-digital-map-space-restored.png')

  }
  await setViewport(1440, 900)
  await command('Emulation.setEmulatedMedia', { features: [{ name:'prefers-reduced-motion', value:'reduce' }] })
  await navigate(`${baseUrl}/screen/digital-paddy`)
  await waitFor(`['COMPLETE','REDUCED'].includes(document.querySelector('.screen-view')?.dataset.initialFieldFit)`, 'digital paddy field fit',60000)
  result.fields=await evaluate(`(async()=>{
    globalThis.qaC=await import('/node_modules/.vite/deps/cesium.js');
    globalThis.qaViewer=(await import('/src/hooks/useScreenCesiumViewer.ts')).useScreenCesiumViewer().getScreenViewer();
    globalThis.qaBus=(await import('/src/utils/event-bus.ts')).default;
    const api=await (await import('/src/api/business/screen/index.ts')).getScreenFieldList();
    const fields=api.data;const now=qaC.JulianDate.now();const entities=[];
    for(let i=0;i<qaViewer.dataSources.length;i++)for(const e of qaViewer.dataSources.get(i).entities.values){if(e.polygon&&e.properties?.id)entities.push(e);}
    globalThis.qaFields=new Map();for(const e of entities){const id=String(e.properties.id.getValue(now));if(!qaFields.has(id))qaFields.set(id,[]);qaFields.get(id).push(e);}
    const display=(await import('/src/utils/field-display.ts')).fieldDisplayNumber;
    return {apiTotal:fields.length,ids:fields.map(f=>String(f.id)),names:Object.fromEntries(fields.map(f=>[String(f.id),f.name])),displayNumbers:Object.fromEntries(fields.map(f=>[String(f.id),display(f)])),visibleIds:[...qaFields.keys()],polygons:entities.length,results:[]};
  })()`)
  assert(result.fields.apiTotal===115&&result.fields.ids.every(id=>result.fields.visibleIds.includes(id)), 'Field API/render count differs from 115')
  assert(new Set(Object.values(result.fields.displayNumbers)).size===115&&Object.values(result.fields.displayNumbers).every(n=>/^[1-9]\d*$/.test(n)&&Number(n)<=115),'Field display sequence is not unique 1..115')
  result.soil = {fields:[]}
  for (const id of result.fields.ids) {
    const evidence = await evaluate(`(async()=>{
      const detail=(await (await import('/src/api/business/screen/index.ts')).getScreenFieldDetail(${JSON.stringify(id)})).data;
      const readiness=(await (await import('/src/api/business/planting-plan/index.ts')).getCultivationSoilEligibility(${JSON.stringify(id)})).data;
      return {id:${JSON.stringify(id)},samples:detail.nutrientList,readiness};
    })()`)
    const expected = soilAssignments.get(id)
    assert(evidence.samples.length===1, `Field ${id} does not expose exactly one primary sample`)
    const sample=evidence.samples[0]
    assert(sample.primarySample&&String(sample.id)===String(expected.samplePointId)&&sample.assignmentType===expected.assignmentType,`Field ${id} primary provenance differs from transaction plan`)
    assert(sample.sourceSha256===soilPlan.sourceSha256&&sample.sourceRow>1&&sample.sourceReference,`Field ${id} source provenance absent`)
    assert(evidence.readiness.status==='READY_PRIMARY_SAMPLE'&&evidence.readiness.missingVariables.length===0,`Field ${id} execution failed open`)
    assert(evidence.readiness.variables.moisture_g_per_kg.value===null&&evidence.readiness.interpolatedVariables.length===0,`Field ${id} moisture was fabricated`)
    result.soil.fields.push(evidence)
  }
  assert(new Set(result.soil.fields.map(f=>String(f.samples[0].id))).size===115,'Primary sample identity reused')
  result.soil.batch = await evaluate(`(async()=>{
    const request=(await import('/src/utils/request.ts')).default;
    return (await request({url:'/business/planting-plan/batch/preflight',method:'POST',data:{farmId:'2100812920000000001',fields:${JSON.stringify(result.fields.ids.map(fieldId=>({fieldId})))}}})).data;
  })()`)
  assert(result.soil.batch.selectedFieldCount===115&&result.soil.batch.readyFieldCount===115&&result.soil.batch.batchSubmitAllowed,'Batch preflight is not fail-closed')
  assert(result.soil.batch.fields.every(f=>f.primarySample&&f.status==='READY_PRIMARY_SAMPLE'),'Batch preflight lost valid primary bindings')
  fs.writeFileSync(path.join(outDir,'115-soil-binding-execution-results.json'),JSON.stringify(result.soil,null,2))
  console.log('SOIL_PRIMARY_BROWSER_PASS 115/115; CULTIVATION_REQUIRED_READY 115/115; MISSING_MOISTURE 115')
  if(resumeChecks) result.fields.results=completedFieldClicks
  for(const id of resumeChecks ? [] : result.fields.ids){
    await evaluate(`(()=>{
      qaBus.emit('digital-paddy:field-map-clear');qaViewer.camera.cancelFlight();
      const now=qaC.JulianDate.now();const parts=qaFields.get(${JSON.stringify(id)});
      const part=parts.map(e=>({e,points:e.polygon.hierarchy.getValue(now).positions})).sort((a,b)=>qaC.BoundingSphere.fromPoints(b.points).radius-qaC.BoundingSphere.fromPoints(a.points).radius)[0];
      const center=qaC.Cartographic.fromCartesian(qaC.BoundingSphere.fromPoints(part.points).center);
      qaViewer.camera.setView({destination:qaC.Cartesian3.fromRadians(center.longitude,center.latitude,1100),orientation:{heading:0,pitch:-Math.PI/2,roll:0}});qaViewer.scene.requestRender();
    })()`)
    await delay(800)
    await waitFor(`(()=>{
      const canvas=qaViewer.scene.canvas;const rect=canvas.getBoundingClientRect();
      for(const dy of [0,-20,20,-45,45,-75,75])for(const dx of [0,-20,20,-45,45,-75,75]){
        const x=canvas.clientWidth/2+dx,y=canvas.clientHeight/2+dy;
        const hit=qaViewer.scene.pick(new qaC.Cartesian2(x,y));const entity=hit?.id;
        if(String(entity?.properties?.id?.getValue(qaC.JulianDate.now()))===${JSON.stringify(id)}){globalThis.qaPickPoint={x:x+rect.x,y:y+rect.y};return true;}
      }return null;
    })()`, `field ${id} polygon pick`,15000)
    const point=await evaluate('qaPickPoint')
    assert(point,`Field ${id} polygon is not pickable`)
    await mouseClick(point.x,point.y)
    await waitFor(`document.querySelector('[data-testid="soil-field-map-popup"]')?.getAttribute('data-field-id')===${JSON.stringify(id)}`, `field ${id} click popup`,10000)
    await waitFor(`document.querySelector('[data-testid="primary-soil-provenance"]')?.getAttribute('data-sample-id')===${JSON.stringify(String(soilAssignments.get(id).samplePointId))}`, `field ${id} primary sample popup`)
    const popupState=await collectState()
    assert(popupState.popupDisplayNumber===result.fields.displayNumbers[id],`Field ${id} display number mismatch`)
    assert(!popupState.popupText.includes('序号'),`Field ${id} popup repeats the display sequence`)
    assert(!/^0\d+$/.test(popupState.popupDisplayNumber),`Field ${id} popup shows a leading zero`)
    assert(popupState.popupAssignmentType===soilAssignments.get(id).assignmentType,`Field ${id} popup assignment label mismatch`)
    assert(inViewport(popupState.popupRect,1440,900),`Field ${id} popup escapes viewport`)
    result.fields.results.push({id,locatable:true,visible:true,clickable:true,popup:true,displayNumber:popupState.popupDisplayNumber,primarySampleId:popupState.popupPrimarySampleId,assignmentType:popupState.popupAssignmentType})
    fs.writeFileSync(path.join(outDir,'115-field-click-results.json'),JSON.stringify(result.fields.results,null,2))
    if(result.fields.results.length%20===0)console.log(`FIELD_CLICK_POPUP_PASS ${result.fields.results.length}/115`)
  }
  result.fields.listSamples=[]
  for(const id of ['1','2','10','36','100','115','12','92']){
    const name=result.fields.names[id]
    await setInput('.table-filter-input input',result.fields.displayNumbers[id])
    await clickText('查找')
    await waitFor(`(()=>{const rows=[...document.querySelectorAll('.common-grid-list-row')];return rows.some(r=>r.innerText.split(/\\s+/).includes(${JSON.stringify(name)}))})()`, `search ${name}`)
    await evaluate(`[...document.querySelectorAll('.common-grid-list-row')].find(r=>r.innerText.split(/\\s+/).includes(${JSON.stringify(name)})).click()`)
    await waitFor(`document.querySelector('[data-testid="soil-field-map-popup"]')?.getAttribute('data-field-id')===${JSON.stringify(id)}`, `list field ${id} popup`)
    await delay(1800)
    result.fields.listSamples.push({id,...await collectState()})
    await screenshot(`field-${id}-list-location-popup.png`)
  }
  let state = await collectState()
  assert(state.popupVisible && state.popupFieldId && state.popupText.includes('田块 ') && state.popupText.includes('面积'), 'Field popup regression')
  assert(inViewport(state.popupRect, 1440, 900), 'Field popup is outside viewport')
  assert(state.farmChangjiangVisible && !state.farmGuangmingVisible, 'Farm display copy regression')
  assert(state.districtChongmingVisible && !state.districtGuangmingVisible, 'District display copy regression')
  result.regression = { ...state, fieldClickPoint: '115 polygons picked through real mouse events' }
  await screenshot('1440-06-field-popup-regression.png')

  if(fieldsOnly){
    fs.writeFileSync(path.join(outDir,'FIELD_QA_RESULT.json'),JSON.stringify(result,null,2));
    console.log(JSON.stringify({FIELD_API_TOTAL:result.fields.apiTotal,FIELD_VISIBLE_COUNT:result.fields.visibleIds.length,FIELD_CLICK_POPUP_PASS_COUNT:result.fields.results.length,FIELD_LIST_SAMPLES:result.fields.listSamples.length}));
    socket.close();process.exit(0);
  }


  result.popupPolish=[]
  for (const width of [1920,1440,390]) {
    const height=width===1920?1080:width===390?844:900
    await setViewport(width,height)
    const toggle=await evaluate(`Boolean(document.querySelector('.digital-field-sidebar .screen-collapsible-panel__content'))`)
    if(toggle) await clickSelector('.digital-field-sidebar .screen-collapsible-panel__toggle')
    for (const [position,id] of [['center','36'],['left','12'],['right','92']]) {
      await command('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:position==='right'?'reduce':'no-preference'}]})
      await evaluate(`(()=>{
        qaBus.emit('digital-paddy:field-map-clear');qaViewer.camera.cancelFlight();
        const parts=qaFields.get(${JSON.stringify(id)});
        const points=parts.map(e=>e.polygon.hierarchy.getValue(qaC.JulianDate.now()).positions).sort((a,b)=>qaC.BoundingSphere.fromPoints(b).radius-qaC.BoundingSphere.fromPoints(a).radius)[0];
        const c=qaC.Cartographic.fromCartesian(qaC.BoundingSphere.fromPoints(points).center);
        qaViewer.camera.setView({destination:qaC.Cartesian3.fromRadians(c.longitude,c.latitude,1100),orientation:{heading:0,pitch:-Math.PI/2,roll:0}});
        globalThis.qaPopupTarget=qaC.Cartesian3.fromRadians(c.longitude,c.latitude);
        const desired=${JSON.stringify(position)}==='left'?65:${JSON.stringify(position)}==='right'?qaViewer.canvas.clientWidth-65:qaViewer.canvas.clientWidth/2;
        const mpp=2*1100*Math.tan(qaViewer.camera.frustum.fovy/2)/qaViewer.canvas.clientHeight;
        qaViewer.camera.moveRight((qaViewer.canvas.clientWidth/2-desired)*mpp);qaViewer.scene.requestRender();
      })()`)
      await delay(1000)
      await waitFor(`(()=>{
        const p=qaViewer.scene.cartesianToCanvasCoordinates(qaPopupTarget);if(!p)return false;
        const rect=qaViewer.canvas.getBoundingClientRect();
        for(const dy of [0,-12,12,-30,30,-55,55])for(const dx of [0,-12,12,-30,30,-55,55]){
          const x=p.x+dx,y=p.y+dy;if(x<20||x>rect.width-20)continue;
          const hit=qaViewer.scene.pick(new qaC.Cartesian2(x,y));
          if(String(hit?.id?.properties?.id?.getValue(qaC.JulianDate.now()))===${JSON.stringify(id)}){globalThis.qaPickPoint={x:rect.x+x,y:rect.y+y};return true}
        }return false;
      })()`, 'popup polish polygon pick')
      const point=await evaluate('qaPickPoint')
      await mouseClick(point.x,point.y)
      await waitFor(`document.querySelector('[data-testid="soil-field-map-popup"]')?.dataset.fieldId===${JSON.stringify(id)}`, 'polished popup')
      await waitFor(`document.querySelector('[data-testid="primary-soil-provenance"]')?.dataset.sampleId===${JSON.stringify(String(soilAssignments.get(id).samplePointId))}`, 'polished popup data')
      await delay(250)
      const check=await evaluate(`(()=>{
        const el=document.querySelector('[data-testid="soil-field-map-popup"]'),r=el.getBoundingClientRect(),s=getComputedStyle(el);
        const x=Number(el.dataset.anchorX),y=Number(el.dataset.anchorY);
        return {rect:{x:r.x,y:r.y,right:r.right,bottom:r.bottom,width:r.width,height:r.height},anchor:{x,y},anchorObstructed:x>r.x&&x<r.right&&y>r.y&&y<r.bottom,animation:s.animationName,duration:s.animationDuration,background:s.backgroundColor,blur:s.backdropFilter,title:el.querySelector('[data-testid="field-display-number"]').textContent,body:el.innerText,scrollHeight:el.scrollHeight,clientHeight:el.clientHeight,coordinates:[...el.querySelectorAll('.geo-value span')].map(e=>({text:e.textContent,scrollWidth:e.scrollWidth,clientWidth:e.clientWidth}))};
      })()`)
      assert(inViewport(check.rect,width,height),'Polished popup escaped viewport')
      assert(!check.anchorObstructed,'Polished popup covers clicked target')
      assert(check.blur!=='none'&&!check.body.includes('--'),'Popup glass style or empty-field rendering failed')
      assert(!/[-_－]0\d{2,}/.test(check.body),'Popup repeats a padded imported field identifier')
      assert(check.coordinates.length===2&&check.coordinates.every(c=>c.scrollWidth<=c.clientWidth&&/^\d+\.\d{5}$/.test(c.text)),'Popup coordinates wrap or truncate')
      assert(position==='right'?check.animation==='none':check.animation.startsWith('field-popup-appear'),'Popup motion/reduced motion mismatch')
      assert(check.scrollHeight<=check.clientHeight+1,'Popup needs internal scrolling')
      result.popupPolish.push({width,height,position,id,point,...check})
      await screenshot(`popup-${width}-${position}-field-${id}.png`)
    }
  }
  fs.writeFileSync(path.join(outDir,'FIELD_POPUP_POLISH_QA.json'),JSON.stringify({gate:'PASS',samples:result.popupPolish},null,2))
  await setViewport(1440,900)

  await navigate(`${baseUrl}/screen/planting-plan`)
  await waitFor(`location.pathname==='/screen/planting-plan'&&document.body.innerText.includes('播栽方案')`, 'planting plan regression')
  await waitForMap()
  await delay(3000)
  assert(!await evaluate(`document.body.innerText.includes('种植规划')`), 'Old planting-plan label is visible')
  await clickSelector('[data-testid="add-planting-plan"]')
  await waitFor(`document.querySelector('[data-testid="cultivation-field-multi-select"]')`, 'cultivation multi-field selector')
  await waitFor(`document.querySelector('[data-testid="cultivation-field-multi-select"]')?.getAttribute('data-field-option-count')==='115'`, '115 visible cultivation fields')
  await clickSelector('.field-multi-selector .el-select__wrapper')
  await waitFor(`document.querySelectorAll('.cultivation-field-select-popper .el-select-dropdown__item').length===115`, '115 cultivation selector options')
  await evaluate(`(()=>{const options=[...document.querySelectorAll('.cultivation-field-select-popper .el-select-dropdown__item')];options[0].click();return true})()`)
  await waitFor(`document.querySelector('[data-testid="cultivation-batch-preflight"]')?.getAttribute('data-selected-field-count')==='1'`, 'single-field selection')
  await waitFor(`document.querySelector('[data-testid="cultivation-batch-preflight"]')?.dataset.batchSubmitAllowed==='true'`, 'single-field optional-moisture readiness')
  const singleFieldState=await evaluate(`(()=>{const gate=document.querySelector('[data-testid="cultivation-batch-preflight"]');return {selected:Number(gate.dataset.selectedFieldCount),ready:Number(gate.dataset.readyFieldCount),allowed:gate.dataset.batchSubmitAllowed,optionCount:Number(document.querySelector('[data-testid="cultivation-field-multi-select"]').dataset.fieldOptionCount),blockReason:document.querySelector('[data-testid="cultivation-block-reason"]')?.innerText||''}})()`)
  assert(singleFieldState.selected===1&&singleFieldState.optionCount===115&&singleFieldState.allowed==='true','Single-field selection/preflight contract failed')
  await screenshot('1440-07-planting-plan-single-field-ready.png')
  if(!await evaluate(`Boolean(document.querySelector('.cultivation-field-select-popper .el-select-dropdown__item'))`)) await clickSelector('.field-multi-selector .el-select__wrapper')
  await evaluate(`(()=>{const options=[...document.querySelectorAll('.cultivation-field-select-popper .el-select-dropdown__item')];options[1].click();return true})()`)
  await pressEscape()
  await waitFor(`document.querySelector('[data-testid="cultivation-batch-preflight"]')?.getAttribute('data-selected-field-count')==='2'`, 'multi-field selection')
  await waitFor(`document.querySelector('[data-testid="cultivation-batch-preflight"]')?.dataset.batchSubmitAllowed==='true'`, 'multi-field all-or-none readiness')
  const multiFieldState=await evaluate(`(()=>{const gate=document.querySelector('[data-testid="cultivation-batch-preflight"]');return {selected:Number(gate.dataset.selectedFieldCount),ready:Number(gate.dataset.readyFieldCount),allowed:gate.dataset.batchSubmitAllowed,selectedTags:document.querySelectorAll('.selected-field-tag').length,blockReason:document.querySelector('[data-testid="cultivation-block-reason"]')?.innerText||''}})()`)
  assert(multiFieldState.selected===2&&multiFieldState.selectedTags===2&&multiFieldState.ready===2&&multiFieldState.allowed==='true'&&multiFieldState.blockReason==='','Multi-field all-or-none selection/preflight contract failed')
  result.plantingPlan={single:singleFieldState,multi:multiFieldState,visibleBusinessFieldCount:115,hiddenBecauseMoisture:0,hiddenBecauseBlocked:0}
  await screenshot('1440-08-planting-plan-multi-field-all-or-none.png')
  result.logout=await evaluate(`(async()=>{
    const auth=await import('/src/api/auth/index.ts');const response=await auth.postUserLogout();
    await (await import('/src/store/modules/user.ts')).useUserStore().logout();
    return response.code===200;
  })()`)
  assert(result.logout,'Logout endpoint failed')
  await navigate(`${baseUrl}/screen/digital-paddy`)
  await waitFor(`location.pathname==='/login'`, 'logged-out route protection')
  await screenshot('1440-09-logout-route-protection.png')

  const legendResponses = responses.filter((item) => item.url.includes('/business/paddy-condition/wms') && item.url.toUpperCase().includes('GETLEGENDGRAPHIC'))
  const legendFailures = loadingFailures.filter((item) => String(item.url || '').includes('/business/paddy-condition/wms')&&String(item.url).toUpperCase().includes('GETLEGENDGRAPHIC')&&item.errorText!=='net::ERR_ABORTED')
  assert(legendResponses.length >= 3, 'No real Legend HTTP responses were observed')
  assert(legendResponses.every((item) => item.status < 400 && item.mimeType.startsWith('image/')), 'Legend HTTP response is not a successful image')
  assert(legendFailures.length === 0, 'Legend network loading failure observed')
  result.legend = { responses: legendResponses, loadingFailureCount: legendFailures.length, brokenImageCount: 0 }
  result.wmsResponses=responses.filter(item=>item.url.includes('/business/paddy-condition/wms'))
  assert(result.wmsResponses.every(item=>item.status===200),'WMS HTTP response failed')
  assert(result.wmsResponses.filter(item=>/request=(GetMap|GetLegendGraphic)(?:&|$)/i.test(item.url)).every(item=>item.mimeType.startsWith('image/')),'WMS tile or legend response is not an image')
  result.errors = {
    totalHttpErrorCount: responses.filter((item) => item.status >= 400).length,
    legendHttpErrorCount: legendResponses.filter((item) => item.status >= 400).length,
    loadingFailureCount: loadingFailures.length,
    consoleErrors, exceptionErrors,
    httpErrors:responses.filter(item=>item.status>=400),
    unexpectedWmsLoadingFailures:loadingFailures.filter(item=>String(item.url).includes('/business/paddy-condition/wms')&&item.errorText!=='net::ERR_ABORTED')
  }
  assert(result.errors.unexpectedWmsLoadingFailures.length===0&&exceptionErrors.length===0,'Browser runtime/WMS errors')
  assert(result.errors.totalHttpErrorCount===0&&consoleErrors.length===0,'Browser HTTP/console errors')
  fs.writeFileSync(path.join(outDir,'console-network-summary.json'),JSON.stringify(result.errors,null,2))
  delete result.failure;delete result.failureState;
  fs.writeFileSync(path.join(outDir, 'VISUAL_QA_RESULT.json'), JSON.stringify(result, null, 2), 'utf8')
  console.log(JSON.stringify({
    VISUAL_QA: 'PASS',
    PANEL_LEFT_1920: result.desktop[1920].open2024.panelLeftGap,
    PANEL_LEFT_1440: result.desktop[1440].open2024.panelLeftGap,
    PANEL_TOP_1920: result.desktop[1920].open2024.panelTopGap,
    PANEL_TOP_1440: result.desktop[1440].open2024.panelTopGap,
    PANEL_WIDTH_1920: result.desktop[1920].open2024.panelWidth,
    PANEL_WIDTH_1440: result.desktop[1440].open2024.panelWidth,
    PADDY_2024: result.desktop[1440].open2024.productCount,
    PADDY_2025: result.desktop[1440].year2025.productCount,
    PADDY_2026: result.desktop[1440].year2026.productCount,
    LEGEND_RESPONSES: result.legend.responses.length,
    LEGEND_HTTP_ERRORS: result.errors.legendHttpErrorCount,
    LEGEND_BROKEN_IMAGES: result.legend.brokenImageCount,
    OVERFLOW_390: result.mobile.open.viewport.documentWidth - 390,
    FIELD_POPUP: result.regression.popupVisible
  }))
} catch (error) {
  result.errors = {
    totalHttpErrorCount: responses.filter(item=>item.status>=400).length,
    legendHttpErrorCount: responses.filter(item=>item.status>=400&&/request=GetLegendGraphic(?:&|$)/i.test(item.url)).length,
    consoleErrors, exceptionErrors, loadingFailures,
    httpErrors: responses.filter(item=>item.status>=400),
    unexpectedWmsLoadingFailures: loadingFailures.filter(item=>String(item.url).includes('/business/paddy-condition/wms')&&item.errorText!=='net::ERR_ABORTED')
  }
  fs.writeFileSync(path.join(outDir,'console-network-summary.json'),JSON.stringify(result.errors,null,2))
  try { await screenshot('failure.png');result.failureState=await collectState() } catch {}
  result.failure = error instanceof Error ? error.stack : String(error)
  fs.writeFileSync(path.join(outDir, screenshotsOnly?'SCREENSHOT_QA_FAILURE.json':'VISUAL_QA_RESULT.json'), JSON.stringify(result, null, 2), 'utf8')
  throw error
} finally {
  password = ''
  try { socket?.close() } catch {}
}
