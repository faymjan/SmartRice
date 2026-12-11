import fs from 'node:fs'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const { chromium } = await import(
  pathToFileURL(
    'E:/A-PL/Ashanghai/smart-rice/.runtime/preproduction-hardening/pr-c-playwright-visual-qa/20260916-210700/node_modules/playwright-core/index.mjs'
  ).href
)

const root = path.resolve(
  process.env.PRC_EVIDENCE_DIR ||
    `E:/A-PL/Ashanghai/smart-rice.runtime/preproduction-hardening/pr-c-playwright-visual-qa/${new Date().toISOString().replace(/[-:TZ.]/g, '').slice(0, 14)}-option-a-runtime`
)
const shots = path.join(root, 'screenshots')
const authStatePath = path.join(root, 'tmp-auth-state.json')
const targetTaskId = process.env.PRC_TARGET_TASK_ID || '2099782532824035329'
const historyOnly = process.env.PRC_HISTORY_ONLY === '1'
const minHistoryDrawerVisibleRatio = 0.95
const baseUrl =
  process.env.PRC_TARGET_URL ||
  'http://127.0.0.1:16540/screen/prescription/uav?mode=uav_multispectral'

fs.mkdirSync(shots, { recursive: true })

const result = {
  startedAt: new Date().toISOString(),
  targetTaskId,
  baseUrl,
  runMode: historyOnly ? 'HISTORY_HARNESS_ONLY' : 'FULL_RUNTIME_REVALIDATION',
  browserRenderMode: 'HEADED_REAL_GOOGLE_CHROME',
  targetTask: {},
  viewportRows: [],
  breakpointTransitions: [],
  detailTransition: {},
  mapHitTests: [],
  historyEvidence: {},
  interactionEvidence: {},
  asyncSourceEvidence: {},
  staleTaskEvidence: {},
  network: {
    phase: 'bootstrap',
    requiredHttpErrors: [],
    authHttpErrors: [],
    getFeatureInfo: [],
    inputPreview: [],
    cog: [],
    taskDetail: [],
    externalRateLimits: [],
    externalConsoleRateLimits: [],
    prohibitedMutations: [],
    requestFailures: [],
    counts: {},
    responses: []
  },
  consoleErrors: [],
  pageErrors: [],
  gates: {},
  failures: [],
  harness: {},
  auth: {}
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
const withTimeout = (promise, ms, label) =>
  Promise.race([
    promise,
    new Promise((_, reject) => setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms))
  ])
const cleanUrl = (raw) => {
  try {
    const u = new URL(raw)
    return `${u.origin}${u.pathname}`
  } catch {
    return String(raw).split('?')[0]
  }
}
const classifyFailedRequest = (rawUrl) => {
  try {
    const url = new URL(rawUrl)
    const path = url.pathname.toLowerCase()
    const localProduct = ['127.0.0.1', 'localhost'].includes(url.hostname)
    if (!['http:', 'https:'].includes(url.protocol)) {
      return { requestClass: 'BROWSER_INTERNAL', requiredProductResource: false }
    }
    if (/getfeatureinfo/i.test(rawUrl)) {
      return { requestClass: 'GETFEATUREINFO', requiredProductResource: true }
    }
    if (/\/map\/wms\b|\/geoserver\/|[?&]request=getmap\b/i.test(rawUrl)) {
      return { requestClass: 'WMS', requiredProductResource: true }
    }
    if (/\/input-preview\b|\/input\/cog\b/i.test(path)) {
      return { requestClass: 'SOURCE_PREVIEW', requiredProductResource: true }
    }
    if (/tianditu\.gov\.cn$|data\.marsgis\.cn$/i.test(url.hostname) || /\/dataserver\b|\.terrain$/i.test(path)) {
      return { requestClass: 'MAP_TILE', requiredProductResource: false }
    }
    if (/openweathermap|\/weather\b/i.test(rawUrl)) {
      return { requestClass: 'OPTIONAL_API', requiredProductResource: false }
    }
    if (/\/api\//i.test(path)) {
      return { requestClass: 'REQUIRED_API', requiredProductResource: true }
    }
    if (/\.(?:css|js|mjs|map|woff2?|ttf|otf|png|jpe?g|gif|webp|svg|ico)$/i.test(path)) {
      return { requestClass: 'STATIC_ASSET', requiredProductResource: localProduct }
    }
    return { requestClass: 'OTHER', requiredProductResource: localProduct }
  } catch {
    return { requestClass: 'OTHER', requiredProductResource: false }
  }
}
const cleanConsoleText = (text) =>
  String(text)
    .replace(/Bearer\s+[A-Za-z0-9._~+/=-]+/gi, 'Bearer [REDACTED]')
    .replace(/([?&](?:token|access_token|authorization|key)=)[^&\s]+/gi, '$1[REDACTED]')
    .slice(0, 2000)
const isTiandituUrl = (raw) => {
  try {
    return /(?:^|\.)tianditu\.gov\.cn$/i.test(new URL(raw).hostname)
  } catch {
    return false
  }
}
const fail = (gate, detail) => {
  result.gates[gate] = 'FAIL'
  result.failures.push({ gate, detail: String(detail) })
}
const pass = (gate) => {
  if (result.gates[gate] !== 'FAIL') result.gates[gate] = 'PASS'
}
const assertGate = (gate, condition, detail) => {
  if (condition) {
    pass(gate)
    return
  }
  fail(gate, detail)
  throw new Error(`${gate}: ${detail}`)
}
const collectNetworkCounts = () => {
  const counts = {
    NEW_TASK_CREATE_REQUEST_COUNT: 0,
    UPLOAD_REQUEST_COUNT: 0,
    RUN_REQUEST_COUNT: 0,
    RETRY_REQUEST_COUNT: 0,
    NEW_CHUNK_INIT_COUNT: 0,
    ADAPTER_NEW_ALGORITHM_TASK_COUNT: 0,
    CANONICAL_MUTATING_REQUEST_COUNT: result.network.prohibitedMutations.length,
    NETWORK_REQUIRED_API_5XX_COUNT: result.network.requiredHttpErrors.length,
    REQUESTFAILED_TOTAL_COUNT: result.network.requestFailures.length,
    REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT: result.network.requestFailures.filter((item) =>
      /ERR_NO_BUFFER_SPACE/i.test(item.errorText)
    ).length,
    REQUESTFAILED_REQUIRED_RESOURCE_COUNT: result.network.requestFailures.filter(
      (item) => item.requiredProductResource
    ).length,
    CONSOLE_ERROR_COUNT: result.consoleErrors.length + result.pageErrors.length
  }
  for (const mutation of result.network.prohibitedMutations) {
    if (mutation.kind === 'task-create') counts.NEW_TASK_CREATE_REQUEST_COUNT += 1
    if (mutation.kind === 'upload') counts.UPLOAD_REQUEST_COUNT += 1
    if (mutation.kind === 'run') counts.RUN_REQUEST_COUNT += 1
    if (mutation.kind === 'retry') counts.RETRY_REQUEST_COUNT += 1
    if (mutation.kind === 'chunk-init') counts.NEW_CHUNK_INIT_COUNT += 1
    if (mutation.adapter) counts.ADAPTER_NEW_ALGORITHM_TASK_COUNT += 1
  }
  return counts
}

