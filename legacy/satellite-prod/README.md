# 生产 satellite 服务老结构源码（止血归档）

## ⚠️ 真相源（重要）
本目录只是「从生产镜像提取的止血快照」，**不是真相源**。

satellite 服务的**权威真相源**是独立的 git 仓库：
**`github.com/faymjan/rice-algorithms`**（老结构 `satellite_fertilizer/`，
生产镜像的 `org.opencontainers.image.source` 即指向它）。生产从此仓库构建。

本仓库（`faymjan/smart-rice`）的 `rice-algorithms-server/src/` 是 08-23 净化派生的
**新结构重构**，尚未对齐老结构功能（缺 16 个处方核心接口），不可作为 satellite 真相源。

> 多来源检索改造已于 2026-10-28 正确提交到真相源仓库
> `rice-algorithms`（commit `4b1a562`）。

## 来源
从生产 satellite 镜像 `smart-rice-satellite:legend-20261007-multisource`
（容器 `smart-rice-prod-satellite-1`）的 `/app/satellite_fertilizer/` 与
`/app/algorithm_runtime/` 完整提取，提取时间 2026-10-28。

## 为什么存在这个目录
生产 satellite 服务（端口 24255）当前仍在运行这套**老结构**代码：

- 入口：`web_app.py`（`uvicorn web_app:app --port 24255`），约 2700+ 行单体
- `satellite_fertilizer/`：37 个文件（rx_service.py / prescription_service.py / api_*.py 等）
- `algorithm_runtime/`：19 个文件（tool_sdk_v1.py / tool_contract_v1.py / db.py 等）

而权威树 `rice-algorithms-server/src/` 已是**新结构**（统一 `main.py` 入口 18088，
satellite 拆分为 `api/satellite_algorithm_api.py` + `service/` + `algorithm/` 分层）。
两者尚未对齐，形成"权威树=新结构 / 生产=老结构"的双轨漂移。

本目录用于**止血**：让"生产实际在跑的代码"在 git 里有据可查、可追溯、不丢失。
它**不是**新开发基线，仅反映生产当前真实状态。

## 与权威树新结构的关系
| 位置 | 说明 |
|---|---|
| 本目录（`legacy/satellite-prod/`） | 生产运行中的老结构，功能完整、经生产验证 |
| `rice-algorithms-server/src/` | 权威树新结构，重构后未部署到 satellite 服务 |

## 迁移状态
见迁移任务（阶段1 完成；阶段2 功能等价性审计；阶段3 确定迁移方向）。

### 阶段2 审计结论（2026-10-28）
新旧结构路由对比：老结构 41 个路由 vs 新结构 33 个路由。

**新结构缺 16 个接口（迁移会丢的核心功能）**：
`/api/district`、`/api/gen-rx-from-auto`、`/api/gen-rx-from-upload`、
`/api/generate-prescription-auto`、`/api/generate-prescription-local`、
`/api/rx-render-tiles/meta`、`/api/rx-render-tiles/{z}/{x}/{y}.png`、
`/api/start-prescription`、`/api/start-prescription-multifiles`、
`/api/start-prescription-path`、`/api/start-prescription-path-compat`、
`/api/tasks/{task_id}/cancel`、`/health`、`/resources/icon/rice.png`、
`/shared/fertilizer-result-card.js`、`/style.css`。

其中 **处方生成/取消任务/行政区划** 是 satellite 处方核心入口，缺失会导致功能失效。

**结论**：新结构功能**不等价**，不可直接迁移。生产 satellite 服务以本目录（老结构）为权威基线；
`rice-algorithms-server/src/` 的 satellite 模块是"重构中/未完成"，补齐 16 个接口并验证等价后才可迁移。

> 注意：`requirements.txt` 依赖、`resources/` 种子数据等一并入库；提取时已扫描，
> 未发现硬编码密钥/token/密码明文。
