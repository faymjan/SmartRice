/**
 * busi 产物/预览/瓦片 URL 契约（纯函数，便于单测）。
 */
const BUSI_BASE = '/business/busi/prescription-task'

export function busiArtifactUrl(taskId: string, suffix: string): string {
  const id = encodeURIComponent(String(taskId))
  const path = suffix.startsWith('/') ? suffix : `/${suffix}`
  return `${BUSI_BASE}/${id}${path}`
}

export function assertBusiArtifactContract(taskId: string) {
  const paths = {
    inputPreview: busiArtifactUrl(taskId, 'input-preview'),
    inputCog: busiArtifactUrl(taskId, 'input/cog'),
    downloadTif: busiArtifactUrl(taskId, 'download/tif'),
    downloadZip: busiArtifactUrl(taskId, 'download/zip'),
    downloadPdf: busiArtifactUrl(taskId, 'download/pdf'),
    downloadOverlay: busiArtifactUrl(taskId, 'download/overlay'),
    downloadArtifact: busiArtifactUrl(taskId, 'download/artifact/analysis_report_rgb.pdf'),
    tifUrl: busiArtifactUrl(taskId, 'download/tif-url'),
    zipUrl: busiArtifactUrl(taskId, 'download/zip-url'),
    renderTilesMeta: busiArtifactUrl(taskId, 'render-tiles/meta'),
    renderTile: busiArtifactUrl(taskId, 'render-tiles/3/1/2.png')
  }
  for (const [name, url] of Object.entries(paths)) {
    if (!url.startsWith(`${BUSI_BASE}/`)) {
      throw new Error(`${name} prefix mismatch: ${url}`)
    }
    if (url.includes('/business/prescription-task/')) {
      throw new Error(`${name} must not use legacy prefix: ${url}`)
    }
  }
  return paths
}