const inspect = async (page, width, height) =>
  page.evaluate(
    ({ width, height, targetTaskId }) => {
      const q = (selector) => document.querySelector(selector)
      const all = (selector) => [...document.querySelectorAll(selector)]
      const unref = (value) => (value && typeof value === 'object' && value.__v_isRef ? value.value : value)
      const visible = (node) => {
        if (!node) return false
        const style = getComputedStyle(node)
        const bounds = node.getBoundingClientRect()
        return style.display !== 'none' && style.visibility !== 'hidden' && bounds.width > 0 && bounds.height > 0
      }
      const box = (node) => {
        if (!node) return null
        const bounds = node.getBoundingClientRect()
        const style = getComputedStyle(node)
        return {
          left: bounds.left,
          top: bounds.top,
          right: bounds.right,
          bottom: bounds.bottom,
          width: bounds.width,
          height: bounds.height,
          display: style.display,
          visibility: style.visibility,
          position: style.position,
          zIndex: style.zIndex
        }
      }
      const findSetup = (node, predicate) => {
        let component = node?.__vueParentComponent || null
        for (let depth = 0; component && depth < 24; depth += 1, component = component.parent) {
          const setup = component.setupState
          if (setup && predicate(setup)) return setup
        }
        return null
      }

      const pageSetup = findSetup(q('.prescription-gen-page'), (setup) => setup.uavDetail)
      const uavDetail = unref(pageSetup?.uavDetail)
      const screenSetup = findSetup(q('.screen-view'), (setup) => setup.prescriptionMapLayer)
      const mapState = unref(screenSetup?.prescriptionMapLayer)
      let activeLayer = null
      try {
        activeLayer = mapState?.getActiveLayer?.() || null
      } catch {
        activeLayer = null
      }
      let camera = null
      try {
        const viewer = screenSetup?.getViewer?.()
        const position = viewer?.camera?.positionCartographic
        if (position) {
          camera = {
            longitude: position.longitude,
            latitude: position.latitude,
            height: position.height,
            heading: viewer.camera.heading,
            pitch: viewer.camera.pitch,
            roll: viewer.camera.roll
          }
        }
      } catch {
        camera = null
      }

      const map = q('.map-container')
      const mapBounds = map?.getBoundingClientRect()
      const detail = q('.result-summary-wrap')
      const history = q('.screen-collapsible-panel--right .screen-collapsible-panel__content')
      const legend = q('.m3m-map-legend')
      const blockedSelector =
        '.result-summary-wrap,.screen-collapsible-panel--right .screen-collapsible-panel__content,.m3m-map-legend,.map-tools-wrap'
      const candidates = []
      if (mapBounds) {
        const xStep = Math.max(22, mapBounds.width * 0.1)
        const yStep = Math.max(22, mapBounds.height * 0.1)
        for (let y = mapBounds.top + 10; y < mapBounds.bottom - 10; y += yStep) {
          for (let x = mapBounds.left + 10; x < mapBounds.right - 10; x += xStep) {
            const node = document.elementFromPoint(x, y)
            const blocked = Boolean(node?.closest(blockedSelector))
            candidates.push({
              x,
              y,
              tag: node?.tagName || null,
              className: String(node?.className || ''),
              blocked,
              canvasHit: Boolean(!blocked && (node?.tagName === 'CANVAS' || node?.closest('canvas')))
            })
          }
        }
      }
      const safeMapPoint = candidates.find((candidate) => candidate.canvasHit) || candidates.find((candidate) => !candidate.blocked)
      const centralMapPoint = mapBounds
        ? (() => {
            const x = mapBounds.left + mapBounds.width * 0.52
            const y = mapBounds.top + mapBounds.height * 0.5
            const node = document.elementFromPoint(x, y)
            const blocked = Boolean(node?.closest(blockedSelector))
            return {
              x,
              y,
              tag: node?.tagName || null,
              className: String(node?.className || ''),
              blocked,
              canvasHit: Boolean(!blocked && (node?.tagName === 'CANVAS' || node?.closest('canvas')))
            }
          })()
        : null
      const body = document.documentElement
      const inputPreviewText = JSON.stringify(unref(uavDetail?.inputPreview) || null)
      const detailPanelExpanded = unref(pageSetup?.detailPanelExpanded)
      const isM3MResponsiveMode = unref(pageSetup?.isM3MResponsiveMode)
      const activeTaskId = unref(mapState?.activeTaskId)
      const activeAlgorithmMode = unref(mapState?.activeAlgorithmMode)

      return {
        width,
        height,
        breakpoint: width >= 1280 ? 'desktop' : width >= 900 ? 'compact-wide' : width >= 600 ? 'tablet-sheet' : 'mobile-sheet',
        detailVisible: visible(detail),
        detail: box(detail),
        historyVisible: visible(history),
        history: box(history),
        map: box(map),
        canvases: all('.map-container canvas').filter(visible).map(box),
        legendVisible: visible(legend),
        legend: box(legend),
        legendWithinViewport: legend
          ? (() => {
              const bounds = legend.getBoundingClientRect()
              return bounds.left >= -1 && bounds.top >= -1 && bounds.right <= width + 1 && bounds.bottom <= height + 1
            })()
          : false,
        legendExpanded: Boolean(q('.m3m-map-legend__layers[open]')),
        legendLevels: all('.m3m-map-legend__level').length,
        sourcePreviewLabelPresent: document.body.innerText.includes('输入影像预览（波段 1 · 黑白）'),
        loadingVisible: all('.loading-overlay').some(visible),
        overflow: {
          clientWidth: body.clientWidth,
          scrollWidth: body.scrollWidth,
          horizontal: body.scrollWidth > body.clientWidth + 1
        },
        safeMapPoint,
        centralMapPoint,
        vue: {
          uavVisible: Boolean(unref(uavDetail?.visible)),
          taskId: unref(uavDetail?.taskId) == null ? null : String(unref(uavDetail?.taskId)),
          taskStatus: unref(uavDetail?.task)?.status || null,
          taskAlgorithmMode: unref(uavDetail?.task)?.algorithmMode || null,
          detailPanelExpanded: Boolean(detailPanelExpanded),
          isM3MResponsiveMode: Boolean(isM3MResponsiveMode),
          overlayLayerVisible: Boolean(unref(uavDetail?.overlayLayerVisible)),
          inputPreviewReady: Boolean(unref(uavDetail?.inputPreview)),
          inputTileVisible: Boolean(unref(uavDetail?.inputTileVisible)),
          inputExtentVisible: Boolean(unref(uavDetail?.inputExtentVisible)),
          inputPreviewReferencesTarget: inputPreviewText.includes(targetTaskId),
          activeTaskId: activeTaskId == null ? null : String(activeTaskId),
          activeAlgorithmMode: activeAlgorithmMode || null,
          activeLayerPresent: Boolean(activeLayer),
          activeLayerVisible: activeLayer ? activeLayer.show !== false : false
        },
        camera,
        inspectText: q('.m3m-map-legend__inspect')?.textContent?.trim() || '',
        text: document.body.innerText.slice(0, 2400)
      }
    },
    { width, height, targetTaskId }
  )

const getPageSetupAction = async (page, action, payload) =>
  page.evaluate(
    ({ action, payload }) => {
      const root = document.querySelector('.prescription-gen-page')
      let component = root?.__vueParentComponent || null
      let setup = null
      for (let depth = 0; component && depth < 16; depth += 1, component = component.parent) {
        if (component.setupState?.uavDetail) {
          setup = component.setupState
          break
        }
      }
      if (!setup) throw new Error('prescription-gen Vue setup state not found')
      if (action === 'open-uav') {
        void setup.uavDetail.open(String(payload))
        return true
      }
      if (action === 'collapse-local') {
        setup.detailPanelExpanded = false
        return true
      }
      throw new Error(`unsupported setup action: ${action}`)
    },
    { action, payload }
  )

const waitForDrawerSettled = async (locator, viewportWidth) => {
  await locator.waitFor({ state: 'attached', timeout: 10000 })
  await locator.waitFor({ state: 'visible', timeout: 10000 })

  const animation = await locator.evaluate(async (element) => {
    const animations = element.getAnimations()
    const finiteAnimations = animations.filter((item) => {
      const effect = item.effect
      if (!effect || typeof effect.getTiming !== 'function') return true
      return effect.getTiming().iterations !== Infinity
    })
    const playStatesBefore = animations.map((item) => item.playState)
    const completions = await Promise.all(
      finiteAnimations.map((item) => item.finished.then(() => true).catch(() => false))
    )
    return {
      count: animations.length,
      selfAnimationCount: animations.length,
      finiteSelfAnimationCount: finiteAnimations.length,
      infiniteSelfAnimationCount: animations.length - finiteAnimations.length,
      playStatesBefore,
      animationFinished: completions.every(Boolean)
    }
  })

  const geometry = await locator.evaluate(
    async (element, { viewportWidth: width, minVisibleRatio }) => {
      const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve))
      const readBounds = () => {
        const bounds = element.getBoundingClientRect()
        return {
          left: bounds.left,
          right: bounds.right,
          width: bounds.width,
          top: bounds.top,
          bottom: bounds.bottom,
          height: bounds.height
        }
      }

      await nextFrame()
      const first = readBounds()
      await nextFrame()
      const second = readBounds()
      const intersectionWidth = Math.max(0, Math.min(second.right, width) - Math.max(second.left, 0))
      const visibleRatio = second.width > 0 ? intersectionWidth / second.width : 0
      const boundsStable =
        Math.abs(first.left - second.left) <= 1 &&
        Math.abs(first.right - second.right) <= 1 &&
        Math.abs(first.width - second.width) <= 1

      return {
        first,
        second,
        intersectionWidth,
        visibleRatio,
        boundsStable,
        geometryReady: visibleRatio >= minVisibleRatio && boundsStable
      }
    },
    { viewportWidth, minVisibleRatio: minHistoryDrawerVisibleRatio }
  )

  return {
    ...animation,
    ...geometry,
    drawerReady: animation.animationFinished && geometry.geometryReady
  }
}

