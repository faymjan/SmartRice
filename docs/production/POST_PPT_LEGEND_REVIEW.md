# PR #52 后续增量复核（本地，2026-09-12）

基线 `8f3c2de45635379718c77731e2c907e10a917a30`。本轮图例/土壤主绑定变更不构成生产部署许可；不联系生产服务器，不上传 TIFF，不改 DNS、证书或 Canonical。

## 已实际复核

- `docker-compose.production.yml` 经真实 Compose 插值/配置解析；端口、卷、环境、16 项数据合同通过。只有边缘代理可发布 80/443，内部服务无公网端口。
- 12 项 production artifact 正/负测试通过；16 份正式 SLD 与 manifest 的结构、摘要及四级图例合同通过。
- 对权威 TIFF 逐项只读核对 SHA256/大小，通过；没有复制或修改原始 TIFF。
- 使用现有 Caddy 可执行文件实际 validate 通过，不申请证书、不启动生产 stack。
- 本地 Caddy 对本轮真实构建 Web 和 QA 后端执行路由 smoke：根页/SPA 深链和 6 个资源通过；未登录 API 返回 401；直接 GIS/对象路径仍为 404；访问日志未泄露测试 token；临时代理已退出。这不是正式镜像运行验收。
- 新土壤 migration 仅建表、约束及应用 SELECT 授权；不会自动将本地绑定或测量数据导入生产。生产使用独立凭据，不使用 Windows DPAPI。

上述证据在正式根仓 `.runtime/ppt-legend/root-production-*.log` 和 `root-proxy-smoke.json`，可重复脚本仍在正式 `deploy/` 中。

## 仍缺少的生产证据

原 `PRODUCTION_ARTIFACT_AUDIT.md` 的实际 Linux 镜像/完整摘要、GeoServer 独立权限及持久化恢复、对象访问、实测 healthcheck、资源容量和备份恢复演练仍未取得新证据。算法仅复核既有 source pin/runtime 部署合同，不复审科学公式，也不宣称算法生产运行已通过。

```ini
POST_LEGEND_PRODUCTION_COMPOSE_REGRESSION=PASS
POST_LEGEND_PRODUCTION_ARTIFACT_REGRESSION=PASS
PRODUCTION_ARTIFACT_GATE=BLOCKED
PRODUCTION_READINESS_GATE=BLOCKED
SERVER_DEPLOYMENT_TEST_READY=NO
READY_TO_DEPLOY=NO
SERVER_TOUCHED=NO
PRODUCTION_DEPLOYED=NO
DNS_CHANGED=NO
CANONICAL_CHANGED=NO
```

静态/合同回归 PASS 与生产总门禁 BLOCKED 必须同时保留，不得混为一个通过结论。
