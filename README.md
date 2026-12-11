# Smart Rice · Digital Paddy Management Platform

**Connecting farm workflows, geospatial visualization, and professional algorithm services.**  
**连接农业业务、GIS 空间展示与专业算法服务的数字稻田平台。**

Core Team Contributor · Product & System Integration / 核心成员 · 产品与系统集成

[Platform entry / 平台入口](https://shhrice.cn/)

## Product overview | 产品概览

Smart Rice organizes farms, fields, spatial objects, analysis tasks, and algorithm results within a GIS-oriented web platform. It connects operational workflows with professional agricultural analysis capabilities.

Smart Rice 将农场、田块、空间对象、分析任务与算法结果组织到统一的 GIS 业务平台中，为农业生产管理和专业算法应用提供产品化入口。

## Core capabilities | 核心能力

- Digital paddy maps, field records and farm operations / 数字稻田地图、田块档案与农事管理
- Metric history and geospatial result presentation / 指标历史与空间结果展示
- Cultivation and RGB, multispectral, satellite analysis workflows / 栽培、RGB、多光谱及卫星遥感分析流程
- Role permissions, task lifecycle, result history and access control / 权限、任务生命周期及结果访问管理
- Cross-service algorithm integration and contract validation / 跨服务算法接入与契约校验

## Architecture | 架构概览

```mermaid
flowchart TD
    U[Web application] --> W[Vue and Cesium]
    W --> B[Spring Boot business backend]
    B --> A[Algorithm adapter]
    A --> S[Professional algorithm services]
    B --> P[(PostgreSQL)]
    B --> R[(Redis)]
    B --> O[Object storage]
    B --> G[Geospatial services]
    S --> B
```

**Stack:** Vue 3 · Vite · TypeScript · Pinia · Element Plus · Cesium · Spring Boot · Python/FastAPI · PostgreSQL · Redis · S3-compatible storage · GeoServer

## My role | 本人贡献

I participated in product-flow design, farm/field/task data relationships, algorithm-service integration, GIS result presentation, interface coordination, and integration verification.

我参与农场—田块—空间对象—任务—算法结果的业务关系建模、产品流程拆解、算法服务接入及 GIS 结果展示，并推进接口协调、异常路径检查和功能验证。

## Selected engineering milestone | 阶段成果

The management-zoning integration milestone recorded on 2026-11-21 included a successful frontend production build, 13 passing targeted Java tests, and 2 passing mobile-page contract tests. That milestone was ready for staging handoff, not a completed staging or production end-to-end acceptance.

2026-11-21 管理分区接入记录显示：前端生产构建通过、13 项 Java 专项测试及 2 项移动页面契约测试通过，达到 staging 交接条件。这是该轮源码与专项验证成果，不代表真实 staging 或生产端到端验收完成。

## Ecosystem | 系统协同

Smart Rice is the business and GIS application layer within the Rice AI ecosystem. Its algorithm capabilities are integrated through professional services rather than duplicating their scientific implementations. / Smart Rice 承担业务应用和 GIS 展示职责，通过服务接入专业算法。


---

## About this snapshot | 关于本快照

- **Source commit / 来源提交**: `631632b2f66ed6cc10208bced8e032908392436e`
- **Source note / 来源说明**: 开发分支快照 fix/local-runtime-identity-lifecycle-v1（未推送），与远端 main 5efcfbad 不同；不代表生产发布版本。
- **Type / 类型**: 独立脱敏源码快照（de-identified source snapshot），不含原仓 Git 历史、refs、Actions 或发布资产。原研发仓保持 Private。
- **Removed / 已剔除**: 真实环境文件（`.env`）、知识库原始 PDF/TIF、向量数据、真实业务/用户数据、内部截图、运维日志与受限科研资产。保留少量 UI 图标/背景素材（非数据）。
- **Scope / 范围**: 展示本人在系统集成、流程编排、工具契约、结果验证与算法服务规范化中的个人贡献；研究相关指标仅代表特定条件下的可复现记录，不代表科学有效性或生产农艺处方。
- **IP notice / 权属说明**: 源码公开由仓库所有者本人授权用于求职作品集展示；如涉及学校、导师或项目合作方的权属/专利约定，由作者自行确认并承担相应责任。

This snapshot is a portfolio showcase, not a production deployment source. / 本快照用于求职展示，不作为生产部署来源。
