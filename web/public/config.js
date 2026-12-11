/**
 * 运行时配置（部署后可改，无需重新打包前端）。
 * 在 index.html 中于 main 之前加载；业务侧通过 src/plugins/settings.ts 读取。
 */
window.__APP_CONFIG__ = {
  /** RGB 处方：选文件后本地解析空间范围 */
  prescriptionRgb: {
    /** whitebox-wasm 允许的最大文件（字节），默认 2048MB */
    extentWhiteboxMaxBytes: 2147483648,
    /** geotiff.js 兜底允许的最大文件（字节），默认 128MB */
    extentGeotiffMaxBytes: 134217728,
    /** 头/尾 IFD 探测单次读取上限（字节），默认 8MB；Pix4D 等尾 IFD 元数据区通常 <1MB */
    extentHeaderProbeMaxBytes: 8388608
  }
}
