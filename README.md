# Smart Rice · Digital Paddy Management Platform

**Connecting farm workflows, geospatial visualization, and professional algorithm services.**  
**连接农业业务、GIS 空间展示与专业算法服务的数字稻田平台。**

Core Team Contributor · Product & System Integration / 核心成员 · 产品与系统集成

[Platform entry / 平台入口](https://shhrice.cn/)

[![Stars](https://img.shields.io/github/stars/faymjan/smart-rice-public?style=for-the-badge)](https://github.com/faymjan/smart-rice-public/stargazers) [![Forks](https://img.shields.io/github/forks/faymjan/smart-rice-public?style=for-the-badge)](https://github.com/faymjan/smart-rice-public/network/members) [![Issues](https://img.shields.io/github/issues/faymjan/smart-rice-public?style=for-the-badge)](https://github.com/faymjan/smart-rice-public/issues) [![PRs](https://img.shields.io/github/issues-pr/faymjan/smart-rice-public?style=for-the-badge)](https://github.com/faymjan/smart-rice-public/pulls) ![License: see repo](https://img.shields.io/badge/license-see%20repo-lightgrey?style=for-the-badge)

> **For developers | 面向开发者**：一套「GIS + 业务工作流 + 算法服务」的全栈参考架构——Vue 3/Cesium 前端、Spring Boot 业务层、Python 算法适配层与 PostgreSQL/Redis/GeoServer 的集成范式。
> A full-stack GIS reference: Vue 3 + Cesium frontend, Spring Boot business layer, Python algorithm adapters and PostgreSQL/Redis/GeoServer integration patterns.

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

## Why this project matters / 值得关注的原因

- **Full-stack reference / 全栈参考**：展示前端地图、田块/任务业务对象、算法服务接入与结果回灌如何组织在一个平台里。
- **Integration contracts / 集成契约**：跨服务算法调用、契约校验、任务生命周期与结果访问控制在架构图与代码中可直接对照。
- **Real product / 真实产品**：配套在线平台入口可查看真实界面；本脱敏快照不含真实业务数据截图，不伪造演示效果。

## Screenshots & live demo / 界面与在线演示

> This is a **de-identified source snapshot**. It intentionally contains no screenshots with real business/user data, and none are fabricated here. The architecture is illustrated by the Mermaid diagram above; use the live entry to see the real product UI.
> 本仓库是**脱敏源码快照**，按合规要求不含含真实业务/用户数据的截图，也不在此伪造演示画面。架构见上方 Mermaid 图，真实界面请通过在线入口查看。

- **Live platform / 在线平台**: https://shhrice.cn/
- **Run locally / 本地运行**: see *Quick start* above; use only the included synthetic samples / 仅使用内置合成样例。

## Contributing / 贡献指南

Contributions and discussions are welcome:

- **Issues**: report a reproducible bug, ask a question, or propose an improvement. Please do **not** paste real credentials, personal data, or restricted research assets. / 提交可复现的问题、提问或改进建议；请勿粘贴真实凭据、个人信息或受限科研资产。
- **Forks**: fork freely for learning, adaptation, or experiments. This is the most welcome form of reuse. / 欢迎自由 Fork 用于学习、改造与实验。
- **Pull requests**: small, focused fixes to this snapshot are welcome. Keep changes consistent with the de-identified scope. / 欢迎针对本快照的小型、聚焦修复，保持脱敏范围一致。
- Related original research repositories remain **private** with full history; they are not part of this snapshot. / 原始科研仓保持完整历史与私有状态，不在本快照范围内。

## Support this project / 支持项目

If this project helps you, please **⭐ Star** the repo and consider forking it for your own experiments. Stars and issues are the main signal that keeps this project maintained — no fake engagement is used or requested. / 如果本项目对你有帮助，欢迎 **⭐ Star** 并 Fork 用于自己的实践；Star 与 Issue 是维持项目维护的主要信号，本项目不使用也不要求任何虚假互动。

## License / 许可

No open-source license is granted for this snapshot. Source is published as a portfolio showcase; third-party/ research asset rights must be confirmed by the author. See *About this snapshot*.
中文：本快照未授予开源许可证，仅用于作品集展示；再使用需作者许可，第三方/科研成果权属由作者自行确认。

---

*Bilingual README · Maintained by [@faymjan](https://github.com/faymjan) · Star ⭐ if useful*
