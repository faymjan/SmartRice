# 全域稻情图例 Ownership V4

唯一专题选择器是全域稻情面板中的年度专题列表；唯一图例位于同一面板，随面板整体收起。数字稻田不再拥有图例组件、折叠容器、选择状态、图层管理器或专题切换事件。地图工具和田块业务组件保持独立。

图例复用 `ScreenSidePanelShell` 的深色半透明背景、青蓝细边框、模块标题及分隔线，只呈现标题、单位、四级矩形色块和范围。不显示 GeoServer PNG、旧指标下拉框、单独图例开关或“专题信息”卡。来源、阶段和时间仍保留在后端产品 metadata 中。

V4 将矩形色块从 38×18 放大至 48×22 CSS px，范围文字从 13 调至 14 px，专题标题 15 px、模块标题 16 px。仅使用删除专题信息后释放的空间，不增加图例开关。1920×1080、1440×900、390×844 的浏览器门禁必须在 panel scrollTop=0 时验证整个图例落在面板及视口内，不能用滚动后的截图代替。

## 数据与样式

`scripts/paddy_legend_contract.py` 是图例和 SLD 的共同生成器；`deploy/paddy/manifest.json` 保存 16 项结构化 `legend`、来源摘要和样式 SHA256。后端校验四级有序连续区间后返回 `legend_title`、`legend_unit`、`legend_classes` 和 `break_provenance`，前端不自行推算断点或颜色。

2024 采用学校 `上海.pptx` 的确切范围与四个指标族的指定颜色。2025/2026 没有已提供的权威断点，因此采用真实单波段栅格的最近邻空间采样（最大 1024×1024）25%、50%、75% 分位数，保留两位小数，标记 `DERIVED_FROM_RASTER`。仅排除源 NoData 和非有限值，原始零值保留；不改 TIFF。

区间边界没有重叠：第一档 `<a`，第二档 `[a,b)`，第三档 `[b,c]`，第四档 `>c`。PPT 展示文案保持原样。SLD 使用四条不透明的离散 `ColorMapEntry`；第三档上界使用下一个可表示浮点数，实现 PPT 最后一档严格大于的语义。NoData 由原始 coverage 的有效像素掩码保留。

参考：[GeoServer 离散栅格颜色说明](https://docs.geoserver.org/main/en/user/styling/sld/cookbook/rasters/)。不能用渐变色或颜色插值替代四级区间。地图 GetMap 和服务 GetLegendGraphic 都显式使用注册表的样式名。

## 校验与本地应用

显示数字统一采用十进制 ROUND_HALF_UP，最多一位小数、优先整数、去掉尾随 `.0`（例如 60.05 → 60.1）。只格式化标签，不修改原始断点、栅格值或 NoData。技术 NoData metadata 不生成业务图例类别；后端和前端均拒绝非数字范围或多位小数的图例标签。

```text
python -m unittest discover -s scripts -p test_paddy_legend_contract.py -v
python -m unittest discover -s deploy -p test_production_artifacts.py -v
python deploy/validate-production-artifacts.py
```

`apply-paddy-legend-local.py` 仅访问固定 loopback GeoServer/PostgreSQL。应用前检查 16 项源文件摘要并备份样式及 registry；每项检查真实 GetMap、GetLegendGraphic、原生栅格窗口的逐像素颜色/断点和 NoData。全部通过后才事务提交 registry。失败回滚样式和数据库，备份留在新建 `.runtime` 证据目录。不会改变 coverage store、田块 geometry 或生产服务。

运行时 API、16 项逐项浏览器切换、115 个田块实际点击、1920/1440/390 截图及折叠行为仍必须独立验收；代码/SLD 合同测试不能替代视觉门禁。

正式可重复浏览器脚本位于 `scripts/qa/paddy-legend-browser.mjs`，其 PowerShell 包装器从指定凭据根读取既有 DPAPI QA 凭据，只向真实 loopback 应用登录，截图/矩阵/田块点击/网络摘要写入 `.runtime`。不使用 mock 或静态页面。

补充快速切页验收发现数字稻田 intro 的异步 tilesLoaded 轮询可能在 Viewer 销毁后继续访问 scene。现于卸载时失效 route-entry，并在每个异步恢复边界先检查 isDestroyed；地形异步加载同样保护 Viewer。不会改变田块几何或正常开场相机行为。失败证据保留，不将其算作通过轮次。

当 root 和 worktree 同时运行本地后端时，QA 使用 `SMART_RICE_START_LOCAL_SECURE.ps1 -Component Backend -BackendPort 12654 -IsolateProjectClasspath`。此模式编译当前 worktree，直接加载当前 worktree 的四个模块 classes，不安装/加载共享 Maven 缓存中的项目 JAR，避免另一个本地启动替换 JAR 后使正在运行的 QA 类加载失效。第三方依赖仍由 Maven 解析；secret map 和 QA Redis 隔离不变。

## 三年名称与单位

16 项专题保留原 semantic key、TIFF、技术图层名和断点，只统一正式显示合同：籽粒产量（公斤/亩）、籽粒蛋白质含量（%）、{生育期}叶面积指数（m²/m²）、{生育期}叶片氮积累量（kg/ha）。生育期使用分蘖期、拔节期、孕穗期完整中文；Filling 仅保留在来源和阶段 metadata。2024 `grainQuality` 技术键不变，显示为籽粒蛋白质含量。

学校 PPT 的 LNA、Yield 图面分别明确 kg/ha、公斤/亩；LAI 图面未标单位，UI 按面积比定义显示 m²/m²，不能显示“无量纲”。GPC 沿用现有来源/registry 的 %。这些是显示规范化，不执行数值单位换算。

`scripts/sync-paddy-display-local.py` 默认 dry-run，仅连接 loopback PostgreSQL。`--apply` 前校验全部 16 条唯一记录、允许的旧单位别名、技术图层/样式名及原有图例断点，保存完整 before/after metadata 到新的 `.runtime` evidence 目录，再事务更新 displayLabel/unit/legend title/unit。发现未知单位或技术合同差异即拒绝，不改变 raster、坐标、样本或算法；生产不使用本地应用状态。

田块弹窗保留真实样本/坐标及业务操作，以紧凑半透明容器呈现；空值不渲染，重复名称不占位。浏览器合同额外覆盖三档视口的中心/左右边缘 9 个实际鼠标点击样本、遮挡/容纳、180ms 动画与 reduced-motion。完整 115 点击和 16 专题验收仍独立执行。

## Production Readiness（状态不变）

更新的 production manifest/SLD 不继承本地 `ACTIVE_VERIFIED`，生产状态仍是 `SOURCE_DATA_REQUIRED`。Compose、Caddy 和产物静态校验不能替代真实生产镜像、权限/持久化、对象访问、备份恢复、healthcheck、algorithm runtime 证据。没有这些新证据时，`PRODUCTION_ARTIFACT_GATE` 和 `PRODUCTION_READINESS_GATE` 继续 `BLOCKED`，`READY_TO_DEPLOY=NO`。本轮不部署、不触碰生产。
