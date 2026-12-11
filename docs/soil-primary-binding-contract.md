# 真实样本 primary 绑定与栽培执行门禁

本合同纠正把 primary validity 与 Cultivation readiness 混算的旧审计。真实绑定成立不要求实测含水量或完整 season/batch；执行处方仍要求六项输入完整、真实且可追溯。

## 原始来源及边界

原始文件：`E:\研究课题\上海各项数据\上海光明农场\土壤养分含量汇总（含行政区划编号）.xlsx`，Sheet1，A2:N125，SHA256 `308e91fbdfa1c23607e8beffd20c391338b622ff7d0d21236734094dca71e224`。

124 条 `UT_CSV_IMPORT` 与原始工作簿按 raw_no 一一核对：身份、原始编号、行政编号及坐标唯一；测量值符合既有 CSV 导入保留精度（坐标七位、pH 两位、其他测量三/四位十进制四舍五入）。每个值的差异及匹配精度均保存在 reconciliation evidence，不修改数据库中的原始值或原文件。该 marker 的既有导入代码读取实际 CSV，不是生成样本。另 5 条数据库记录不参与本次分配。

按用户指定两根目录只读搜索，未找到 `5.26 土壤导入.docx`，因此不声称已证实采样年份、季节、批次或日期。这些 metadata 和 measured moisture 保持 null。历史文件夹名称保留用于溯源，不回写前端农场名称。`assigned_sampling_points_unique.xlsx` 不作 original binding authority。

## 唯一绑定及分配策略

`soil_primary_sample_source` 保存 source hash、sheet、row 和未知值为 null 的 context；`soil_field_primary_sample` 保存真实 sample→field 主绑定。`field_id` 为主键，`sample_point_id` 有唯一约束，复合外键保证 source 与目标 field 的农场一致。

策略 `USER_DIRECTED_SOIL_SAMPLE_REALLOCATION_V1`：保留田块内已有 primary（如有），否则按稳定 sample identity 顺序选定田块内样本；对无样本田块，从未使用的真实样本池通过全局最小距离匹配分配。成本为真实采样坐标至田块几何中心的地理距离，使用 SciPy linear_sum_assignment，输入按身份排序确定平局顺序。池中可包含真实但不落在当前田块集内的样本，此时 original_containing_field_id 为 null，不能宣称在目标田块实测。

绑定明确区分 `IN_FIELD_MEASURED` 与 `REDISTRIBUTED_SURPLUS_REAL_SAMPLE`。不修改原始 sample record、坐标、测量值、历史 field_id、dataset membership、田块 ID/code/geometry。原本一个样本即一个真实记录，不复制为多份。

本地事务验收：115 个田块、115 个不同 primary sample；75 个田块内实测，40 个用户指示的真实样本再分配；124 个来源已核实样本中余下 9 个未分配证据。原始 129 行不变。事务前快照、SHA256、dry-run、savepoint 回滚演练及提交后校验均必须保留。

## 执行合同独立且 fail-closed

六字段为 organic matter (g/kg)、total N (g/kg)、total P (mg/kg)、total K (mg/kg)、pH、measured moisture (g/kg)。原表总 P/K 为 g/kg，API 明确乘 1000 换算为 mg/kg，不冒充有效 P/K。当前原始来源不存在实测含水量列，完整六字段数为 0、缺实测含水量为 115。

API 的主样本身份/绑定来源照常返回；`soil-eligibility` 和 `batch/preflight` 返回独立 `BLOCKED_MISSING_MEASURED_INPUTS`，含 null moisture 与原始 sample ID。没有默认含水量、邻近替代或猜测插值；本次不得触发算法处方执行。未来新 moisture 合同需另行审核，不能静默变为 READY。原有历史 dataset 流程不作为本次 115 个主绑定的有效性计数。

## 可重复流程

正式脚本均位于仓库 `scripts/`，仅证据输出至 `.runtime`：

1. `verify-soil-source.py --source <original.xlsx> --snapshot <read-only raw JSON> --output <new .runtime reconciliation.json>`；原 XLSX 只读。
2. `apply-soil-primary-local.py --source-report <reconciliation.json> --raw-snapshot <raw JSON> --farm-id <authorized farm> --output <new .runtime directory>` 默认 dry-run；明确 `--apply` 才写入 loopback 数据库。拒绝覆盖已有 primary 分配。
3. 同参数配合 `--rollback <apply directory/before.json>` 在独立事务撤销本版本绑定，拒绝并发不同版本数据。原始样本从不删除。
4. `audit-soil-primary-readiness.py --before <apply directory/before.json> --output <new .runtime audit directory>` 只读比较原始行，并分别输出绑定和执行计数。

密码仅由既有本机 DPAPI 存储注入进程环境，不能写入参数、Git 或报告。SQL migration 只创建结构与 app 的 SELECT 权限，不自动导入本地土壤数据到生产。

## 展示编号

纯数字 code 仅展示去前导零；带前缀 code 采用同农场真实田块 ID 升序的 displaySequence。此展示映射独立于数据库主键、code、API 请求、GIS feature ID 和关联外键。当前业务集合显示 1–115；列表、地图标签、弹窗、移动详情和播栽多选标签使用同一 formatter。编号搜索查询 displaySequence，不写回 canonical code。

浏览器仍需验证 115 次真实鼠标 popup、唯一 primary identity、两种来源标签、六字段阻断、编号搜索定位和原 11 个修复田块。源数据身份与算法执行完整性必须分别计数，禁止再次用后者缺失把前者计为 0。
