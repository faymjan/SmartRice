# smart-rice 发布候选说明（2026-12-04）

- 来源：本地正式工作区 `/d/A-PL/Ashanghai/smart-rice` 的干净 HEAD 树（`git archive HEAD`）。
- 源版本：`631632b2f66ed6cc10208bced8e032908392436e`，分支 `fix/local-runtime-identity-lifecycle-v1`；本地无 `origin/main`，远端实时默认分支未认证核验。
- 候选指纹（2026-12-04 复核，方法：对每文件相对路径+内容流式 SHA-256 再汇总）：tree_sha256=`decc280cea8aa7d6c4098e88767e1c37e0543fa72cca3308eaf559fc7a1aad5a`；README_sha256=`4418431ef3482313f924c2cbd6752926d2b5a8120de169f24a11f7871db1d8d4`。
- 候选文件数：1422（不含本说明文件；R3 README 原样保留，不改写文案）。

## 实际整改
- 移除候选中的 `web/.env` 与 `web/.env,development`；保留 `.env.example` / `.env.production.example` 等模板。
- `.gitignore` 增加真实 env、`.pem`、`.key`、`*.pdf`、`*.tif`、`*.tiff` 忽略规则，并显式保留示例模板。
- 移除 `rice-algorithms-server/src/resources/cultivation_algorithm/data/报告.pdf`。
- 未读取或输出任何 `.env` 值；未改生产配置；未触碰原工作区 dirty/untracked 内容。

## 有界验证
- `python -m compileall -q rice-algorithms-server/src`：PASS（退出码 0）。
- AST 本地模块引用解析：382 条 `service/utils/core/model/db` 内部 import，未解析 0（无因删资产导致的悬空引用）。
- 被删 `报告.pdf` 仅在注释与文件名候选列表中出现，不构成 import 缺口。
- 未执行：前端 npm 安装/构建、Java/Maven 构建、真实启动、登录/GIS/算法联调。本机无 pytest/fastapi/sqlalchemy/yaml，候选无 wheel/vendor，纯 stdlib `__main__` 入口为 0，运行时 smoke test 在本轮不具备条件（NOT_RUN）。

## 剩余阻断
1. `web/.env` 中 `VITE_TDT_ACCESS_KEY` / `VITE_CESIUM_ION_TOKEN` 等变量的权限范围与有效性未由所有者确认；真实敏感值需先撤销/轮换。
2. 远端默认分支、refs/Actions/releases 未认证核验。
3. 真实农场、田块坐标、内部 URL、私有 MinIO 与生产配置未逐项公开授权。
4. 未通过完整启动/回归；不得标记为生产或发布就绪。

## 发布前必需
用户确认具体变量性质与轮换状态 → 确认公开授权与权威分支 → 在隔离环境完成必要构建/启动 → 明确批准真实提交与公开。