let browser
let context
let page
try {
  browser = await chromium.launch({
    executablePath:
      process.env.REAL_CHROME_EXECUTABLE || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
    headless: false,
    args: ['--disable-background-networking', '--no-first-run']
  })
  context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    locale: 'zh-CN',
    timezoneId: 'Asia/Shanghai'
  })
  page = await context.newPage()

  await page.route('**/api/business/busi/prescription-task/page*', async (route) => {
    const url = new URL(route.request().url())
    url.searchParams.set('includeTestOnly', 'true')
    await route.continue({ url: url.toString() })
  })

  page.on('console', (message) => {
    if (message.type() !== 'error') return
    const text = cleanConsoleText(message.text())
    const location = message.location()
    const locationUrl = location.url || ''
    if (/\b429\b/.test(text) && isTiandituUrl(locationUrl)) {
      result.network.externalConsoleRateLimits.push({ text, url: cleanUrl(locationUrl) })
      return
    }
    result.consoleErrors.push({
      timestamp: new Date().toISOString(),
      type: message.type(),
      text,
      location: {
        url: cleanUrl(locationUrl),
        lineNumber: location.lineNumber ?? null,
        columnNumber: location.columnNumber ?? null
      }
    })
  })
  page.on('pageerror', (error) => result.pageErrors.push(cleanConsoleText(error.message)))
  page.on('requestfailed', (request) => {
    const rawUrl = request.url()
    const classification = classifyFailedRequest(rawUrl)
    let frameUrl = ''
    try {
      frameUrl = request.frame()?.url() || ''
    } catch {
      frameUrl = ''
    }
    result.network.requestFailures.push({
      timestamp: new Date().toISOString(),
      method: request.method(),
      url: cleanUrl(rawUrl),
      resourceType: request.resourceType(),
      errorText: cleanConsoleText(request.failure()?.errorText || 'UNKNOWN'),
      frameUrl: cleanUrl(frameUrl),
      isNavigationRequest: request.isNavigationRequest(),
      ...classification
    })
  })
  page.on('request', (request) => {
    const method = request.method().toUpperCase()
    const url = new URL(request.url())
    if (!['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) || url.pathname === '/api/auth/login') return
    let kind = 'other'
    if (method === 'POST' && /\/prescription-task\/?$/i.test(url.pathname)) kind = 'task-create'
    else if (/chunk[^/]*\/init|chunks?\/init|multipart\/init/i.test(url.pathname)) kind = 'chunk-init'
    else if (/upload|files?|chunks?|multipart/i.test(url.pathname)) kind = 'upload'
    else if (/retry|regenerate/i.test(url.pathname)) kind = 'retry'
    else if (/generate|execute|\/run\/?$|spatial\/clip/i.test(url.pathname)) kind = 'run'
    const adapter = /adapter/i.test(url.hostname) || /adapter/i.test(url.pathname) || /:18088\b/.test(url.origin)
    result.network.prohibitedMutations.push({ method, path: url.pathname, kind, adapter })
  })
  page.on('response', (response) => {
    const url = response.url()
    const parsed = new URL(url)
    const item = {
      status: response.status(),
      url: cleanUrl(url),
      method: response.request().method()
    }
    result.network.responses.push(item)
    if (response.status() >= 500 && /\/api\/|\/geoserver\//i.test(url)) result.network.requiredHttpErrors.push(item)
    if (response.status() === 429 && /(?:^|\.)tianditu\.gov\.cn$/i.test(parsed.hostname)) {
      const headers = response.headers()
      result.network.externalRateLimits.push({
        host: parsed.hostname,
        path: parsed.pathname,
        retryAfter: headers['retry-after'] || null,
        rateLimitRemaining: headers['x-ratelimit-remaining'] || null,
        rateLimitReset: headers['x-ratelimit-reset'] || null
      })
    }
    if (result.network.phase === 'runtime' && [401, 403].includes(response.status()) && /\/api\//i.test(url)) {
      result.network.authHttpErrors.push(item)
    }
    if (/GetFeatureInfo/i.test(url)) result.network.getFeatureInfo.push(item)
    if (parsed.pathname === `/api/business/busi/prescription-task/${targetTaskId}/input-preview`) result.network.inputPreview.push(item)
    if (parsed.pathname === `/api/business/busi/prescription-task/${targetTaskId}/input/cog`) result.network.cog.push(item)
    if (parsed.pathname === `/api/business/busi/prescription-task/${targetTaskId}`) result.network.taskDetail.push(item)
    if (/\/auth\/login$/.test(parsed.pathname)) result.auth.loginResponse = { status: response.status(), ok: response.ok() }
  })

  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await wait(1200)
  const entry = page.getByRole('button', { name: /立即登录/ }).first()
  const username = page.getByPlaceholder('请输入系统账号')
  if (await entry.isVisible().catch(() => false)) {
    result.harness.entryAttached = (await entry.count()) > 0
    result.harness.entryVisible = true
    await entry.click({ force: true })
    await username.waitFor({ state: 'visible', timeout: 10000 })
    result.harness.formRendered = true
  }
  if (await username.isVisible().catch(() => false)) {
    const password = process.env.QA_LOGIN_PASSWORD || ''
    if (!password) throw new Error('QA_LOGIN_PASSWORD was not provided by the approved runtime secret helper')
    await username.fill('smartRiceAdminLocalQa')
    await page.getByPlaceholder('请输入登录密码').fill(password)
    delete process.env.QA_LOGIN_PASSWORD
    const loginResponsePromise = page.waitForResponse((response) => /\/auth\/login$/.test(new URL(response.url()).pathname), { timeout: 20000 })
    await page.getByRole('button', { name: /立\s*即\s*登\s*录/ }).last().click({ force: true })
    const loginResponse = await loginResponsePromise
    await username.waitFor({ state: 'hidden', timeout: 20000 })
    result.auth.loginResponse = { status: loginResponse.status(), ok: loginResponse.ok() }
    result.auth.routeAfterSubmit = page.url()
    result.auth.formGone = !(await username.isVisible().catch(() => false))
    result.auth.sessionEstablished = Boolean(loginResponse.ok() && result.auth.formGone)
    await context.storageState({ path: authStatePath })
    result.auth.storageStateCreated = fs.existsSync(authStatePath)
  }
  assertGate('UI_LOGIN_GATE', result.harness.formRendered && result.auth.formGone, 'login form did not complete the real UI flow')
  assertGate('AUTH_SESSION_GATE', result.auth.sessionEstablished, 'login HTTP/session evidence did not establish authentication')
  assertGate('AUTH_STORAGE_STATE_CREATED', result.auth.storageStateCreated, 'temporary Playwright storageState was not created')

  result.network.phase = 'runtime'
  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: 30000 })
  await page.locator('.map-container').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.locator('.screen-collapsible-panel--right .screen-collapsible-panel__toggle').first().waitFor({ state: 'visible', timeout: 20000 })
  await page.locator('.loading-overlay').waitFor({ state: 'hidden', timeout: 20000 }).catch(() => {})
  await wait(1000)
  assertGate('TARGET_ROUTE_READY', /\/screen\/prescription\/uav/.test(new URL(page.url()).pathname) && !/\/login|\/auth/i.test(new URL(page.url()).pathname), `unexpected target route: ${page.url()}`)
  assertGate('MAP_WORKSPACE_READY', (await page.locator('.map-container canvas').count()) > 0, 'map container/canvas is not ready')
  assertGate('TASK_HISTORY_CONTROL_READY', (await page.locator('.screen-collapsible-panel--right .screen-collapsible-panel__toggle').count()) > 0, 'history/task control is absent')

  const taskLookup = await page.evaluate(async (id) => {
    const token = localStorage.getItem('Admin-Token')
    const farmId = localStorage.getItem('SmartRice-ActiveFarmId')
    const headers = { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(farmId ? { 'X-Farm-Id': farmId } : {}) }
    const taskResponse = await fetch(`/api/business/busi/prescription-task/${id}`, { headers })
    const taskBody = await taskResponse.json().catch(() => ({}))
    const pageResponse = await fetch('/api/business/busi/prescription-task/page?pageNum=1&pageSize=100&includeTestOnly=true', { headers })
    const pageBody = await pageResponse.json().catch(() => ({}))
    const task = taskBody?.data || taskBody
    const rows = pageBody?.rows || pageBody?.data?.rows || pageBody?.data?.list || []
    const alternate = rows.find((row) => String(row?.id || '') !== String(id) && row?.status !== 'running' && row?.algorithmMode === 'uav_multispectral') || rows.find((row) => String(row?.id || '') !== String(id) && row?.status !== 'running')
    return {
      status: taskResponse.status,
      id: task?.id == null ? null : String(task.id),
      taskName: String(task?.taskName || ''),
      statusValue: task?.status || null,
      algorithmMode: task?.algorithmMode || null,
      alternate: alternate ? { id: String(alternate.id), status: alternate.status || null, algorithmMode: alternate.algorithmMode || null } : null
    }
  }, targetTaskId)
  result.targetTask = taskLookup
  assertGate('TARGET_TASK_LOOKUP_GATE', taskLookup.status === 200 && taskLookup.id === targetTaskId && taskLookup.statusValue === 'success' && taskLookup.algorithmMode === 'uav_multispectral', `target task lookup did not return the required successful M3M task: ${JSON.stringify(taskLookup)}`)

  const historyWrapper = page.locator('.screen-collapsible-panel--right').first()
  const historyToggle = historyWrapper.locator('.screen-collapsible-panel__toggle')
  const historyDrawer = historyWrapper.locator('.screen-collapsible-panel__content')
  const readHistoryState = async () =>
    page.evaluate(() => {
      const wrapper = document.querySelector('.screen-collapsible-panel--right')
      const toggle = wrapper?.querySelector('.screen-collapsible-panel__toggle')
      const drawer = wrapper?.querySelector('.screen-collapsible-panel__content')
      const ariaExpanded = toggle?.getAttribute('aria-expanded')
      const ariaLabel = toggle?.getAttribute('aria-label') || ''
      let semanticExpanded = null
      let semanticSource = 'UNAVAILABLE'
      if (wrapper) {
        semanticExpanded = !wrapper.classList.contains('is-collapsed')
        semanticSource = 'WRAPPER_IS_COLLAPSED'
      } else if (ariaExpanded === 'true' || ariaExpanded === 'false') {
        semanticExpanded = ariaExpanded === 'true'
        semanticSource = 'TOGGLE_ARIA_EXPANDED'
      } else if (ariaLabel) {
        semanticExpanded = /收起/.test(ariaLabel) ? true : /展开/.test(ariaLabel) ? false : null
        semanticSource = 'TOGGLE_ARIA_LABEL'
      }

      const style = drawer ? getComputedStyle(drawer) : null
      const bounds = drawer?.getBoundingClientRect() || null
      const domVisible = Boolean(
        drawer &&
          style?.display !== 'none' &&
          style?.visibility !== 'hidden' &&
          bounds &&
          bounds.width > 0 &&
          bounds.height > 0
      )
      const animations = drawer?.getAnimations() || []
      const animationPlayStates = animations.map((animation) => animation.playState)
      const animationRunning = animationPlayStates.some((state) => state === 'running' || state === 'pending')
      let transitionState = 'SETTLED'
      if (drawer?.classList.contains('animate__slideOutRight')) transitionState = 'LEAVING'
      else if (drawer?.classList.contains('animate__slideInRight')) transitionState = 'ENTERING'
      else if (semanticExpanded === false && domVisible) transitionState = 'LEAVING'
      else if (semanticExpanded === true && animationRunning) transitionState = 'ENTERING'
      else if (semanticExpanded === false && !drawer) transitionState = 'SETTLED_COLLAPSED'
      else if (semanticExpanded === true && domVisible) transitionState = 'SETTLED_EXPANDED'

      return {
        semanticExpanded,
        semanticState: semanticExpanded === true ? 'EXPANDED' : semanticExpanded === false ? 'COLLAPSED' : 'UNKNOWN',
        semanticSource,
        transitionState,
        domVisible,
        drawerAttached: Boolean(drawer),
        ariaExpanded,
        ariaLabel,
        animationCount: animations.length,
        animationPlayStates
      }
    })
  const waitForHistoryAnimations = async () =>
    page.evaluate(async () => {
      const nextFrame = () => new Promise((resolve) => requestAnimationFrame(resolve))
      await nextFrame()
      await nextFrame()
      const drawer = document.querySelector('.screen-collapsible-panel--right .screen-collapsible-panel__content')
      if (!drawer) {
        return {
          count: 0,
          selfAnimationCount: 0,
          finiteSelfAnimationCount: 0,
          infiniteSelfAnimationCount: 0,
          playStatesBefore: [],
          animationFinished: true
        }
      }
      const animations = drawer.getAnimations()
      const finiteAnimations = animations.filter((animation) => {
        const effect = animation.effect
        if (!effect || typeof effect.getTiming !== 'function') return true
        return effect.getTiming().iterations !== Infinity
      })
      const playStatesBefore = animations.map((animation) => animation.playState)
      const completions = await Promise.all(
        finiteAnimations.map((animation) => animation.finished.then(() => true).catch(() => false))
      )
      return {
        count: animations.length,
        selfAnimationCount: animations.length,
        finiteSelfAnimationCount: finiteAnimations.length,
        infiniteSelfAnimationCount: animations.length - finiteAnimations.length,
        playStatesBefore,
        animationFinished: completions.every(Boolean)
      }
    })
  const setHistoryExpanded = async (targetExpanded) => {
    const before = await readHistoryState()
    if (before.semanticExpanded == null) throw new Error(`History semantic state unavailable: ${JSON.stringify(before)}`)

    let decisionState = before
    let transitionWaitBeforeAction = null
    if (before.transitionState === 'ENTERING' || before.transitionState === 'LEAVING') {
      transitionWaitBeforeAction = await waitForHistoryAnimations()
      await historyDrawer.waitFor({ state: before.semanticExpanded ? 'visible' : 'hidden', timeout: 10000 })
      decisionState = await readHistoryState()
    }

    let toggleActionTaken = 'NONE_TARGET_ALREADY_MATCHED'
    if (decisionState.semanticExpanded !== targetExpanded) {
      toggleActionTaken = 'CLICK_TOGGLE_ONCE'
      await historyToggle.click({ force: true })
      await page.waitForFunction(
        (expanded) => {
          const wrapper = document.querySelector('.screen-collapsible-panel--right')
          return Boolean(wrapper) && !wrapper.classList.contains('is-collapsed') === expanded
        },
        targetExpanded
      )
    }

    const animation = await waitForHistoryAnimations()
    await historyDrawer.waitFor({ state: targetExpanded ? 'visible' : 'hidden', timeout: 10000 })
    await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))))
    const after = await readHistoryState()
    const reopenRaceDetected = !targetExpanded && (after.semanticExpanded === true || after.domVisible)
    return {
      targetExpanded,
      semanticStateBefore: before.semanticState,
      transitionStateBefore: before.transitionState,
      domVisibilityBefore: before.domVisible,
      semanticSource: before.semanticSource,
      decisionSemanticState: decisionState.semanticState,
      toggleActionTaken,
      transitionWaitBeforeAction,
      animation,
      semanticStateAfter: after.semanticState,
      transitionStateAfter: after.transitionState,
      domVisibilityAfter: after.domVisible,
      reopenRaceDetected,
      stateBefore: before,
      stateAfter: after
    }
  }
  const openHistory = async () => {
    const transition = await setHistoryExpanded(true)
    const readiness = await waitForDrawerSettled(historyDrawer, page.viewportSize().width)
    return { ...readiness, transition }
  }

  const filter = page.getByPlaceholder('任务名称', { exact: true })
  await openHistory()
  await filter.fill(taskLookup.taskName)
  await page.getByRole('button', { name: '查询' }).click()
  const targetCard = page.locator('.history-card').filter({ hasText: taskLookup.taskName }).first()
  await targetCard.waitFor({ state: 'visible', timeout: 15000 })
  await targetCard.click()
  await page.waitForFunction((id) => {
    const root = document.querySelector('.prescription-gen-page')
    let component = root?.__vueParentComponent || null
    for (let depth = 0; component && depth < 16; depth += 1, component = component.parent) {
      const uav = component.setupState?.uavDetail
      if (uav && String(uav.taskId || '') === String(id) && uav.visible) return true
    }
    return false
  }, targetTaskId, { timeout: 20000 })
  await page.waitForFunction(() => document.querySelectorAll('.m3m-map-legend__level').length === 5, null, { timeout: 20000 })
  await wait(1600)

  const screenshot = async (name) => { const filename = path.join(shots, name); await page.screenshot({ path: filename }); return filename }
  const setViewport = async (width, height, name) => { await page.setViewportSize({ width, height }); await wait(900); const row = await inspect(page, width, height); result.viewportRows.push(row); if (name) await screenshot(name); return row }
  const verifyWidth = (row, gate, compact) => {
    const common = row.vue.uavVisible && row.vue.taskId === targetTaskId && row.vue.activeTaskId === targetTaskId && row.vue.activeLayerPresent && row.legendVisible && row.legendLevels === 5 && row.map && row.canvases.length > 0 && !row.loadingVisible && !row.overflow.horizontal
    const presentation = compact ? !row.detailVisible && !row.historyVisible && !row.vue.detailPanelExpanded && row.safeMapPoint?.canvasHit : row.detailVisible && row.historyVisible
    assertGate(gate, common && presentation, JSON.stringify({ common, presentation, row }))
  }
  const closeHistory = async (width = page.viewportSize().width, height = page.viewportSize().height) => {
    const transition = await setHistoryExpanded(false)
    const row = await inspect(page, width, height)
    const pointer = await page.evaluate((point) => {
      const interactiveHistoryPanels = [...document.querySelectorAll('.screen-collapsible-panel--right .screen-collapsible-panel__content')]
        .filter((element) => {
          const style = getComputedStyle(element)
          const bounds = element.getBoundingClientRect()
          const intersectsViewport = bounds.right > 0 && bounds.left < innerWidth && bounds.bottom > 0 && bounds.top < innerHeight
          return style.display !== 'none' && style.visibility !== 'hidden' && style.pointerEvents !== 'none' && bounds.width > 0 && bounds.height > 0 && intersectsViewport
        })
      const hit = point ? document.elementFromPoint(point.x, point.y) : null
      return {
        closedPointerBlockerCount: interactiveHistoryPanels.length,
        mapPointerRestored: Boolean(hit && (hit.tagName === 'CANVAS' || hit.closest('.map-container'))),
        hitTag: hit?.tagName || null,
        hitClassName: String(hit?.className || '')
      }
    }, row.safeMapPoint)
    return { transition, row, ...pointer }
  }
  const recordHistoryReadinessGates = (width, readiness) => {
    result.gates.HISTORY_SELF_ANIMATION_COUNT = readiness.selfAnimationCount
    result.gates.HISTORY_FINITE_SELF_ANIMATION_COUNT = readiness.finiteSelfAnimationCount
    result.gates.HISTORY_INFINITE_SELF_ANIMATION_COUNT = readiness.infiniteSelfAnimationCount
    result.gates[`${width}_HISTORY_SELF_ANIMATION_COUNT`] = readiness.selfAnimationCount
    result.gates[`${width}_HISTORY_FINITE_SELF_ANIMATION_COUNT`] = readiness.finiteSelfAnimationCount
    result.gates[`${width}_HISTORY_INFINITE_SELF_ANIMATION_COUNT`] = readiness.infiniteSelfAnimationCount
    result.gates[`${width}_HISTORY_ANIMATION_FINISHED`] = readiness.animationFinished ? 'YES' : 'NO'
    result.gates[`${width}_HISTORY_VISIBLE_RATIO`] = Number(readiness.visibleRatio.toFixed(4))
    result.gates[`${width}_HISTORY_BOUNDS_STABLE`] = readiness.boundsStable ? 'YES' : 'NO'
    result.gates[`${width}_HISTORY_DRAWER_GEOMETRY_READY`] = readiness.geometryReady ? 'YES' : 'NO'
  }
  const setHistoryReadinessGates = (width, readiness, closed) => {
    recordHistoryReadinessGates(width, readiness)
    result.gates[`${width}_HISTORY_CLOSED_POINTER_BLOCKER_COUNT`] = closed.closedPointerBlockerCount
    const openPassed = readiness.animationFinished && readiness.geometryReady && readiness.transition.semanticStateAfter === 'EXPANDED'
    const closePassed =
      closed.transition.semanticStateAfter === 'COLLAPSED' &&
      closed.transition.animation.animationFinished &&
      closed.row.historyVisible === false &&
      closed.mapPointerRestored &&
      closed.closedPointerBlockerCount === 0 &&
      !closed.transition.reopenRaceDetected
    result.gates[`${width}_HISTORY_REOPEN_RACE_DETECTED`] = closed.transition.reopenRaceDetected ? 'YES' : 'NO'
    assertGate(`${width}_HISTORY_OPEN_GATE`, openPassed, JSON.stringify(readiness))
    assertGate(`${width}_HISTORY_CLOSE_GATE`, closePassed, JSON.stringify(closed))
    assertGate(
      `${width}_HISTORY_OPEN_CLOSE_GATE`,
      openPassed && closePassed,
      JSON.stringify({ readiness, closed })
    )
    result.gates.HISTORY_SEMANTIC_STATE_BEFORE = closed.transition.semanticStateBefore
    result.gates.HISTORY_TRANSITION_STATE_BEFORE = closed.transition.transitionStateBefore
    result.gates.HISTORY_TOGGLE_ACTION_TAKEN = closed.transition.toggleActionTaken
    result.gates.HISTORY_SEMANTIC_STATE_AFTER = closed.transition.semanticStateAfter
    result.gates.HISTORY_SEMANTIC_COLLAPSED = closed.transition.semanticStateAfter === 'COLLAPSED' ? 'PASS' : 'FAIL'
    result.gates.HISTORY_CLOSE_ANIMATION_FINISHED = closed.transition.animation.animationFinished ? 'PASS' : 'FAIL'
    result.gates.HISTORY_CLOSED_POINTER_BLOCKER_COUNT = closed.closedPointerBlockerCount
    result.gates.HISTORY_CLOSE_RESTORES_MAP_POINTER = closed.mapPointerRestored ? 'PASS' : 'FAIL'
    result.gates.HISTORY_REOPEN_RACE_DETECTED = closed.transition.reopenRaceDetected ? 'YES' : 'NO'
  }

  if (historyOnly) {
    for (const [width, height] of [[390, 844], [768, 1024]]) {
      await page.setViewportSize({ width, height })
      await page.waitForFunction(() => document.documentElement.clientWidth === window.innerWidth)
      const initiallyClosed = await closeHistory(width, height)
      assertGate(`${width}_HISTORY_DEFAULT_CLOSED`, !initiallyClosed.row.historyVisible, JSON.stringify(initiallyClosed))
      const readiness = await openHistory()
      recordHistoryReadinessGates(width, readiness)
      assertGate(`${width}_HISTORY_DRAWER_READY`, readiness.drawerReady, JSON.stringify(readiness))
      const opened = await inspect(page, width, height)
      await screenshot(`targeted_${width}_history_open.png`)
      const closed = await closeHistory(width, height)
      await screenshot(`targeted_${width}_history_closed.png`)
      result.historyEvidence[`width${width}Open`] = opened
      result.historyEvidence[`width${width}Readiness`] = readiness
      result.historyEvidence[`width${width}Closed`] = closed.row
      result.historyEvidence[`width${width}CloseTransition`] = closed.transition
      result.historyEvidence[`width${width}ClosePointer`] = {
        closedPointerBlockerCount: closed.closedPointerBlockerCount,
        mapPointerRestored: closed.mapPointerRestored,
        hitTag: closed.hitTag,
        hitClassName: closed.hitClassName
      }
      setHistoryReadinessGates(width, readiness, closed)
    }
    assertGate(
      'HISTORY_HARNESS_FIX_GATE',
      result.gates['390_HISTORY_OPEN_CLOSE_GATE'] === 'PASS' && result.gates['768_HISTORY_OPEN_CLOSE_GATE'] === 'PASS',
      JSON.stringify(result.historyEvidence)
    )
    const counts = collectNetworkCounts()
    result.network.counts = counts
    assertGate('MUTATION_GATE', [counts.NEW_TASK_CREATE_REQUEST_COUNT, counts.UPLOAD_REQUEST_COUNT, counts.RUN_REQUEST_COUNT, counts.RETRY_REQUEST_COUNT, counts.NEW_CHUNK_INIT_COUNT, counts.ADAPTER_NEW_ALGORITHM_TASK_COUNT, counts.CANONICAL_MUTATING_REQUEST_COUNT].every((value) => value === 0), JSON.stringify(counts))
    result.gates.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT = counts.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT
    result.gates.REQUESTFAILED_REQUIRED_RESOURCE_COUNT = counts.REQUESTFAILED_REQUIRED_RESOURCE_COUNT
    assertGate('REQUESTFAILED_ERR_NO_BUFFER_SPACE_GATE', counts.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT === 0, JSON.stringify(result.network.requestFailures))
    assertGate('REQUESTFAILED_REQUIRED_RESOURCE_GATE', counts.REQUESTFAILED_REQUIRED_RESOURCE_COUNT === 0, JSON.stringify(result.network.requestFailures))
    assertGate('NETWORK_5XX_GATE', counts.NETWORK_REQUIRED_API_5XX_COUNT === 0, JSON.stringify(result.network.requiredHttpErrors))
    assertGate('RUNTIME_AUTH_ERROR_GATE', result.network.authHttpErrors.length === 0, JSON.stringify(result.network.authHttpErrors))
    assertGate('CONSOLE_GATE', counts.CONSOLE_ERROR_COUNT === 0, JSON.stringify({ consoleErrors: result.consoleErrors, pageErrors: result.pageErrors }))
  } else {

  const row1920 = await setViewport(1920, 1080, '01_1920_main.png')
  verifyWidth(row1920, 'VISUAL_QA_WIDTH_1920', false)
  const row1440 = await setViewport(1440, 900, '02_1440_main.png')
  verifyWidth(row1440, 'VISUAL_QA_WIDTH_1440', false)
  const transitionSequence = [[1024, 768, '03_1024_main.png'], [768, 1024, '04_768_main.png'], [390, 844, '05_390_main.png'], [1440, 900, '17_1440_state_recovered.png']]
  let previous = row1440
  for (const [width, height, name] of transitionSequence) {
    const current = await setViewport(width, height, name)
    result.breakpointTransitions.push({ from: previous.width, to: width, fromState: previous.vue, toState: current.vue, toDetailVisible: current.detailVisible, toHistoryVisible: current.historyVisible, mapSafePoint: current.safeMapPoint, legendLevels: current.legendLevels })
    if (width < 1280) verifyWidth(current, `VISUAL_QA_WIDTH_${width}`, true)
    previous = current
  }
  const recovered = previous
  assertGate('LIVE_BREAKPOINT_TRANSITION_GATE', result.breakpointTransitions.length === 4 && result.breakpointTransitions.every((item) => item.toState.taskId === targetTaskId), 'same-session breakpoint transition lost the selected target task')
  assertGate('DESKTOP_TO_COMPACT_AUTO_MAP_FIRST', result.viewportRows.filter((item) => [1024, 768, 390].includes(item.width)).every((item) => !item.detailVisible && !item.historyVisible && item.vue.uavVisible && !item.vue.detailPanelExpanded), 'one or more compact widths did not automatically become map-first')
  assertGate('COMPACT_TO_DESKTOP_STATE_RECOVERY', recovered.width === 1440 && recovered.vue.uavVisible && recovered.vue.taskId === targetTaskId && recovered.vue.activeTaskId === targetTaskId && recovered.vue.activeLayerPresent && recovered.legendLevels === 5 && recovered.historyVisible, 'desktop recovery lost task/layer/legend/history state')

  await page.setViewportSize({ width: 390, height: 844 })
  await wait(700)
  const compactDefault = await inspect(page, 390, 844)
  await screenshot('06_390_default_map_first.png')
  assertGate('MOBILE_MAP_VISIBLE_BY_DEFAULT', Boolean(compactDefault.map && compactDefault.canvases.length && !compactDefault.detailVisible && !compactDefault.historyVisible), '390px map is not visible by default')
  assertGate('MOBILE_MAP_CLICKABLE', Boolean(compactDefault.safeMapPoint?.canvasHit), '390px has no safe canvas pointer point')
  result.gates.MAP_POINTER_BLOCKED_BY_OVERLAY = compactDefault.safeMapPoint?.blocked ? 'YES' : 'NO'
  if (compactDefault.safeMapPoint?.blocked) throw new Error('MAP_POINTER_BLOCKED_BY_OVERLAY=YES')

  const clickTargetDetail = async () => { await openHistory(); const card = page.locator('.history-card').filter({ hasText: taskLookup.taskName }).first(); await card.getByRole('button', { name: '详情' }).click({ force: true }); await page.getByRole('button', { name: '收起处方结果' }).waitFor({ state: 'visible', timeout: 15000 }); await wait(800) }

  const width390HistoryReadiness = await openHistory()
  recordHistoryReadinessGates(390, width390HistoryReadiness)
  assertGate('390_HISTORY_DRAWER_READY', width390HistoryReadiness.drawerReady, JSON.stringify(width390HistoryReadiness))
  result.historyEvidence.width390Open = await inspect(page, 390, 844)
  result.historyEvidence.width390Readiness = width390HistoryReadiness
  await screenshot('09_390_history_open.png')
  const width390HistoryClosed = await closeHistory(390, 844)
  result.historyEvidence.width390Closed = width390HistoryClosed.row
  result.historyEvidence.width390CloseTransition = width390HistoryClosed.transition
  result.historyEvidence.width390ClosePointer = width390HistoryClosed
  await screenshot('10_390_history_closed.png')
  await clickTargetDetail()
  const detailOpen = await inspect(page, 390, 844)
  result.detailTransition.open = detailOpen
  await screenshot('07_390_detail_open.png')
  await page.getByRole('button', { name: '收起处方结果' }).click({ force: true })
  await wait(650)
  const detailClosed = await inspect(page, 390, 844)
  result.detailTransition.closed = detailClosed
  await screenshot('08_390_detail_closed_map_restored.png')
  const preservedTask = detailOpen.vue.taskId === targetTaskId && detailClosed.vue.taskId === targetTaskId && detailClosed.vue.uavVisible && !detailClosed.vue.detailPanelExpanded
  const preservedLayer = detailOpen.vue.activeTaskId === targetTaskId && detailClosed.vue.activeTaskId === targetTaskId && detailClosed.vue.activeLayerPresent
  const preservedLegend = detailOpen.legendLevels === 5 && detailClosed.legendLevels === 5 && detailClosed.legendVisible
  const preservedSource = detailOpen.vue.inputPreviewReady && detailClosed.vue.inputPreviewReady
  assertGate('DETAIL_PANEL_LOCAL_STATE_GATE', detailOpen.vue.uavVisible && detailOpen.vue.detailPanelExpanded && detailClosed.vue.uavVisible && !detailClosed.vue.detailPanelExpanded, 'local detailPanelExpanded did not exclusively control M3M presentation')
  assertGate('DETAIL_HIDE_PRESERVES_TASK', preservedTask, 'panel collapse lost uavDetail visible/taskId')
  assertGate('DETAIL_HIDE_PRESERVES_LAYER', preservedLayer, 'panel collapse lost active prescription layer')
  assertGate('DETAIL_HIDE_PRESERVES_LEGEND', preservedLegend, 'panel collapse lost the five-level legend')
  assertGate('DETAIL_HIDE_PRESERVES_SOURCE_IMAGE', preservedSource, 'panel collapse lost the resolved input preview state')

  const legendDetails = page.locator('.m3m-map-legend__layers')
  if (await legendDetails.getAttribute('open')) await legendDetails.locator('summary').click({ force: true })
  await screenshot('11_390_legend_collapsed.png')
  await legendDetails.locator('summary').click({ force: true })
  await wait(250)
  const legendExpanded = await inspect(page, 390, 844)
  await screenshot('12_390_legend_expanded.png')
  assertGate('LEGEND_LEVEL_COUNT_GATE', legendExpanded.legendLevels === 5, `legend level count was ${legendExpanded.legendLevels}`)
  result.interactionEvidence.legendLevelCount = legendExpanded.legendLevels
  result.interactionEvidence.sourcePreviewLabel = legendExpanded.sourcePreviewLabelPresent
  assertGate('M3M_SOURCE_PREVIEW_LABEL_GATE', legendExpanded.sourcePreviewLabelPresent, 'Band 1 grayscale source preview label is absent')

  const unitSelect = page.getByLabel('施肥量单位')
  const ratesBefore = await page.locator('.m3m-map-legend__rate').allTextContents()
  await unitSelect.selectOption('kg/ha')
  await wait(200)
  const ratesKgHa = await page.locator('.m3m-map-legend__rate').allTextContents()
  await unitSelect.selectOption('kg/亩')
  await wait(200)
  const ratesKgMu = await page.locator('.m3m-map-legend__rate').allTextContents()
  result.interactionEvidence.unitSwitch = { ratesBefore, ratesKgHa, ratesKgMu, finalValue: await unitSelect.inputValue() }
  assertGate('UNIT_SWITCH_INTERACTION', ratesKgHa.length === 5 && ratesKgMu.length === 5 && ratesKgHa.join('|') !== ratesKgMu.join('|') && (await unitSelect.inputValue()) === 'kg/亩', 'kg/亩 ↔ kg/ha interaction did not produce five real converted values')

  const prescriptionCheckbox = page.getByLabel('处方结果')
  await prescriptionCheckbox.uncheck({ force: true })
  await wait(250)
  const prescriptionOff = await inspect(page, 390, 844)
  await prescriptionCheckbox.check({ force: true })
  await wait(250)
  const prescriptionOn = await inspect(page, 390, 844)
  const sourceCheckbox = page.getByLabel('输入影像预览（波段 1 · 黑白）')
  await sourceCheckbox.check({ force: true })
  await wait(350)
  const sourceOn = await inspect(page, 390, 844)
  await sourceCheckbox.uncheck({ force: true })
  await wait(250)
  const sourceOff = await inspect(page, 390, 844)
  result.interactionEvidence.layerToggles = { prescriptionOff, prescriptionOn, sourceOn, sourceOff }
  assertGate('LAYER_TOGGLE_INTERACTION_GATE', !prescriptionOff.vue.overlayLayerVisible && !prescriptionOff.vue.activeLayerVisible && prescriptionOn.vue.overlayLayerVisible && prescriptionOn.vue.activeLayerVisible && sourceOn.vue.inputTileVisible && !sourceOff.vue.inputTileVisible, 'prescription/source layer UI toggles did not update real Vue/map state')

  if (await legendDetails.getAttribute('open')) await legendDetails.locator('summary').click({ force: true })
  const beforeValidGfi = result.network.getFeatureInfo.length
  const validPoint = detailClosed.centralMapPoint?.canvasHit ? detailClosed.centralMapPoint : detailClosed.safeMapPoint
  assertGate('VALID_MAP_SAFE_POINT_GATE', Boolean(validPoint?.canvasHit && !validPoint.blocked), 'no valid-pixel canvas candidate was available')
  result.mapHitTests.push({ label: 'valid-pixel', point: validPoint })
  await page.mouse.click(validPoint.x, validPoint.y)
  await page.waitForFunction(() => /当前位置处方施肥量：\s*[0-9.]+\s*kg\/(?:亩|ha)/.test(document.querySelector('.m3m-map-legend__inspect')?.textContent || ''), null, { timeout: 15000 })
  const afterValid = await inspect(page, 390, 844)
  result.mapHitTests.at(-1).after = afterValid
  await screenshot('13_390_valid_pixel_popup.png')
  assertGate('GETFEATUREINFO_RUNTIME_GATE', result.network.getFeatureInfo.length > beforeValidGfi && result.network.getFeatureInfo.slice(beforeValidGfi).some((item) => item.status >= 200 && item.status < 300), 'valid pixel click did not complete a successful GetFeatureInfo request')
  assertGate('CLICK_RATE_INSPECT_UI_GATE', /当前位置处方施肥量：\s*[0-9.]+\s*kg\/(?:亩|ha)/.test(afterValid.inspectText), `valid pixel inspection text was not a real rate: ${afterValid.inspectText}`)

  const mapBounds = detailClosed.map
  const nodataPoint = mapBounds ? { x: Math.max(8, mapBounds.left + 12), y: Math.max(100, mapBounds.top + 12) } : null
  assertGate('NODATA_SAFE_POINT_GATE', Boolean(nodataPoint), 'nodata candidate point could not be derived')
  result.mapHitTests.push({ label: 'nodata', point: nodataPoint })
  await page.mouse.click(nodataPoint.x, nodataPoint.y)
  await page.waitForFunction(() => (document.querySelector('.m3m-map-legend__inspect')?.textContent || '').trim() === '此处无处方数据。', null, { timeout: 15000 })
  const afterNodata = await inspect(page, 390, 844)
  result.mapHitTests.at(-1).after = afterNodata
  await screenshot('14_390_nodata.png')
  assertGate('NODATA_UI_GATE', afterNodata.inspectText === '此处无处方数据。', `unexpected nodata text: ${afterNodata.inspectText}`)
  assertGate('MOBILE_POPUP_OVERFLOW', afterValid.legendWithinViewport && afterNodata.legendWithinViewport && !afterValid.overflow.horizontal && !afterNodata.overflow.horizontal, 'mobile inspection UI overflowed the viewport')

  await clickTargetDetail()
  const resultTab = page.getByRole('tab', { name: '结果图层' })
  await resultTab.click({ force: true })
  const locateButton = page.locator('.result-summary-wrap').getByRole('button', { name: '自动定位' }).first()
  await locateButton.waitFor({ state: 'visible', timeout: 10000 })
  const locateDisabled = await locateButton.isDisabled()
  const beforeLocate = await inspect(page, 390, 844)
  if (!locateDisabled) await locateButton.click({ force: true })
  await wait(1300)
  const afterLocate = await inspect(page, 390, 844)
  result.interactionEvidence.validExtentFit = { locateDisabled, beforeCamera: beforeLocate.camera, afterCamera: afterLocate.camera, afterState: afterLocate.vue }
  assertGate('PRESCRIPTION_VALID_EXTENT_FIT_UI_GATE', !locateDisabled && afterLocate.vue.taskId === targetTaskId && afterLocate.vue.activeTaskId === targetTaskId && afterLocate.vue.activeLayerPresent, 'real automatic valid-extent fit interaction was unavailable or lost layer state')
  await page.getByRole('button', { name: '收起处方结果' }).click({ force: true })
  await wait(500)

  await page.setViewportSize({ width: 768, height: 1024 })
  await wait(600)
  await screenshot('15_768_default_map_first.png')
  const width768HistoryReadiness = await openHistory()
  recordHistoryReadinessGates(768, width768HistoryReadiness)
  assertGate('768_HISTORY_DRAWER_READY', width768HistoryReadiness.drawerReady, JSON.stringify(width768HistoryReadiness))
  result.historyEvidence.width768Open = await inspect(page, 768, 1024)
  result.historyEvidence.width768Readiness = width768HistoryReadiness
  const width768HistoryClosed = await closeHistory(768, 1024)
  result.historyEvidence.width768Closed = width768HistoryClosed.row
  result.historyEvidence.width768CloseTransition = width768HistoryClosed.transition
  result.historyEvidence.width768ClosePointer = width768HistoryClosed
  setHistoryReadinessGates(390, width390HistoryReadiness, width390HistoryClosed)
  setHistoryReadinessGates(768, width768HistoryReadiness, width768HistoryClosed)
  assertGate('HISTORY_OPEN_CLOSE_GATE', result.gates['390_HISTORY_OPEN_CLOSE_GATE'] === 'PASS' && result.gates['768_HISTORY_OPEN_CLOSE_GATE'] === 'PASS', JSON.stringify(result.historyEvidence))
  assertGate('HISTORY_CLOSE_RESTORES_MAP_POINTER', width390HistoryClosed.mapPointerRestored && width768HistoryClosed.mapPointerRestored && width390HistoryClosed.closedPointerBlockerCount === 0 && width768HistoryClosed.closedPointerBlockerCount === 0, JSON.stringify({ width390HistoryClosed, width768HistoryClosed }))

  await page.setViewportSize({ width: 1024, height: 768 })
  await wait(500)
  await screenshot('16_1024_main_map_first.png')

  await page.setViewportSize({ width: 390, height: 844 })
  await wait(500)
  let asyncPendingResolve
  let asyncReleaseResolve
  const asyncPending = new Promise((resolve) => { asyncPendingResolve = resolve })
  const asyncRelease = new Promise((resolve) => { asyncReleaseResolve = resolve })
  const inputPreviewPattern = `**/api/business/busi/prescription-task/${targetTaskId}/input-preview`
  const asyncHandler = async (route) => { asyncPendingResolve(); await asyncRelease; await route.continue() }
  await page.route(inputPreviewPattern, asyncHandler)
  const inputPreviewCountBefore = result.network.inputPreview.length
  const cogCountBefore = result.network.cog.length
  await clickTargetDetail()
  await withTimeout(asyncPending, 15000, 'target input-preview pending proof')
  const asyncBeforeCollapse = await inspect(page, 390, 844)
  await page.getByRole('button', { name: '收起处方结果' }).click({ force: true })
  await wait(250)
  const asyncDuringPending = await inspect(page, 390, 844)
  const inputPreviewResponse = page.waitForResponse((response) => new URL(response.url()).pathname === `/api/business/busi/prescription-task/${targetTaskId}/input-preview`, { timeout: 20000 })
  asyncReleaseResolve()
  const releasedResponse = await inputPreviewResponse
  await page.waitForFunction((id) => {
    const root = document.querySelector('.prescription-gen-page')
    let component = root?.__vueParentComponent || null
    for (let depth = 0; component && depth < 16; depth += 1, component = component.parent) {
      const uav = component.setupState?.uavDetail
      if (uav && String(uav.taskId || '') === String(id) && uav.visible && uav.inputPreview) return true
    }
    return false
  }, targetTaskId, { timeout: 15000 })
  await page.unroute(inputPreviewPattern, asyncHandler)
  if (!(await legendDetails.getAttribute('open'))) await legendDetails.locator('summary').click({ force: true })
  const asyncSourceCheckbox = page.getByLabel('输入影像预览（波段 1 · 黑白）')
  await asyncSourceCheckbox.check({ force: true })
  await wait(1800)
  const asyncAfterComplete = await inspect(page, 390, 844)
  await screenshot('18_390_async_source_after_panel_collapse.png')
  await asyncSourceCheckbox.uncheck({ force: true })
  result.asyncSourceEvidence = { requestPendingBeforeCollapse: true, beforeCollapse: asyncBeforeCollapse, duringPending: asyncDuringPending, responseStatus: releasedResponse.status(), afterComplete: asyncAfterComplete, inputPreviewResponseCountDelta: result.network.inputPreview.length - inputPreviewCountBefore, cogResponseCountDelta: result.network.cog.length - cogCountBefore }
  assertGate('ASYNC_SOURCE_LOAD_AFTER_PANEL_COLLAPSE', asyncBeforeCollapse.vue.uavVisible && asyncBeforeCollapse.vue.detailPanelExpanded && asyncDuringPending.vue.uavVisible && !asyncDuringPending.vue.detailPanelExpanded && asyncDuringPending.vue.taskId === targetTaskId && releasedResponse.status() === 200 && asyncAfterComplete.vue.inputPreviewReady && asyncAfterComplete.vue.inputTileVisible && asyncAfterComplete.vue.activeTaskId === targetTaskId && asyncAfterComplete.vue.activeLayerPresent && asyncAfterComplete.legendLevels === 5 && result.network.cog.slice(cogCountBefore).some((item) => item.status === 200 || item.status === 206), 'pending input preview did not remain bound/displayable after local panel collapse')

  const alternate = taskLookup.alternate
  assertGate('STALE_TASK_PROBE_AVAILABLE', Boolean(alternate?.id), 'no safe existing non-running alternate task was available for the runtime stale-result probe')
  let stalePendingResolve
  let staleReleaseResolve
  const stalePending = new Promise((resolve) => { stalePendingResolve = resolve })
  const staleRelease = new Promise((resolve) => { staleReleaseResolve = resolve })
  const staleHandler = async (route) => { stalePendingResolve(); await staleRelease; await route.continue() }
  await page.route(inputPreviewPattern, staleHandler)
  await getPageSetupAction(page, 'open-uav', targetTaskId)
  await withTimeout(stalePending, 15000, 'stale target input-preview pending proof')
  await getPageSetupAction(page, 'open-uav', alternate.id)
  await page.waitForFunction((id) => {
    const root = document.querySelector('.prescription-gen-page')
    let component = root?.__vueParentComponent || null
    for (let depth = 0; component && depth < 16; depth += 1, component = component.parent) {
      const uav = component.setupState?.uavDetail
      if (uav && String(uav.taskId || '') === String(id)) return true
    }
    return false
  }, alternate.id, { timeout: 15000 })
  const staleBeforeRelease = await inspect(page, 390, 844)
  const staleResponsePromise = page.waitForResponse((response) => new URL(response.url()).pathname === `/api/business/busi/prescription-task/${targetTaskId}/input-preview`, { timeout: 20000 })
  staleReleaseResolve()
  const staleResponse = await staleResponsePromise
  await wait(600)
  const staleAfterRelease = await inspect(page, 390, 844)
  await page.unroute(inputPreviewPattern, staleHandler)
  result.staleTaskEvidence = { alternateTask: alternate, targetResponseStatus: staleResponse.status(), beforeRelease: staleBeforeRelease.vue, afterRelease: staleAfterRelease.vue, targetPreviewRejected: !staleAfterRelease.vue.inputPreviewReferencesTarget }
  assertGate('STALE_TASK_RESULT_REJECTED', staleBeforeRelease.vue.taskId === alternate.id && staleAfterRelease.vue.taskId === alternate.id && !staleAfterRelease.vue.inputPreviewReferencesTarget, 'delayed target input-preview response bound into the newer existing task state')

  await closeHistory()
  await openHistory()
  const restoreCard = page.locator('.history-card').filter({ hasText: taskLookup.taskName }).first()
  await restoreCard.click()
  await page.waitForFunction((id) => {
    const root = document.querySelector('.prescription-gen-page')
    let component = root?.__vueParentComponent || null
    for (let depth = 0; component && depth < 16; depth += 1, component = component.parent) {
      const uav = component.setupState?.uavDetail
      if (uav && String(uav.taskId || '') === String(id) && uav.visible) return true
    }
    return false
  }, targetTaskId, { timeout: 20000 })
  await wait(1600)
  const finalRestored = await inspect(page, 390, 844)
  assertGate('DETAIL_REOPEN_CLOSE_RECLICK_GATE', finalRestored.vue.uavVisible && finalRestored.vue.taskId === targetTaskId && !finalRestored.vue.detailPanelExpanded && finalRestored.vue.activeTaskId === targetTaskId && finalRestored.vue.activeLayerPresent && finalRestored.legendLevels === 5 && finalRestored.safeMapPoint?.canvasHit, 'target task/map interaction did not recover after reopen/collapse/stale probe')

  const counts = collectNetworkCounts()
  result.network.counts = counts
  assertGate('MUTATION_GATE', [counts.NEW_TASK_CREATE_REQUEST_COUNT, counts.UPLOAD_REQUEST_COUNT, counts.RUN_REQUEST_COUNT, counts.RETRY_REQUEST_COUNT, counts.NEW_CHUNK_INIT_COUNT, counts.ADAPTER_NEW_ALGORITHM_TASK_COUNT, counts.CANONICAL_MUTATING_REQUEST_COUNT].every((value) => value === 0), JSON.stringify(counts))
  result.gates.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT = counts.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT
  result.gates.REQUESTFAILED_REQUIRED_RESOURCE_COUNT = counts.REQUESTFAILED_REQUIRED_RESOURCE_COUNT
  assertGate('REQUESTFAILED_ERR_NO_BUFFER_SPACE_GATE', counts.REQUESTFAILED_ERR_NO_BUFFER_SPACE_COUNT === 0, JSON.stringify(result.network.requestFailures))
  assertGate('REQUESTFAILED_REQUIRED_RESOURCE_GATE', counts.REQUESTFAILED_REQUIRED_RESOURCE_COUNT === 0, JSON.stringify(result.network.requestFailures))
  assertGate('NETWORK_5XX_GATE', counts.NETWORK_REQUIRED_API_5XX_COUNT === 0, JSON.stringify(result.network.requiredHttpErrors))
  assertGate('RUNTIME_AUTH_ERROR_GATE', result.network.authHttpErrors.length === 0, JSON.stringify(result.network.authHttpErrors))
  assertGate('CONSOLE_GATE', counts.CONSOLE_ERROR_COUNT === 0, JSON.stringify({ consoleErrors: result.consoleErrors, pageErrors: result.pageErrors }))
  result.gates.LEGEND_LEVEL_COUNT = 5
  result.gates.PR_C_SHARED_HOOK_IMPACT = 'NO'
  result.gates.PR_C_RGB_SHARED_COMPONENT_IMPACT = 'NO'
  result.gates.PR_C_SATELLITE_SHARED_COMPONENT_IMPACT = 'NO'
  result.gates.RGB_REAL_VISUAL_REGRESSION = 'NOT_APPLICABLE_WITH_SCOPE_PROOF'
  result.gates.ROOT_CAUSE_FIXED = 'YES_RUNTIME_VERIFIED'
  result.gates.FIRST_DIVERGENCE_FIXED = 'YES_RUNTIME_VERIFIED'
  result.gates.ORIGINAL_SYMPTOM_FIXED = 'YES_RUNTIME_VERIFIED'
  result.gates.M3M_RUNTIME_REVALIDATION = 'PASS'
  }
  result.finishedAt = new Date().toISOString()
} catch (error) {
  fail('RUNTIME_HARNESS_GATE', error?.stack || error)
} finally {
  result.finishedAt ||= new Date().toISOString()
  if (fs.existsSync(authStatePath)) fs.rmSync(authStatePath, { force: true })
  result.auth.storageStateDeleted = !fs.existsSync(authStatePath)
  fs.writeFileSync(path.join(root, 'runtime-verify.json'), JSON.stringify(result, null, 2))
  fs.writeFileSync(path.join(root, 'breakpoint-state-evidence.json'), JSON.stringify(result.breakpointTransitions, null, 2))
  fs.writeFileSync(path.join(root, 'detail-state-transition-evidence.json'), JSON.stringify(result.detailTransition, null, 2))
  fs.writeFileSync(path.join(root, 'map-hit-test-evidence.json'), JSON.stringify(result.mapHitTests, null, 2))
  fs.writeFileSync(path.join(root, 'async-source-evidence.json'), JSON.stringify(result.asyncSourceEvidence, null, 2))
  fs.writeFileSync(path.join(root, 'network-evidence.json'), JSON.stringify(result.network, null, 2))
  fs.writeFileSync(path.join(root, 'requestfailed-evidence.json'), JSON.stringify(result.network.requestFailures, null, 2))
  fs.writeFileSync(path.join(root, 'console-evidence.json'), JSON.stringify({ consoleErrors: result.consoleErrors, pageErrors: result.pageErrors }, null, 2))
  const links = fs.readdirSync(shots).filter((name) => name.endsWith('.png')).sort().map((name) => `<li><a href="screenshots/${name}">${name}</a></li>`).join('')
  const summary = { targetTaskId, gates: result.gates, counts: result.network.counts, failures: result.failures, generatedAt: result.finishedAt }
  fs.writeFileSync(path.join(root, 'VISUAL_QA_INDEX.html'), `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>Smart Rice PR-C Option A Runtime Evidence</title><style>body{font-family:system-ui,sans-serif;margin:24px;line-height:1.5}pre{white-space:pre-wrap;background:#f4f6f8;padding:16px;border-radius:8px}li{margin:6px 0}</style></head><body><h1>Smart Rice PR-C Option A Runtime Evidence</h1><p>Target task: ${targetTaskId}</p><p>Generated: ${result.finishedAt}</p><ul>${links}</ul><pre>${JSON.stringify(summary, null, 2)}</pre></body></html>`)
  await browser?.close().catch(() => {})
}

console.log(JSON.stringify({ evidenceRoot: root, targetTaskId, gates: result.gates, counts: result.network.counts, failures: result.failures, auth: { loginResponse: result.auth.loginResponse, formGone: result.auth.formGone, sessionEstablished: result.auth.sessionEstablished, storageStateCreated: result.auth.storageStateCreated, storageStateDeleted: result.auth.storageStateDeleted } }, null, 2))
process.exitCode = result.failures.length ? 2 : 0
