# 全域稻情 16 图本地接入

年度目录保持 2024=6、2025=4、2026=6。2026 的产品名称来自学校 GeoTIFF 文件和用户确认的语义映射；前端不构造年份乘指标矩阵。采集时间可保留在 provenance 中，但不再影响产品可用性或要求在 UI 展示。

## 本地执行

复用 `scripts/start-geoserver-local.ps1` 管理的 GeoServer 2.28.5 和现有 `.runtime/geoserver/2.28.5/data`。PostgreSQL 和 GeoServer 目标固定为 loopback。凭据通过项目 DPAPI secret store 载入，不写入脚本或报告。

Python 需要 `psycopg`、`rasterio`、`numpy`、`requests`、`Pillow`、`redis`。先预演，再使用 `-Apply` 写入：

```powershell
./scripts/integrate-paddy-local.ps1 -Scope Products -SourceAudit <16-source-audit.csv> -Output <repository>/.runtime/paddy-integration/products
./scripts/integrate-paddy-local.ps1 -Scope Products -SourceAudit <16-source-audit.csv> -Output <repository>/.runtime/paddy-integration/products -Apply
./scripts/integrate-paddy-local.ps1 -Scope Fields -Output <repository>/.runtime/paddy-integration/fields
./scripts/integrate-paddy-local.ps1 -Scope Fields -Output <repository>/.runtime/paddy-integration/fields -Apply
```

产品脚本验证文件 SHA-256、CRS、波段及统计，直接引用原始 TIFF；不重采样或修改源数据。通过 GeoServer REST 创建 store、coverage、style，真实 GetMap 和 GetLegendGraphic 图像均通过非空检查后才写 Registry。现有 2024 图层、样式、名称及单位保持不变。

## 2026 样式参考

| 2026 产品 | 参考 |
| --- | --- |
| 灌浆期籽粒蛋白质含量 | 2025 籽粒蛋白质含量 |
| 灌浆期籽粒产量 | 2025 籽粒产量 |
| 拔节期 LAI / LNA | 2024 对应拔节期产品 |
| 孕穗期 LAI / LNA | 2024 对应孕穗期产品 |

共同色序为低值红、橙、黄、浅绿、高值深绿，五个控制点，透明度 0.82，图例保持同一连续色带和四位小数标签。断点取每个源栅格最大 1024×1024 均匀空间采样中有限有效像元的 5/25/50/75/95 分位数；报告记录方法、数值和参考来源。没有 nodata 标记的 2026 LNA 保留真实零值。采样统计仅用于渲染样式。

## 田块拓扑修复和回退

全部业务田块均纳入审计。只有已有真实 Polygon/MultiPolygon 的自相交且修复后有效、非空、仍在上海服务区、面积变化小于 0.1% 时允许写入。写入使用原 EWKB 比对防止并发覆盖，原 EWKB 在修改前以独占创建文件方式保存到 `field-original-ewkb.json`。其他问题保留分类，不生成替代边界。

需要回退时，在本地事务中按备份的 field id 和 EWKB 恢复 `geom` 与原 `scope_status`，核验当前值确为本次修复后再提交；业务面积、土样和农场关联不变。修复产生的 MultiPolygon 在前端按业务 field id 去重标签，以最大部分定位。

数据库事务提交后，脚本仅失效本地 Redis DB 11/12 的 `screen:field-list::*` 地图缓存，以便重新读取修复后的边界；登录会话和其他缓存保持。最终以 API 115 项和浏览器真实 polygon 点击验收为准。

## 页面和运行诊断

Header 左翼入口保持；展开面板贴地图左边、Header 下沿。年份和收起控件在面板内滚动时保持可见。Header toggle、内部收起和 ESC 均可关闭面板；地图操作不会误触外部关闭。

图例使用 `STYLE` 参数，经后端代理后检查 image MIME、非空及解码结果，完整展示真实图例。进入全域稻情会定位到含崇明的上海范围。

GeoServer 连接失败首次在 proxy 记录完整原始异常；同一故障期间最多每 30 秒输出一条摘要，恢复后重置。HTTP 响应仍为 503；不会用降日志级别掩盖不可用。

本流程仅用于本地验证，不涉及生产服务器、生产部署或 Canonical。

## 2026-09-11 本地验收

- 后端相关测试 25/25；前端 type-check、build 通过。
- Chrome 1920、1440、390 验证左停靠、Header toggle、内部收起、ESC、滚动与无横向溢出。
- 16 个产品逐项通过实际页面选择、后端代理 GetMap 非空/多色图像及真实图例解码。
- 559 个观测到的产品 WMS/Legend 响应均为 HTTP 200 image/png；图例破图 0、HTTP 错误 0。
- API 返回 115 项；浏览器渲染 115 个业务田块（126 个 polygon 部分），115 个真实鼠标点击均触发对应弹窗。
- 列表检索与定位抽查正常田块 1、修复田块 12 和 92；播栽方案与登录/退出回归通过。
- 11 个自相交田块已在本地修复，原始 EWKB 留存；10 个新增 TIFF 的接入后 SHA-256 复核仍与源审计一致。

逐项结果、空间审计 CSV、样式统计和截图保存在本地 `.runtime/paddy-left-dock-panel/20260911-184000/`，不将源栅格、数据库备份或凭据纳入 Git。
