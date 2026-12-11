# 累积任务对账与冲突裁决

用户最后确认：此前所有任务继续做，仅冲突指令按最新要求处理；土壤任务继续完成。本轮沿用 `fix/paddy-ppt-legend`，施工源码已从唯一临时 worktree 迁回正式根仓，不新开分支/worktree。

| 任务 | 最终有效合同 | 实现 / 证据入口 |
|---|---|---|
| 全域稻情 IA | Header 左翼唯一入口；不是右侧导航，也不是左侧主菜单 | 既有 Header/路由；真实浏览器左右归属、居中、间距及截图回归 |
| 旧主菜单清理 | 不出现军事实体/仿真推演/悬浮主菜单 | 既有 ScreenDock 已删除；保留有开发消费者的底层代码不等于恢复产品菜单 |
| 农场、地区、播栽文案 | 长江农场、崇明区、播栽方案 | 页面/弹窗浏览器断言；来源文档路径保留历史名称，不伪改 provenance |
| 年份目录 | 2024=6、2025=4、2026=6，总计16；按年度 API，不展开固定3×6 | Registry、年度面板、16产品矩阵；2025 riceDistribution 排除 |
| 2026 与时间 | 使用已接入真实 metadata；采集时间不作为必显或最终门禁 | PR #51 正式合同；不再回退早期2026待接入要求 |
| GeoServer / 田块空间 | 16真实 WMS，115真实 polygon，原11修复田块回归 | 既有空间修复不重做；proxy保留首次异常，重复故障30秒汇总；真实地图/点击 QA |
| 左侧业务面板 | 贴左、Header下、整体收起/重开/ESC；地图操作不误关 | dock实现及1920/1440/390真实验收 |
| Legend V3/V4 | 删专题信息；删数字稻田旧组件/状态/事件/小开关；唯一列表选择器+面板内放大图例 | `paddy-ppt-legend-contract.md`；四级矩形、最多1位小数、无NoData、无需滚动看完整图例 |
| 田块编号 | 仅显示编号1..115，内部ID/code/geometry及外键不变 | `field-display.ts`、统一displaySequence、8个编号搜索例、115鼠标弹窗 |
| 土壤样本 | 124条来源核实记录中115个唯一主绑定，原始值/坐标不动；实测与再分配区分 | `soil-primary-binding-contract.md`、SQL约束、事务快照/回滚演练、115单字段和批量API |
| Cultivation | 绑定覆盖与六字段执行完整性分开；当前缺moisture仍fail-closed | 主绑定115/115；六字段完整0、缺实测含水量115；不造season/batch/moisture |
| Production artifacts/readiness | 静态和本地路由增量复核；真实production证据缺失如实BLOCKED | `production/POST_PPT_LEGEND_REVIEW.md`；不SSH、不部署、不改DNS或Canonical |
| 本地治理/单一源码 | PR合并后同步root main、保留README/Header overlay、暂存0、清理额外worktree及可恢复历史源码副本 | `.runtime/ppt-legend/root-migration/` 和最终closeout证据；正式源码均进入Git，TIFF留原目录 |
| 本地启动历史报错 | RSA/后端连接/pnpm以真实启动与编译验证，不重装全局工具 | 正式根仓安全启动器：QA16540→12654实际运行；不输出私钥/密码 |

## 明确被覆盖的旧要求

- 最早“全域稻情放左侧一级菜单”被 Header 左翼入口替代；业务 dock 面板不是导航菜单。
- 早期 anchored floating panel/outside-click关闭 被左侧 dock、地图交互不误关替代。
- “专题信息必须保留”被 V3/V4 结构删除替代；metadata 本身保留。
- 早期2026 pending被真实16/16接入合同替代，不复制或发明2026语义。
- “六字段/season齐全才计为有效primary”被土壤门禁纠正替代；处方执行仍严格阻断。
- V4中的暂停土壤事项被用户后续“土壤的做完”“所有任务都得做”覆盖。
- 早期只准临时worktree施工被V4只准正式根仓修改覆盖；仍使用原feature分支，不直接push main。

## 验收与交付约束

前端typecheck/build、全量后端测试、合同测试和真实浏览器（16专题、115实际鼠标点击、三档截图、无图例/网络残留）全部通过后才能提交/PR/merge。工程测试或已有截图不能替代本轮人眼检查；生产门禁BLOCKED不允许被本地UI通过抹去。最终Git/source治理结果记录在本地closeout报告，不能提前写成PASS。
