# ERP 测试数据库设计 — 制造企业 ERP 业务智能 Agent

| 项目 | 内容 |
| --- | --- |
| 文档编号 | DB-06 |
| 阶段 | ② 文档 → 详细设计（数据库层） |
| 版本 | **v1.3**（2026-12-08 T2 逐列比对受控修正：纠正 v1.2 §5 DDL 中 U-07 九列错植落表——签收 6 列从 `erp_pr_main` 归位 `erp_stock_bill_main`、勾稽 2 列从 `erp_material_wh_param` 归位 `erp_payable_ledger`；仅改本文 DDL 落表，列定义/表数/脚本/运行库均不变。v1.2：U-07 专项裁决新增 8 张表 + 现有 3 张表加 9 列，45→53 张） |
| 范围 | 一期 P0 建表 + 二期/三期预置 + U-07 补齐，共 **53 张表**（原 45 + 新增 8） |
| 状态 | **已确认**（2026-12-07 三批确认 + 2026-12-08 U-07 专项裁决）— **53 张表 DDL 定稿** |
| 上游 | `01-需求评审纪要.md`、`02-产品需求文档.md` v3.3、`03-概要设计文档.md` v2.3、`04-技术架构文档.md` v1.0、`ERP测试数据表结构.md`（原始素材） |
| 配套文档 | `05-项目系统库数据库设计.md`（`sys_*` 系统库，22 张表） |
| 本轮用户裁决 | ① **新建正式文档、根目录 `ERP测试数据表结构.md` 原文件不动** ② ER 图**沿用 PNG、不新增 Mermaid** ③ **全量统一补齐**通用字段/三维权限字段/索引，不建物理外键 ④ 系统库一期全量约 22 张 |
| ER 图 | 沿用原有 8 张 PNG（路径见 §3）；**v1.2 新增 1 张** `../流程png/u07_new_tables_er.png`（仅画 8 张新表，原 8 张 PNG 未改动） |

> **【v1.2 · U-07 专项裁决（2026-12-08）】** 用户裁决「补齐 ERP 表字段」，专项采用**方案 B 混合**：新增 8 张表（`erp_supplier_price`、`erp_serial_number`、`erp_stocktake_diff`、`erp_invoice_main`/`erp_invoice_detail`、`erp_wo_byproduct`、`erp_wo_change_log`、`erp_cost_allocation`）+ 现有 3 张表加 9 列（`erp_stock_bill_main` +6、`erp_payable_ledger` +2、`erp_material` +1），**表数 45→53**。新表完全沿用 A4 六通用字段、A1 `scope_` 前缀、E-02 明细表不补锚点、零物理外键；只补一张新增表 ER 图，原 8 张流程 PNG 保持不动；同步改 `database/` 建库脚本、增量 ALTER 脚本与种子数据，**不重灌已导入的库**。裁决账本见 `09 §13.7`。
>
> **与原文件的关系**：根目录 `ERP测试数据表结构.md`（1309 行）是**原始素材，保持不动**。本文是**补齐后的正式设计文档**——45 张表全部给出可直接执行的完整 DDL，并逐表标注 `[本轮补齐]` 字段。两者冲突时**以本文为准**（原文件 §1.2 声称"所有业务表含通用字段"，实际 45 表中仅 32 表有 `created_at`、24 表有 `updated_at`、8 处逻辑删除、0 外键，本轮已全部拉齐）。

---

## 1. 阅读导航

### 1.1 本文解决什么

把原始表结构素材从"按模块罗列 DDL"升级为**正式数据库设计文档**：统一补齐通用字段、三维数据权限锚点、查询索引；修正声明与 DDL 不一致；给出 ER 图（沿用 PNG）、表清单、关系矩阵、落地优先级与种子数据要求。

### 1.2 章节地图

| 章节 | 内容 | 适合谁 |
| --- | --- | --- |
| §2 设计依据与补齐规范 | 裁决继承、补齐口径、三维锚点、无物理外键 | 全体 / 评审 |
| §3 ER 图与流程图 | 沿用 8 张 PNG（含全量 ER 总览） | 全体 |
| §4 表清单总览 | 45 张表 + 模块 + 优先级 + 补齐标记 | 评审 / 排期 |
| §5 表结构详述 | 45 张表完整 DDL（补齐后） | 开发 / DBA |
| §6 表间关系矩阵 | 关联路径与基数 | 开发 / 测试 |
| §7 落地优先级与种子数据 | P0/P1/P2 + T-03 种子要求 | 排期 / 开发 |
| §8 补齐对照表 | 逐表列明补了什么（相对原文） | **评审重点** |
| §9 复核点 | 复核点确认结果（已通过，执行细节） | **评审重点** |
| §10 变更记录 | 版本沿革 | 全体 |

### 1.3 读法建议

- **评审**：§3 → §4 → §8 → §9（补齐对照表和复核点是本次改动的核心）
- **开发**：§2 → §5 → §6 → §7
- **测试**：§5 三维锚点列 → §7 种子数据要求

---

## 2. 设计依据与补齐规范

### 2.1 继承的已确认裁决

| 裁决 | 内容 | 对本文的约束 |
| --- | --- | --- |
| D-03 | 一期**直连本地 ERP 测试库** + 预留开放 API（覆盖原"不直连"约束） | 本库即"本地测试库"，适配器层可换源 |
| R-12 | MySQL 8.0 / Python 3.13 | 方言、字符集 |
| R-30 | SQLAlchemy 2.0 async | `BIGINT UNSIGNED` 主键 + 显式索引名 |
| **R-13** | 权限以 PRD R-06 为准改表结构：`erp_data_permission` 三维 `org/warehouse/employee`；`erp_role.data_scope` 降级为辅助 | §5.1.3 / §5.1.5 保留已变更定义 |
| **R-14** | **销售订单提到一期**（推翻 R-11 分期） | §7 优先级表销售列 P0 |
| **T-23** | 三维权限**取交集**；组织→dept_code、仓库→warehouse_code、业务员→emp_code，各取主数据表 | §2.3 三维锚点定义 |
| R-07 / FR-10 | 五层权限兜底、L2 适配器强制注入、**LLM 全程不碰权限** | 锚点列不进入工具 Schema / Prompt |
| T-03 | 按表结构文档建表 + `场景.md` 演示需要准备种子数据（各模块数十条级） | §7.2 |
| T-02 | 单据跳转 = **本地模拟跳转页面**（前端 mock 路由） | 无真实 ERP 也能演示闭环 |
| R-11 / 三类全做 | 一期含查询 + 异常对账 + **业务写操作** | 48 张单据表需支持写入（本库为写入目标） |
| 本轮裁决 ③ | **全量统一补齐**通用字段 + 三维权限字段 + 索引；**不建物理外键** | §2.2 / §2.3 / §2.4 |

### 2.2 通用字段补齐口径（全 **53** 张表统一；v1.0 为 45 张，v1.2 新增 8 张沿用同一口径）

原文件 §1.2 声称"所有业务表单包含制单人、审核人、创建时间、更新时间、逻辑删除等通用字段"，实际统计：

| 字段 | 原文实际 | 本轮 |
| --- | --- | --- |
| `created_at` | 32 / 45 表 | **补至 45 / 45** |
| `updated_at` | 24 / 45 表 | **补至 45 / 45** |
| 逻辑删除 `is_deleted` | 8 / 45 表 | **补至 45 / 45** |
| `creator` / `auditor` | 部分主表有，明细表普遍缺 | **补至 45 / 45**（明细表随主表回填，允许 NULL） |
| 主键 `id` | 45 / 45（BIGINT） | 统一 `BIGINT UNSIGNED AUTO_INCREMENT` |

统一通用字段定义：

| 字段 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `id` | BIGINT UNSIGNED | AUTO_INCREMENT | 主键 |
| `creator` | VARCHAR(32) | NULL | 制单人（人员编码/账号）；明细表随主表回填 |
| `create_time` | DATETIME | CURRENT_TIMESTAMP | 制单时间（原主表已有则保留，不重复加） |
| `auditor` | VARCHAR(32) | NULL | 审核人；明细表随主表回填 |
| `audit_time` | DATETIME | NULL | 审核时间（原主表已有则保留） |
| `created_at` | DATETIME | CURRENT_TIMESTAMP | 创建时间 |
| `updated_at` | DATETIME | CURRENT_TIMESTAMP ON UPDATE | 更新时间 |
| `is_deleted` | TINYINT | 0 | 逻辑删除：0 否 1 是 |

> **字段说明**：原主表已有 `create_time` / `audit_time` 的予以保留（业务语义：制单/审核时刻），不重复新增；补齐只加 `created_at` / `updated_at` / `is_deleted` 与缺失的 `creator` / `auditor`。DDL 中新增项统一以 `-- [本轮补齐]` 标注。
>
> **【v1.2 注】** 上表 32/45、24/45 等统计为 v1.0 补齐前的历史快照，保留原貌。U-07 新增的 8 张表**在 DDL 中直接带全 6 个通用字段**（`id / creator / auditor / created_at / updated_at / is_deleted`），标注 `[v1.2 新增]`；全库口径为 **53/53**。

### 2.3 三维数据权限锚点（T-23 取交集 + R-07 强制注入）

**⚠️ 必须先讲清的命名冲突**：T-23 原文写"组织→`dept_code`、仓库→`warehouse_code`、业务员→`emp_code`"，但原始 45 表中**采购单、销售单、生产工单、库存单据等已存在 `dept_code` / `warehouse_code` 业务字段**（表示"采购部门""入库仓库"等业务归属，不等价于"数据可见范围判定列"）。若直接补同名列会**字段撞车**、且 L2 适配器无法按表名统一注入。

**本轮落地方案**：新增**统一权限锚点三列**，与业务字段物理隔离：

| 锚点列 | 类型 | 值来源（T-23） | 说明 |
| --- | --- | --- | --- |
| `scope_dept_code` | VARCHAR(32) | `erp_department.dept_code` | 组织维度；单据写入时按业务归属部门回填 |
| `scope_wh_code` | VARCHAR(32) | `erp_warehouse.warehouse_code` | 仓库维度；按业务仓库/发料仓/出库仓回填 |
| `scope_emp_code` | VARCHAR(32) | `erp_employee.emp_code` | 业务员维度；按 buyer_code / salesman_code / planner_code / creator 等回填 |

**过滤规则（L2 适配器，服务端硬逻辑）**：

```
WHERE scope_dept_code IN (用户可见组织集合)
  AND scope_wh_code   IN (用户可见仓库集合)     -- T-23 取交集
  AND scope_emp_code  IN (用户可见业务员集合)
```

- 三列**同时满足**才可见（T-23 取交集，最严）；
- 由 L2 适配器强制附加，**LLM 不接收权限上下文、不输出权限参数、不参与判定**（R-07）；
- 与 `05-项目系统库数据库设计.md` 的 `sys_user_data_scope.scope_*` 同名同义，两库对齐；
- 建立组合索引 `idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)` 保障过滤性能。

**补齐范围**（v1.0 为 21 张业务表；**v1.2 新增 7 张主表类，合计 28 张**补锚点；`erp_invoice_detail` 为明细表按 E-02 不补）：

| 类别 | 补锚点 | 不补锚点 |
| --- | --- | --- |
| 组织权限（5） | — | `erp_department` `erp_employee` `erp_role` `erp_emp_role` `erp_data_permission`（主数据/权限定义表） |
| 基础档案（7） | — | 全部 7 张（主数据） |
| 计划（1） | `erp_mrp_plan` | — |
| 采购（4） | `erp_pr_main` `erp_po_main` | `erp_pr_detail` `erp_po_detail`（明细随主表过滤） |
| 销售（2） | `erp_so_main` | `erp_so_detail` |
| 生产（6） | `erp_wo_main` `erp_outsource_order` | `erp_bom` `erp_routing` `erp_wo_material` `erp_wo_process` |
| 库存（7） | `erp_stock_bill_main` `erp_stock` `erp_stock_batch` `erp_inventory_ledger` `erp_material_borrow` `erp_vmi_consume` | `erp_stock_bill_detail` |
| 预警（2） | `erp_material_wh_param` `erp_stock_alert` | — |
| 人事（3） | `erp_attendance_record` `erp_salary_record` | `erp_post` |
| 财务（8） | `erp_voucher_main` `erp_account_balance` `erp_expense_main` `erp_receivable_ledger` `erp_payable_ledger` | `erp_account_subject` `erp_voucher_detail` `erp_expense_detail` |

> 明细表不重复补锚点：通过 `bill_no` / `order_no` JOIN 主表，由主表锚点统一过滤，避免冗余与不一致。§8 逐表列明。
>
> **【v1.2 新增 7 张带锚点主表类】**：`erp_supplier_price`、`erp_serial_number`、`erp_stocktake_diff`、`erp_invoice_main`、`erp_wo_byproduct`、`erp_wo_change_log`、`erp_cost_allocation` —— 均有 `scope_dept_code / scope_wh_code / scope_emp_code` + `idx_scope`；`erp_invoice_detail` 为明细表，随主表 `invoice_no` 过滤，**不补锚点**。财务/成本类表的 `scope_wh_code` 允许 NULL，按 A3「NULL 维度不限制」处理。

### 2.4 不建物理外键（本轮裁决）

**物理 `FOREIGN KEY` = 0**（与原文一致，本轮明确定案）。理由：

1. 模拟测试库种子数据批量插入不必按拓扑排序（T-03）；
2. 逻辑删除 `is_deleted` 与外键级联冲突；
3. 后期切换 ERP 开放 API 时数据可能跨源，物理 FK 无法跨库（D-03 预留）；
4. 完整性由**应用层事务 + L2 适配器 + 唯一约束 + 索引**保证（R-07 / R-16）。

### 2.5 其他规范

| 项 | 规范 |
| --- | --- |
| 表前缀 | 统一 `erp_`（与 `sys_` 系统库分离） |
| 引擎/字符集 | `InnoDB` / `utf8mb4` |
| 金额/数量 | `DECIMAL`，精度沿用原表 |
| 枚举 | `VARCHAR` + COMMENT 列明取值，不用 `ENUM` |
| 布尔 | `TINYINT` 0/1 |
| 索引 | 核心查询维度 + 三维锚点组合索引（本轮补齐） |

---

## 3. ER 图与业务流程图（沿用原有 8 张 PNG）

> 用户裁决"沿用 PNG、不新增 Mermaid"。以下 8 张图文件均位于根目录 `流程png/`，**路径已按本文所在 `docs/` 目录修正为 `../流程png/`**（原文件用 `流程png/`，直接复制会全部变成死链）。

| # | 图 | 对应章节 | 文件 |
| --- | --- | --- | --- |
| 1 | 整体业务总流程 | §4.1 | `../流程png/1796624240871.png` |
| 2 | 组织权限流程图 | §5.1 | `../流程png/1796624223456.png` |
| 3 | 采购业务流程图 | §5.5 | `../流程png/1796624193395.png` |
| 4 | 销售业务流程图 | §5.6 | `../流程png/1796624176946.png` |
| 5 | 生产业务流程图 | §5.7 | `../流程png/1796624156599.png` |
| 6 | 库存核算流程图 | §5.8 | `../流程png/1796624129438.png` |
| 7 | 财务核算流程图 | §5.11 | `../流程png/1796624098124.png` |
| 8 | **全量表关系总览（ER 图）** | §3.1 下方 | `../流程png/1796623823248.png` |

### 3.1 全量表关系总览（ER 图）

![全量表关系总览 ER 图](../流程png/1796623823248.png)

### 3.2 整体业务总流程

![整体业务总流程](../流程png/1796624240871.png)

### 3.3 组织权限流程

![组织权限流程图](../流程png/1796624223456.png)

### 3.4 各模块业务流程图

| 模块 | 图 |
| --- | --- |
| 采购 | ![采购业务流程图](../流程png/1796624193395.png) |
| 销售 | ![销售业务流程图](../流程png/1796624176946.png) |
| 生产 | ![生产业务流程图](../流程png/1796624156599.png) |
| 库存核算 | ![库存核算流程图](../流程png/1796624129438.png) |
| 财务核算 | ![财务核算流程图](../流程png/1796624098124.png) |

> **使用说明**：原文件 §使用说明 写"所有流程图与 ER 图使用 Mermaid 语法编写"——**与事实不符**（实际 0 个 Mermaid 块、8 个 PNG 外链）。本文按用户裁决沿用 PNG，并更正该表述。支持 Markdown 图片预览的编辑器（Typora / VS Code）可直接渲染。

---

## 4. 表清单总览（**53 张**：原 45 + U-07 新增 8）

| # | 表名 | 中文名 | 模块 | 优先级 | 三维锚点 | 通用字段补齐 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `erp_department` | 部门档案 | 组织权限 | P0 | — | updated_at / is_deleted |
| 2 | `erp_employee` | 人员档案 | 组织权限 | P0 | — | is_deleted |
| 3 | `erp_role` | 角色表 | 组织权限 | P0 | — | updated_at / is_deleted / creator / auditor |
| 4 | `erp_emp_role` | 人员角色关联 | 组织权限 | P0 | — | updated_at / is_deleted / creator / auditor |
| 5 | `erp_data_permission` | 数据权限规则（R-13 三维） | 组织权限 | P0 | — | updated_at / is_deleted / creator / auditor |
| 6 | `erp_material` | 物料主数据 | 基础档案 | P0 | — | is_deleted / creator / auditor |
| 7 | `erp_warehouse` | 仓库主数据 | 基础档案 | P0 | — | updated_at / is_deleted / creator / auditor |
| 8 | `erp_supplier` | 供应商主数据 | 基础档案 | P0 | — | is_deleted / creator / auditor |
| 9 | `erp_customer` | 客户主数据 | 基础档案 | P0 | — | is_deleted / creator / auditor |
| 10 | `erp_workshop` | 车间/工作中心 | 基础档案 | P0 | — | updated_at / is_deleted / creator / auditor |
| 11 | `erp_process` | 工序档案 | 基础档案 | P0 | — | updated_at / is_deleted / creator / auditor |
| 12 | `erp_outsource_supplier` | 委外商档案 | 基础档案 | P1 | — | updated_at / is_deleted / creator / auditor |
| 13 | `erp_mrp_plan` | MRP 计划 | 计划 | P1 | ✅ | is_deleted / auditor |
| 14 | `erp_pr_main` | 采购请购单主表 | 采购 | P1 | ✅ | creator / auditor 已有，补 is_deleted |
| 15 | `erp_pr_detail` | 采购请购单明细 | 采购 | P1 | — | created_at / updated_at / is_deleted / creator / auditor |
| 16 | `erp_po_main` | 采购订单主表 | 采购 | **P0** | ✅ | 通用字段已齐，补锚点 |
| 17 | `erp_po_detail` | 采购订单明细 | 采购 | **P0** | — | created_at / updated_at / is_deleted / creator / auditor |
| 18 | `erp_so_main` | 销售订单主表 | 销售 | **P0（R-14）** | ✅ | 通用字段已齐，补锚点 |
| 19 | `erp_so_detail` | 销售订单明细 | 销售 | **P0（R-14）** | — | created_at / updated_at / is_deleted / creator / auditor |
| 20 | `erp_bom` | 产品 BOM | 生产 | **P0** | — | updated_at / is_deleted / auditor |
| 21 | `erp_routing` | 工艺路线 | 生产 | P1 | — | created_at / updated_at / is_deleted / creator / auditor |
| 22 | `erp_wo_main` | 生产工单主表 | 生产 | **P0** | ✅ | 通用字段已齐，补锚点 |
| 23 | `erp_wo_material` | 工单物料需求明细 | 生产 | **P0** | — | created_at / updated_at / is_deleted / creator / auditor |
| 24 | `erp_wo_process` | 工单工序执行明细 | 生产 | P1 | — | created_at / updated_at / is_deleted / creator / auditor |
| 25 | `erp_outsource_order` | 委外工单主表 | 生产 | P1 | ✅ | auditor / 锚点 |
| 26 | `erp_stock_bill_main` | 库存单据主表 | 库存 | **P0** | ✅ | 通用字段已齐，补锚点 |
| 27 | `erp_stock_bill_detail` | 库存单据明细 | 库存 | **P0** | — | created_at / updated_at / is_deleted / creator / auditor |
| 28 | `erp_stock` | 库存余额台账 | 库存 | **P0** | ✅ | created_at / is_deleted / creator / auditor |
| 29 | `erp_stock_batch` | 库存批次台账 | 库存 | **P0** | ✅ | is_deleted / creator / auditor |
| 30 | `erp_inventory_ledger` | 存货明细账 | 库存 | P1 | ✅ | created_at / updated_at / is_deleted / auditor |
| 31 | `erp_material_borrow` | 物料借用单 | 库存 | P1 | ✅ | is_deleted / auditor |
| 32 | `erp_vmi_consume` | VMI 消耗结算 | 库存 | P2 | ✅ | updated_at / is_deleted / creator / auditor |
| 33 | `erp_material_wh_param` | 物料仓库库存参数 | 预警 | **P0** | ✅ | is_deleted / creator / auditor |
| 34 | `erp_stock_alert` | 库存预警记录 | 预警 | **P0** | ✅ | created_at / updated_at / is_deleted / creator / auditor |
| 35 | `erp_post` | 岗位档案 | 人事（二期） | P1 | — | is_deleted / creator / auditor |
| 36 | `erp_attendance_record` | 员工月度考勤 | 人事（二期） | P1 | ✅ | is_deleted / auditor |
| 37 | `erp_salary_record` | 员工薪资记录 | 人事（二期） | P2 | ✅ | is_deleted / auditor |
| 38 | `erp_account_subject` | 会计科目 | 财务（二期） | P1 | — | is_deleted / creator / auditor |
| 39 | `erp_voucher_main` | 记账凭证主表 | 财务（二期） | P1 | ✅ | 通用字段已齐，补锚点 |
| 40 | `erp_voucher_detail` | 记账凭证明细 | 财务（二期） | P1 | — | created_at / updated_at / is_deleted / creator / auditor |
| 41 | `erp_account_balance` | 科目余额表 | 财务（二期） | P1 | ✅ | created_at / is_deleted / creator / auditor |
| 42 | `erp_expense_main` | 费用报销单主表 | 财务（二期） | P1 | ✅ | 通用字段已齐，补锚点 |
| 43 | `erp_expense_detail` | 费用报销单明细 | 财务（二期） | P1 | — | created_at / updated_at / is_deleted / creator / auditor |
| 44 | `erp_receivable_ledger` | 应收账款台账 | 财务（二期） | P1 | ✅ | is_deleted / creator / auditor |
| 45 | `erp_payable_ledger` | 应付账款台账 | 财务（二期） | P1 | ✅ | is_deleted / creator / auditor + **v1.2 加 2 列** |
| 46 | `erp_supplier_price` | 供应商价格主表 | U-07 采购 | **P0** | ✅ | 全 6 字段 [v1.2 新增] |
| 47 | `erp_serial_number` | 序列号台账 | U-07 库存 | **P0** | ✅ | 全 6 字段 [v1.2 新增] |
| 48 | `erp_stocktake_diff` | 盘点差异表 | U-07 库存 | **P0** | ✅ | 全 6 字段 [v1.2 新增] |
| 49 | `erp_invoice_main` | 采购发票主表 | U-07 财务 | **P0** | ✅ | 全 6 字段 [v1.2 新增] |
| 50 | `erp_invoice_detail` | 采购发票明细 | U-07 财务 | **P0** | — | 全 6 字段 [v1.2 新增]（E-02 明细不补锚点） |
| 51 | `erp_wo_byproduct` | 工单副产品表 | U-07 生产 | P1 | ✅ | 全 6 字段 [v1.2 新增] |
| 52 | `erp_wo_change_log` | 工单变更历史 | U-07 生产 | P1 | ✅ | 全 6 字段 [v1.2 新增] |
| 53 | `erp_cost_allocation` | 生产成本归集表 | U-07 财务 | P1 | ✅ | 全 6 字段 [v1.2 新增] |

> 合计 **53 张**（原 45 + U-07 新增 8）。**P0 一期必做**（含 R-14 销售回一期、U-07 支撑一期演示的 5 张新表）、P1 二期扩展、P2 亮点可选，见 §7。`erp_stock_bill_main` / `erp_payable_ledger` / `erp_material` 在 v1.2 各加列，详见 §5.11 前的表内标注。

---

## 5. 表结构详述（补齐后完整 DDL）

> 全部为 MySQL 8.0 语法，可直接执行。`-- [本轮补齐]` 标注相对原文件新增的字段/索引。**不建物理外键**（§2.4）。

### 5.1 组织与权限体系（5 张）

#### 5.1.1 `erp_department` 部门档案表

```sql
CREATE TABLE erp_department (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    dept_code VARCHAR(32) NOT NULL COMMENT '部门编码',
    dept_name VARCHAR(64) NOT NULL COMMENT '部门名称',
    parent_dept_code VARCHAR(32) DEFAULT NULL COMMENT '上级部门编码',
    dept_type VARCHAR(32) DEFAULT NULL COMMENT '部门类型：生产/采购/仓储/销售/财务/行政',
    dept_head VARCHAR(32) DEFAULT NULL COMMENT '部门负责人',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_dept_code (dept_code),
    INDEX idx_parent (parent_dept_code),
    INDEX idx_type (dept_type),
    INDEX idx_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP部门档案表';
```

#### 5.1.2 `erp_employee` 人员档案表

```sql
CREATE TABLE erp_employee (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    emp_code VARCHAR(32) NOT NULL COMMENT '人员编码（ERP用户唯一标识）',
    emp_name VARCHAR(64) NOT NULL COMMENT '人员姓名',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    post_code VARCHAR(32) DEFAULT NULL COMMENT '岗位编码',
    position VARCHAR(32) DEFAULT NULL COMMENT '岗位名称',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    email VARCHAR(64) DEFAULT NULL COMMENT '邮箱',
    login_account VARCHAR(64) NOT NULL COMMENT 'ERP登录账号',
    entry_date DATE DEFAULT NULL COMMENT '入职日期',
    regular_date DATE DEFAULT NULL COMMENT '转正日期',
    leave_date DATE DEFAULT NULL COMMENT '离职日期',
    education VARCHAR(32) DEFAULT NULL COMMENT '最高学历',
    work_years DECIMAL(4,1) DEFAULT 0 COMMENT '司龄（年）',
    id_card VARCHAR(32) DEFAULT NULL COMMENT '身份证号（脱敏存储）',
    status TINYINT DEFAULT 1 COMMENT '状态：1在职 0离职',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_emp_code (emp_code),
    UNIQUE KEY uk_login_account (login_account),
    INDEX idx_dept (dept_code),
    INDEX idx_post (post_code),
    INDEX idx_entry (entry_date),
    INDEX idx_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP人员档案表（业务员维度 emp_code 来源，T-23）';
```

#### 5.1.3 `erp_role` 角色表（R-13：data_scope 降级辅助）

```sql
CREATE TABLE erp_role (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    role_code VARCHAR(32) NOT NULL COMMENT '角色编码',
    role_name VARCHAR(64) NOT NULL COMMENT '角色名称',
    data_scope VARCHAR(16) NOT NULL DEFAULT '本人' COMMENT '数据权限范围：全部/本部门/本部门及下级/本人（R-13 降级为组织层级辅助字段，主过滤以三维为准）',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_role_code (role_code),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP角色表（R-13：data_scope 辅助，三维见 erp_data_permission）';
```

#### 5.1.4 `erp_emp_role` 人员角色关联表

```sql
CREATE TABLE erp_emp_role (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    emp_code VARCHAR(32) NOT NULL COMMENT '人员编码',
    role_code VARCHAR(32) NOT NULL COMMENT '角色编码',
    -- [本轮补齐] 通用字段
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_emp_role (emp_code, role_code),
    INDEX idx_emp (emp_code),
    INDEX idx_role (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP人员角色关联表';
```

#### 5.1.5 `erp_data_permission` 数据权限规则表（R-13 三维，保持已变更定义）

> **R-13 变更说明（用户裁决）**：权限模型以 PRD R-06「组织 + 仓库 + 业务员三维组合」为准。原 `permission_dimension`（dept/emp/warehouse）调整为 `org/warehouse/employee`，新增 `dimension_value`。本表为**权限规则定义表**，业务数据的锚点列见 §2.3。

```sql
CREATE TABLE erp_data_permission (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    role_code VARCHAR(32) NOT NULL COMMENT '角色编码',
    business_type VARCHAR(32) NOT NULL COMMENT '业务类型：purchase/sale/workorder/stock/finance/hr',
    permission_dimension VARCHAR(32) NOT NULL COMMENT '权限维度：org(组织)/warehouse(仓库)/employee(业务员)；R-13 原 dept/emp 已迁移',
    dimension_value VARCHAR(64) DEFAULT NULL COMMENT '维度取值：组织/仓库/人员编码；NULL 表示按 data_scope 动态判定',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_role_biz_dim (role_code, business_type, permission_dimension, dimension_value),
    INDEX idx_role (role_code),
    INDEX idx_dim (permission_dimension)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP数据权限规则表（R-13 三维权限）';
```

### 5.2 公共基础档案（7 张）

#### 5.2.1 `erp_material` 物料主数据表

```sql
CREATE TABLE erp_material (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    category VARCHAR(32) DEFAULT NULL COMMENT '物料分类：原材料/半成品/产成品/辅料',
    material_attr VARCHAR(16) DEFAULT NULL COMMENT '物料属性：外购/自制/委外',
    abc_class VARCHAR(8) DEFAULT NULL COMMENT 'ABC分类：A/B/C',
    valuation_method VARCHAR(32) DEFAULT '移动加权平均' COMMENT '计价方式：移动加权平均/月末一次加权平均/先进先出/个别计价',
    is_batch_manage TINYINT DEFAULT 0 COMMENT '是否批次管理：1是 0否',
    serial_managed TINYINT DEFAULT 0 COMMENT '是否序列号管理：1是 0否 [v1.2 新增 U-07]',
    is_shelf_life_manage TINYINT DEFAULT 0 COMMENT '是否效期管理：1是 0否',
    default_warehouse VARCHAR(32) DEFAULT NULL COMMENT '默认仓库编码',
    safety_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局安全库存',
    min_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局最低库存',
    max_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局最高库存',
    buyer VARCHAR(32) DEFAULT NULL COMMENT '采购员编码',
    planner VARCHAR(32) DEFAULT NULL COMMENT '计划员编码',
    cost_price DECIMAL(12,4) DEFAULT 0.0000 COMMENT '参考单位成本价',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_material_code (material_code),
    INDEX idx_category (category),
    INDEX idx_attr (material_attr),
    INDEX idx_status (status),
    INDEX idx_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP物料主数据表';
```

#### 5.2.2 `erp_warehouse` 仓库主数据表

```sql
CREATE TABLE erp_warehouse (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    warehouse_name VARCHAR(64) NOT NULL COMMENT '仓库名称',
    warehouse_type VARCHAR(32) DEFAULT NULL COMMENT '仓库类型：原材料仓/成品仓/半成品仓/车间仓/不良品仓',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '所属部门编码',
    warehouse_manager VARCHAR(32) DEFAULT NULL COMMENT '仓库负责人',
    workshop VARCHAR(32) DEFAULT NULL COMMENT '所属车间',
    address VARCHAR(255) DEFAULT NULL COMMENT '仓库地址',
    is_vmi TINYINT DEFAULT 0 COMMENT '是否VMI仓：1是 0否',
    belong_supplier VARCHAR(32) DEFAULT NULL COMMENT '归属供应商编码（VMI仓必填）',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_warehouse_code (warehouse_code),
    INDEX idx_dept (dept_code),
    INDEX idx_type (warehouse_type),
    INDEX idx_vmi (is_vmi)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP仓库主数据表（仓库维度 warehouse_code 来源，T-23）';
```

#### 5.2.3 `erp_supplier` 供应商主数据表

```sql
CREATE TABLE erp_supplier (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '供应商名称',
    supplier_type VARCHAR(32) DEFAULT NULL COMMENT '供应商分类：原材料/辅料/设备/服务',
    contact VARCHAR(32) DEFAULT NULL COMMENT '联系人',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    address VARCHAR(255) DEFAULT NULL COMMENT '地址',
    bank_name VARCHAR(128) DEFAULT NULL COMMENT '开户行',
    bank_account VARCHAR(64) DEFAULT NULL COMMENT '银行账号',
    tax_no VARCHAR(64) DEFAULT NULL COMMENT '税号',
    credit_level VARCHAR(16) DEFAULT NULL COMMENT '信用等级',
    payment_days INT DEFAULT 30 COMMENT '账期天数',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_supplier_code (supplier_code),
    INDEX idx_type (supplier_type),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP供应商主数据表';
```

#### 5.2.4 `erp_customer` 客户主数据表

```sql
CREATE TABLE erp_customer (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    customer_code VARCHAR(32) NOT NULL COMMENT '客户编码',
    customer_name VARCHAR(128) NOT NULL COMMENT '客户名称',
    customer_type VARCHAR(32) DEFAULT NULL COMMENT '客户分类：经销商/直销/终端/电商',
    contact VARCHAR(32) DEFAULT NULL COMMENT '联系人',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    address VARCHAR(255) DEFAULT NULL COMMENT '收货地址',
    bank_name VARCHAR(128) DEFAULT NULL COMMENT '开户行',
    bank_account VARCHAR(64) DEFAULT NULL COMMENT '银行账号',
    tax_no VARCHAR(64) DEFAULT NULL COMMENT '税号',
    credit_level VARCHAR(16) DEFAULT NULL COMMENT '信用等级',
    credit_limit DECIMAL(18,6) DEFAULT 0.0000 COMMENT '信用额度',
    payment_days INT DEFAULT 30 COMMENT '账期天数',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_customer_code (customer_code),
    INDEX idx_type (customer_type),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP客户主数据表';
```

#### 5.2.5 `erp_workshop` 车间 / 工作中心档案表

```sql
CREATE TABLE erp_workshop (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    workshop_code VARCHAR(32) NOT NULL COMMENT '车间/工作中心编码',
    workshop_name VARCHAR(64) NOT NULL COMMENT '车间/工作中心名称',
    workshop_type VARCHAR(32) NOT NULL COMMENT '类型：加工车间/装配车间/委外车间/质检工位',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    manager VARCHAR(32) DEFAULT NULL COMMENT '车间负责人',
    capacity_per_day DECIMAL(12,4) DEFAULT NULL COMMENT '日产能（标准工时/产量）',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_workshop_code (workshop_code),
    INDEX idx_dept (dept_code),
    INDEX idx_type (workshop_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='车间/工作中心档案表';
```

#### 5.2.6 `erp_process` 工序档案表

```sql
CREATE TABLE erp_process (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    process_code VARCHAR(32) NOT NULL COMMENT '工序编码',
    process_name VARCHAR(64) NOT NULL COMMENT '工序名称',
    process_type VARCHAR(32) DEFAULT NULL COMMENT '工序类型：加工/装配/检验/包装',
    standard_hour DECIMAL(8,4) DEFAULT NULL COMMENT '标准工时（小时）',
    default_workshop VARCHAR(32) DEFAULT NULL COMMENT '默认执行车间',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_process_code (process_code),
    INDEX idx_type (process_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工序档案表';
```

#### 5.2.7 `erp_outsource_supplier` 委外商档案表

```sql
CREATE TABLE erp_outsource_supplier (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    supplier_code VARCHAR(32) NOT NULL COMMENT '委外商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '委外商名称',
    cooperate_type VARCHAR(32) DEFAULT NULL COMMENT '合作类型：来料加工/包工包料',
    contact VARCHAR(32) DEFAULT NULL COMMENT '联系人',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    settlement_method VARCHAR(32) DEFAULT NULL COMMENT '结算方式：按月结算/按单结算',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_supplier_code (supplier_code),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='委外商档案表';
```

### 5.3 计划管理模块（1 张）

#### 5.3.1 `erp_mrp_plan` 物料需求计划表

```sql
CREATE TABLE erp_mrp_plan (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    plan_no VARCHAR(32) NOT NULL COMMENT '计划单号',
    plan_date DATE NOT NULL COMMENT '计划日期',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    plan_type VARCHAR(16) NOT NULL COMMENT '计划类型：采购建议/生产建议/委外建议',
    require_qty DECIMAL(14,4) NOT NULL COMMENT '需求数量',
    suggest_supplier VARCHAR(32) DEFAULT NULL COMMENT '建议供应商/委外商',
    require_date DATE NOT NULL COMMENT '需求日期',
    plan_status VARCHAR(16) NOT NULL DEFAULT '待确认' COMMENT '状态：待确认/已下达/已关闭',
    source_type VARCHAR(32) DEFAULT NULL COMMENT '需求来源：销售订单/预测/安全库存',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号',
    converted_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已转执行单据数量',
    creator VARCHAR(32) NOT NULL COMMENT '计划员（制单人）',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    -- [本轮补齐] 三维权限锚点（T-23 取交集）
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点（计划员）[本轮补齐]',
    UNIQUE KEY uk_plan_no (plan_no),
    INDEX idx_material (material_code),
    INDEX idx_type (plan_type),
    INDEX idx_status (plan_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='MRP物料需求计划表';
```

### 5.4 采购管理模块（4 张）

#### 5.4.1 `erp_pr_main` 采购请购单主表

```sql
CREATE TABLE erp_pr_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    pr_no VARCHAR(32) NOT NULL COMMENT '请购单号',
    dept_code VARCHAR(32) NOT NULL COMMENT '申请部门编码（业务字段）',
    applicant VARCHAR(32) NOT NULL COMMENT '申请人',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    total_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '请购总数量',
    total_estimate_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '预估总金额',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '状态：已创建/已审核/部分转单/全部转单/已关闭/已驳回',
    require_date DATE DEFAULT NULL COMMENT '需求日期',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号（MRP计划）',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 三维权限锚点（与已有 dept_code 业务字段隔离，避免撞车）
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← applicant [本轮补齐]',
    UNIQUE KEY uk_pr_no (pr_no),
    INDEX idx_dept (dept_code),
    INDEX idx_applicant (applicant),
    INDEX idx_status (bill_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购请购单主表';
```

#### 5.4.2 `erp_pr_detail` 采购请购单明细表

```sql
CREATE TABLE erp_pr_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    pr_no VARCHAR(32) NOT NULL COMMENT '请购单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    pr_qty DECIMAL(14,4) NOT NULL COMMENT '请购数量',
    converted_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已转采购订单数量',
    estimate_price DECIMAL(12,4) DEFAULT NULL COMMENT '预估单价',
    require_date DATE DEFAULT NULL COMMENT '需求日期',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段（明细随主表过滤，不补三维锚点）
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_pr_line (pr_no, line_no),
    INDEX idx_pr (pr_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购请购单明细表';
```

#### 5.4.3 `erp_po_main` 采购订单主表（P0）

```sql
CREATE TABLE erp_po_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '采购订单号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '供应商名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '采购部门编码（业务字段）',
    buyer_code VARCHAR(32) NOT NULL COMMENT '采购员编码（业务字段）',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    total_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '订单总数量',
    total_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '订单总金额（不含税）',
    tax_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '税额',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '单据状态：已创建/已审核/部分到货/全部到货/已关闭',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号（请购单/MRP计划）',
    require_date DATE DEFAULT NULL COMMENT '整体要求到货日期',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 三维权限锚点；值来源：dept_code / 入库仓库 / buyer_code
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← erp_po_detail.warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← buyer_code [本轮补齐]',
    UNIQUE KEY uk_order_no (order_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_dept (dept_code),
    INDEX idx_buyer (buyer_code),
    INDEX idx_status (bill_status),
    INDEX idx_require_date (require_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单主表（演示脚本呆滞/交期预警场景）';
```

#### 5.4.4 `erp_po_detail` 采购订单明细表（P0）

```sql
CREATE TABLE erp_po_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '采购订单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    order_qty DECIMAL(14,4) NOT NULL COMMENT '采购数量',
    unit_price DECIMAL(12,4) NOT NULL COMMENT '不含税单价',
    line_amount DECIMAL(16,4) NOT NULL COMMENT '行金额',
    received_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已到货数量',
    unreceived_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '未到货数量',
    require_date DATE DEFAULT NULL COMMENT '本行要求到货日期',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '入库仓库编码',
    source_pr_no VARCHAR(32) DEFAULT NULL COMMENT '来源请购单号',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [本轮补齐] 通用字段（明细随主表过滤，不补三维锚点）
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_order_line (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code),
    INDEX idx_warehouse (warehouse_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单明细表';
```

### 5.5 销售管理模块（2 张，R-14 提到一期）

#### 5.5.1 `erp_so_main` 销售订单主表（P0 / R-14）

```sql
CREATE TABLE erp_so_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '销售订单号',
    customer_code VARCHAR(32) NOT NULL COMMENT '客户编码',
    customer_name VARCHAR(128) NOT NULL COMMENT '客户名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '销售部门编码（业务字段）',
    salesman_code VARCHAR(32) NOT NULL COMMENT '销售员编码（业务字段）',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    total_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '订单总数量',
    total_amount DECIMAL(18,6) DEFAULT 0.0000 COMMENT '订单总金额（不含税）',
    tax_amount DECIMAL(18,6) DEFAULT 0.0000 COMMENT '税额',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '单据状态：已创建/已审核/部分发货/全部发货/已关闭',
    delivery_date DATE DEFAULT NULL COMMENT '整体交货日期',
    delivery_address VARCHAR(255) DEFAULT NULL COMMENT '收货地址',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 三维权限锚点；值来源：dept_code / 出库仓库 / salesman_code
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← erp_so_detail.warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← salesman_code [本轮补齐]',
    UNIQUE KEY uk_order_no (order_no),
    INDEX idx_customer (customer_code),
    INDEX idx_dept (dept_code),
    INDEX idx_salesman (salesman_code),
    INDEX idx_status (bill_status),
    INDEX idx_delivery_date (delivery_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='销售订单主表（R-14 提到一期）';
```

#### 5.5.2 `erp_so_detail` 销售订单明细表（P0 / R-14）

```sql
CREATE TABLE erp_so_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '销售订单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    order_qty DECIMAL(14,4) NOT NULL COMMENT '订单数量',
    delivered_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已发货数量',
    undelivered_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '未发货数量',
    unit_price DECIMAL(16,6) NOT NULL COMMENT '不含税单价',
    line_amount DECIMAL(18,6) NOT NULL COMMENT '行金额',
    delivery_date DATE DEFAULT NULL COMMENT '本行交货日期',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '出库仓库',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_order_line (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code),
    INDEX idx_warehouse (warehouse_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='销售订单明细表（R-14 提到一期）';
```

### 5.6 生产管理模块（6 张）

#### 5.6.1 `erp_bom` 产品 BOM 表（P0）

```sql
CREATE TABLE erp_bom (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    bom_id VARCHAR(32) NOT NULL COMMENT 'BOM唯一ID',
    bom_version VARCHAR(32) NOT NULL DEFAULT 'V1.0' COMMENT 'BOM版本号',
    product_code VARCHAR(32) NOT NULL COMMENT '父项产品编码（成品/半成品）',
    product_name VARCHAR(128) NOT NULL COMMENT '父项产品名称',
    child_material_code VARCHAR(32) NOT NULL COMMENT '子项物料编码',
    child_material_name VARCHAR(128) NOT NULL COMMENT '子项物料名称',
    child_material_type VARCHAR(32) NOT NULL COMMENT '子项类型：自制/外购/委外',
    unit VARCHAR(16) NOT NULL COMMENT '子项计量单位',
    dosage DECIMAL(14,4) NOT NULL COMMENT '单位用量（生产1个父项所需数量）',
    loss_rate DECIMAL(6,4) DEFAULT 0.0000 COMMENT '损耗率',
    bom_level INT NOT NULL DEFAULT 1 COMMENT 'BOM层级：0成品 1一级子件 2二级子件',
    parent_bom_id VARCHAR(32) DEFAULT NULL COMMENT '上级BOM ID',
    effective_date DATE NOT NULL COMMENT '生效日期',
    expire_date DATE DEFAULT NULL COMMENT '失效日期',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    creator VARCHAR(32) DEFAULT NULL COMMENT '创建人',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    UNIQUE KEY uk_prod_version_child (product_code, bom_version, child_material_code),
    INDEX idx_product (product_code),
    INDEX idx_bom_id (bom_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品BOM表（支持多层级多子项；BOM缺料计算数据源）';
```

#### 5.6.2 `erp_routing` 产品工艺路线表

```sql
CREATE TABLE erp_routing (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    routing_id VARCHAR(32) NOT NULL COMMENT '工艺路线ID',
    product_code VARCHAR(32) NOT NULL COMMENT '产品编码',
    routing_version VARCHAR(32) DEFAULT 'V1.0' COMMENT '工艺版本',
    seq_no INT NOT NULL COMMENT '工序顺序号',
    process_code VARCHAR(32) NOT NULL COMMENT '工序编码',
    process_name VARCHAR(64) NOT NULL COMMENT '工序名称',
    workshop_code VARCHAR(32) NOT NULL COMMENT '执行车间编码',
    standard_hour DECIMAL(8,4) NOT NULL COMMENT '单件标准工时',
    is_inspection TINYINT DEFAULT 0 COMMENT '是否质检工序：1是 0否',
    is_key_process TINYINT DEFAULT 0 COMMENT '是否关键工序：1是 0否',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_prod_version_seq (product_code, routing_version, seq_no),
    INDEX idx_routing_id (routing_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品工艺路线表';
```

#### 5.6.3 `erp_wo_main` 生产工单主表（P0）

```sql
CREATE TABLE erp_wo_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '工单号',
    product_code VARCHAR(32) NOT NULL COMMENT '产品编码',
    product_name VARCHAR(128) NOT NULL COMMENT '产品名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    plan_qty DECIMAL(14,4) NOT NULL COMMENT '计划生产数量',
    finish_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已完工入库数量',
    scrap_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '报废数量',
    workshop_code VARCHAR(32) NOT NULL COMMENT '生产车间编码',
    workshop_name VARCHAR(64) NOT NULL COMMENT '车间名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码（业务字段）',
    planner_code VARCHAR(32) NOT NULL COMMENT '计划员编码（业务字段）',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    plan_start_date DATE NOT NULL COMMENT '计划开工日期',
    plan_end_date DATE NOT NULL COMMENT '计划完工日期',
    actual_start_date DATE DEFAULT NULL COMMENT '实际开工日期',
    actual_end_date DATE DEFAULT NULL COMMENT '实际完工日期',
    bill_status VARCHAR(16) NOT NULL DEFAULT '计划' COMMENT '工单状态：计划/已下达/执行中/已完工/已关闭',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号（销售订单/MRP计划）',
    bom_version VARCHAR(32) DEFAULT NULL COMMENT '使用BOM版本',
    routing_version VARCHAR(32) DEFAULT NULL COMMENT '使用工艺版本',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 三维权限锚点；值来源：dept_code / 发料仓库 / planner_code
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← erp_wo_material.warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← planner_code [本轮补齐]',
    UNIQUE KEY uk_order_no (order_no),
    INDEX idx_workshop (workshop_code),
    INDEX idx_dept (dept_code),
    INDEX idx_planner (planner_code),
    INDEX idx_status (bill_status),
    INDEX idx_plan_end (plan_end_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='生产工单主表（延期工单/缺料计算场景）';
```

#### 5.6.4 `erp_wo_material` 工单物料需求明细表（P0）

```sql
CREATE TABLE erp_wo_material (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '工单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '子项物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '子项物料名称',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    require_qty DECIMAL(14,4) NOT NULL COMMENT '需求总数量（含损耗）',
    picked_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已领料数量',
    unpicked_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '未领料数量',
    loss_rate DECIMAL(6,4) DEFAULT 0.0000 COMMENT '损耗率',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '发料仓库',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_wo_line (order_no, line_no),
    INDEX idx_wo (order_no),
    INDEX idx_material (material_code),
    INDEX idx_warehouse (warehouse_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单物料需求明细表';
```

#### 5.6.5 `erp_wo_process` 工单工序执行明细表

```sql
CREATE TABLE erp_wo_process (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '工单号',
    seq_no INT NOT NULL COMMENT '工序顺序号',
    process_code VARCHAR(32) NOT NULL COMMENT '工序编码',
    process_name VARCHAR(64) NOT NULL COMMENT '工序名称',
    workshop_code VARCHAR(32) NOT NULL COMMENT '执行车间',
    plan_qty DECIMAL(14,4) NOT NULL COMMENT '计划加工数量',
    finish_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已完工数量',
    scrap_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '报废数量',
    plan_start_time DATETIME DEFAULT NULL COMMENT '计划开始时间',
    plan_end_time DATETIME DEFAULT NULL COMMENT '计划完成时间',
    actual_start_time DATETIME DEFAULT NULL COMMENT '实际开始时间',
    actual_end_time DATETIME DEFAULT NULL COMMENT '实际完成时间',
    process_status VARCHAR(16) NOT NULL DEFAULT '待加工' COMMENT '工序状态：待加工/加工中/已完工/已质检/延期',
    operator VARCHAR(32) DEFAULT NULL COMMENT '操作工',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_wo_seq (order_no, seq_no),
    INDEX idx_wo (order_no),
    INDEX idx_status (process_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单工序执行明细表';
```

#### 5.6.6 `erp_outsource_order` 委外工单主表

```sql
CREATE TABLE erp_outsource_order (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '委外工单号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '委外商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '委外商名称',
    product_code VARCHAR(32) NOT NULL COMMENT '加工产品编码',
    product_name VARCHAR(128) NOT NULL COMMENT '加工产品名称',
    plan_qty DECIMAL(14,4) NOT NULL COMMENT '计划加工数量',
    finish_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已完工入库数量',
    unit_process_fee DECIMAL(12,4) DEFAULT 0.0000 COMMENT '单位加工费',
    total_fee DECIMAL(16,4) DEFAULT 0.0000 COMMENT '总加工费',
    plan_send_date DATE DEFAULT NULL COMMENT '计划发料日期',
    plan_receive_date DATE DEFAULT NULL COMMENT '计划完工日期',
    actual_send_date DATE DEFAULT NULL COMMENT '实际发料日期',
    actual_receive_date DATE DEFAULT NULL COMMENT '实际完工日期',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '状态：已创建/已发料/加工中/部分入库/全部入库/已关闭',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单号（MRP计划）',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← creator [本轮补齐]',
    UNIQUE KEY uk_order_no (order_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_status (bill_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='委外工单主表';
```

### 5.7 库存与存货核算模块（7 张）

#### 5.7.1 `erp_stock_bill_main` 库存单据主表（P0）

```sql
CREATE TABLE erp_stock_bill_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    bill_no VARCHAR(32) NOT NULL COMMENT '单据号',
    bill_type VARCHAR(32) NOT NULL COMMENT '单据类型：采购入库/生产入库/领料出库/销售出库/其他入库/其他出库',
    direction VARCHAR(8) NOT NULL COMMENT '出入方向：in入库 out出库',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码（业务字段）',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '部门编码（业务字段）',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    related_bill_no VARCHAR(32) DEFAULT NULL COMMENT '关联单据号（采购单/工单号/销售单）',
    total_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '单据总数量',
    total_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '单据总金额',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '单据状态：已创建/已审核/已关闭',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    -- [v1.2 新增 / v1.3 归位] U-07：签收 / 退货 / 红字发票 / 退款状态（6 列）← 原误植于 erp_pr_main，v1.3 归位
    sign_status VARCHAR(16) DEFAULT NULL COMMENT '签收状态：待签收/已签收/拒收 [v1.2 新增]',
    sign_time DATETIME DEFAULT NULL COMMENT '签收时间 [v1.2 新增]',
    sign_by VARCHAR(32) DEFAULT NULL COMMENT '签收人 [v1.2 新增]',
    return_reason VARCHAR(255) DEFAULT NULL COMMENT '退货原因 [v1.2 新增]',
    red_invoice_flag TINYINT DEFAULT 0 COMMENT '红字发票标记：1是 0否 [v1.2 新增]',
    refund_status VARCHAR(16) DEFAULT NULL COMMENT '退款状态：未退款/部分退款/已退款 [v1.2 新增]',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 三维权限锚点；值来源：dept_code / warehouse_code / creator
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← creator [本轮补齐]',
    UNIQUE KEY uk_bill_no (bill_no),
    INDEX idx_warehouse (warehouse_code),
    INDEX idx_type (bill_type),
    INDEX idx_related (related_bill_no),
    INDEX idx_status (bill_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存单据主表';
```

#### 5.7.2 `erp_stock_bill_detail` 库存单据明细表（P0）

```sql
CREATE TABLE erp_stock_bill_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    bill_no VARCHAR(32) NOT NULL COMMENT '单据号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    qty DECIMAL(14,4) NOT NULL COMMENT '出入库数量',
    unit_price DECIMAL(12,4) DEFAULT 0.0000 COMMENT '单位成本',
    line_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '行金额',
    batch_no VARCHAR(32) DEFAULT NULL COMMENT '批次号（批次管理物料必填）',
    produce_date DATE DEFAULT NULL COMMENT '生产日期',
    expire_date DATE DEFAULT NULL COMMENT '有效期至',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_bill_line (bill_no, line_no),
    INDEX idx_bill (bill_no),
    INDEX idx_material (material_code),
    INDEX idx_batch (batch_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存单据明细表';
```

#### 5.7.3 `erp_stock` 库存余额台账表（P0）

```sql
CREATE TABLE erp_stock (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码（业务字段）',
    stock_qty DECIMAL(14,4) NOT NULL DEFAULT 0.0000 COMMENT '账面库存数量',
    locked_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '锁定数量',
    occupy_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '销售占用数量',
    available_qty DECIMAL(14,4) NOT NULL DEFAULT 0.0000 COMMENT '可用数量 = 账面 - 锁定 - 销售占用',
    unit_cost DECIMAL(12,4) DEFAULT 0.0000 COMMENT '结存单位成本',
    stock_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '库存金额',
    last_in_date DATE DEFAULT NULL COMMENT '最近入库日期',
    last_out_date DATE DEFAULT NULL COMMENT '最近出库日期',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    -- [本轮补齐] 通用字段 + 三维锚点（呆滞物料判定：last_out_date + slow_days）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← erp_warehouse.dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← erp_material_wh_param.owner_code [本轮补齐]',
    UNIQUE KEY uk_mat_wh (material_code, warehouse_code),
    INDEX idx_last_out_date (last_out_date),
    INDEX idx_warehouse (warehouse_code),
    INDEX idx_material (material_code),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存余额台账表（现存量/呆滞料查询主表）';
```

#### 5.7.4 `erp_stock_batch` 库存批次台账表（P0）

```sql
CREATE TABLE erp_stock_batch (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    batch_no VARCHAR(32) NOT NULL COMMENT '批次号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    source_bill_no VARCHAR(32) NOT NULL COMMENT '来源入库单号',
    in_qty DECIMAL(14,4) NOT NULL COMMENT '入库总数量',
    remain_qty DECIMAL(14,4) NOT NULL COMMENT '剩余可用数量',
    unit_cost DECIMAL(16,6) NOT NULL COMMENT '入库单位成本',
    remain_amount DECIMAL(18,6) NOT NULL COMMENT '剩余库存金额',
    in_date DATE NOT NULL COMMENT '入库日期',
    produce_date DATE DEFAULT NULL COMMENT '生产日期',
    expire_date DATE DEFAULT NULL COMMENT '有效期至（效期管理物料）',
    supplier_code VARCHAR(32) DEFAULT NULL COMMENT '供应商编码（采购入库批次）',
    status TINYINT DEFAULT 1 COMMENT '状态：1可用 0已用完',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [本轮补齐]',
    UNIQUE KEY uk_batch_mat_wh (batch_no, material_code, warehouse_code),
    INDEX idx_mat_wh (material_code, warehouse_code),
    INDEX idx_expire (expire_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存批次台账表（批次追溯/效期预警）';
```

#### 5.7.5 `erp_inventory_ledger` 存货明细账

```sql
CREATE TABLE erp_inventory_ledger (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(64) NOT NULL COMMENT '流水号',
    bill_no VARCHAR(32) NOT NULL COMMENT '关联单据号',
    bill_line_no INT DEFAULT NULL COMMENT '关联单据行号',
    bill_type VARCHAR(32) NOT NULL COMMENT '单据类型',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    batch_no VARCHAR(32) DEFAULT NULL COMMENT '批次号',
    direction VARCHAR(8) NOT NULL COMMENT '出入方向：in入库 out出库',
    qty DECIMAL(14,4) NOT NULL COMMENT '出入库数量',
    unit_price DECIMAL(16,6) NOT NULL COMMENT '单位成本',
    amount DECIMAL(18,6) NOT NULL COMMENT '出入库金额',
    balance_qty DECIMAL(14,4) NOT NULL COMMENT '结存数量',
    balance_price DECIMAL(16,6) NOT NULL COMMENT '结存单价',
    balance_amount DECIMAL(18,6) NOT NULL COMMENT '结存金额',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    bookkeeping_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '记账时间',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← creator [本轮补齐]',
    UNIQUE KEY uk_ledger_no (ledger_no),
    INDEX idx_material_wh (material_code, warehouse_code),
    INDEX idx_bill (bill_no),
    INDEX idx_book_time (bookkeeping_time),
    INDEX idx_batch (batch_no),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='存货明细账（成本台账）';
```

#### 5.7.6 `erp_material_borrow` 物料借用单

```sql
CREATE TABLE erp_material_borrow (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    borrow_no VARCHAR(32) NOT NULL COMMENT '借用单号',
    borrow_dept VARCHAR(32) NOT NULL COMMENT '借用部门',
    borrower VARCHAR(32) NOT NULL COMMENT '借用人',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    borrow_qty DECIMAL(14,4) NOT NULL COMMENT '借用数量',
    return_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已归还数量',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '借出仓库',
    borrow_date DATE NOT NULL COMMENT '借用日期',
    plan_return_date DATE NOT NULL COMMENT '计划归还日期',
    actual_return_date DATE DEFAULT NULL COMMENT '实际归还日期',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已借出' COMMENT '状态：已借出/部分归还/全部归还/已逾期',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← borrow_dept [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← borrower [本轮补齐]',
    UNIQUE KEY uk_borrow_no (borrow_no),
    INDEX idx_borrower (borrower),
    INDEX idx_status (bill_status),
    INDEX idx_return_date (plan_return_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='物料借用单';
```

#### 5.7.7 `erp_vmi_consume` VMI 库存消耗结算表

```sql
CREATE TABLE erp_vmi_consume (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    consume_no VARCHAR(32) NOT NULL COMMENT '消耗单号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT 'VMI仓库编码',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    consume_qty DECIMAL(14,4) NOT NULL COMMENT '消耗数量',
    unit_price DECIMAL(12,4) NOT NULL COMMENT '结算单价',
    total_amount DECIMAL(16,4) NOT NULL COMMENT '结算金额',
    consume_date DATE NOT NULL COMMENT '消耗日期',
    related_bill_no VARCHAR(32) DEFAULT NULL COMMENT '关联领用单据号',
    settle_status VARCHAR(16) NOT NULL DEFAULT '未结算' COMMENT '结算状态：未结算/已对账/已开票/已付款',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [本轮补齐]',
    UNIQUE KEY uk_consume_no (consume_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_status (settle_status),
    INDEX idx_consume_date (consume_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='VMI库存消耗结算表';
```

### 5.8 库存预警体系（2 张）

#### 5.8.1 `erp_material_wh_param` 物料仓库库存参数表（P0）

```sql
CREATE TABLE erp_material_wh_param (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    safety_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '安全库存',
    min_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '最低库存（低于触发缺货预警）',
    max_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '最高库存（高于触发超储预警）',
    slow_days INT DEFAULT 90 COMMENT '呆滞天数阈值（演示脚本 90 天）',
    expire_warn_days INT DEFAULT 30 COMMENT '效期预警天数（到期前N天预警）',
    is_enable_alert TINYINT DEFAULT 1 COMMENT '是否启用预警：1是 0否',
    owner_code VARCHAR(32) DEFAULT NULL COMMENT '物料负责人（仓管员/计划员）',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← owner_code [本轮补齐]',
    UNIQUE KEY uk_mat_wh (material_code, warehouse_code),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='物料仓库库存参数表（预警配置；呆滞/缺货/超储/效期阈值）';
```

#### 5.8.2 `erp_stock_alert` 库存预警记录表（P0）

```sql
CREATE TABLE erp_stock_alert (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    alert_no VARCHAR(32) NOT NULL COMMENT '预警单号',
    alert_type VARCHAR(32) NOT NULL COMMENT '预警类型：缺货预警/超储预警/呆滞预警/效期预警',
    alert_level VARCHAR(16) NOT NULL DEFAULT '一般' COMMENT '预警级别：一般/重要/紧急',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    warehouse_name VARCHAR(64) NOT NULL COMMENT '仓库名称',
    batch_no VARCHAR(32) DEFAULT NULL COMMENT '涉及批次（效期/呆滞预警）',
    current_value DECIMAL(16,4) NOT NULL COMMENT '当前值（当前库存/呆滞天数/剩余效期天数）',
    threshold_value DECIMAL(16,4) NOT NULL COMMENT '阈值（最低库存/呆滞天数阈值/效期预警天数）',
    diff_value DECIMAL(16,4) NOT NULL COMMENT '差值（缺口数量/超储数量/超期天数）',
    handle_status VARCHAR(16) NOT NULL DEFAULT '待处理' COMMENT '处理状态：待处理/处理中/已关闭',
    handler VARCHAR(32) DEFAULT NULL COMMENT '处理人',
    handle_time DATETIME DEFAULT NULL COMMENT '处理时间',
    handle_remark VARCHAR(500) DEFAULT NULL COMMENT '处理备注',
    trigger_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '触发时间',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点 ← warehouse_code [本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← handler [本轮补齐]',
    UNIQUE KEY uk_alert_no (alert_no),
    INDEX idx_type (alert_type),
    INDEX idx_status (handle_status),
    INDEX idx_mat_wh (material_code, warehouse_code),
    INDEX idx_trigger_time (trigger_time),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存预警记录表（AI 风险分析核心数据源）';
```

### 5.9 人事管理模块（3 张，二期扩展）

#### 5.9.1 `erp_post` 岗位档案表

```sql
CREATE TABLE erp_post (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    post_code VARCHAR(32) NOT NULL COMMENT '岗位编码',
    post_name VARCHAR(64) NOT NULL COMMENT '岗位名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    post_level VARCHAR(32) DEFAULT NULL COMMENT '岗位等级',
    post_type VARCHAR(32) DEFAULT NULL COMMENT '岗位类型：管理岗/技术岗/操作岗/职能岗',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    UNIQUE KEY uk_post_code (post_code),
    INDEX idx_dept (dept_code),
    INDEX idx_type (post_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='岗位档案表';
```

#### 5.9.2 `erp_attendance_record` 员工月度考勤表

```sql
CREATE TABLE erp_attendance_record (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    record_no VARCHAR(32) NOT NULL COMMENT '考勤记录单号',
    emp_code VARCHAR(32) NOT NULL COMMENT '人员编码',
    emp_name VARCHAR(64) NOT NULL COMMENT '人员姓名',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门',
    attend_month VARCHAR(7) NOT NULL COMMENT '考勤月份：YYYY-MM',
    work_days DECIMAL(4,1) DEFAULT 0 COMMENT '应出勤天数',
    actual_days DECIMAL(4,1) DEFAULT 0 COMMENT '实际出勤天数',
    late_times INT DEFAULT 0 COMMENT '迟到次数',
    early_leave_times INT DEFAULT 0 COMMENT '早退次数',
    absent_days DECIMAL(4,1) DEFAULT 0 COMMENT '旷工天数',
    leave_days DECIMAL(4,1) DEFAULT 0 COMMENT '请假天数',
    overtime_hours DECIMAL(6,1) DEFAULT 0 COMMENT '加班时长（小时）',
    status VARCHAR(16) DEFAULT '已确认' COMMENT '状态：草稿/已确认/已审核',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（人事域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← emp_code [本轮补齐]',
    UNIQUE KEY uk_emp_month (emp_code, attend_month),
    INDEX idx_dept (dept_code),
    INDEX idx_month (attend_month),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='员工月度考勤表';
```

#### 5.9.3 `erp_salary_record` 员工薪资记录表

```sql
CREATE TABLE erp_salary_record (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    salary_no VARCHAR(32) NOT NULL COMMENT '薪资单号',
    emp_code VARCHAR(32) NOT NULL COMMENT '人员编码',
    emp_name VARCHAR(64) NOT NULL COMMENT '人员姓名',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门',
    salary_month VARCHAR(7) NOT NULL COMMENT '薪资月份：YYYY-MM',
    base_salary DECIMAL(12,2) DEFAULT 0 COMMENT '基本工资',
    performance_salary DECIMAL(12,2) DEFAULT 0 COMMENT '绩效工资',
    allowance DECIMAL(12,2) DEFAULT 0 COMMENT '补贴合计',
    overtime_fee DECIMAL(12,2) DEFAULT 0 COMMENT '加班费',
    social_personal DECIMAL(12,2) DEFAULT 0 COMMENT '社保个人部分',
    fund_personal DECIMAL(12,2) DEFAULT 0 COMMENT '公积金个人部分',
    tax DECIMAL(12,2) DEFAULT 0 COMMENT '个税',
    other_deduction DECIMAL(12,2) DEFAULT 0 COMMENT '其他扣款',
    total_salary DECIMAL(12,2) DEFAULT 0 COMMENT '应发工资',
    real_salary DECIMAL(12,2) DEFAULT 0 COMMENT '实发工资',
    status VARCHAR(16) DEFAULT '已核算' COMMENT '状态：已核算/已审核/已发放',
    creator VARCHAR(32) DEFAULT NULL COMMENT '核算人',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（人事域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← emp_code [本轮补齐]',
    UNIQUE KEY uk_emp_month (emp_code, salary_month),
    INDEX idx_dept (dept_code),
    INDEX idx_month (salary_month),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='员工薪资记录表（敏感：字段级脱敏 L3 重点对象）';
```

### 5.10 财务管理模块（8 张，二期扩展）

#### 5.10.1 `erp_account_subject` 会计科目表

```sql
CREATE TABLE erp_account_subject (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    subject_code VARCHAR(32) NOT NULL COMMENT '科目编码',
    subject_name VARCHAR(128) NOT NULL COMMENT '科目名称',
    mnemonic_code VARCHAR(32) DEFAULT NULL COMMENT '助记码',
    subject_type VARCHAR(32) NOT NULL COMMENT '科目类型：资产/负债/共同/权益/成本/损益',
    balance_direction VARCHAR(8) NOT NULL DEFAULT '借' COMMENT '余额方向：借/贷',
    subject_level INT NOT NULL DEFAULT 1 COMMENT '科目级次',
    parent_subject_code VARCHAR(32) DEFAULT NULL COMMENT '上级科目编码',
    is_cash TINYINT DEFAULT 0 COMMENT '是否现金科目：1是 0否',
    is_auxiliary TINYINT DEFAULT 0 COMMENT '是否辅助核算：1是 0否',
    auxiliary_type VARCHAR(64) DEFAULT NULL COMMENT '辅助核算类型：客户/供应商/部门/人员',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    UNIQUE KEY uk_subject_code (subject_code),
    INDEX idx_type (subject_type),
    INDEX idx_parent (parent_subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会计科目表';
```

#### 5.10.2 `erp_voucher_main` 记账凭证主表

```sql
CREATE TABLE erp_voucher_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    voucher_no VARCHAR(32) NOT NULL COMMENT '凭证编号',
    voucher_word VARCHAR(8) DEFAULT '记' COMMENT '凭证字：记/收/付/转',
    period VARCHAR(7) NOT NULL COMMENT '会计期间：YYYY-MM',
    voucher_date DATE NOT NULL COMMENT '凭证日期',
    attachment_count INT DEFAULT 0 COMMENT '附件张数',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    bookkeeper VARCHAR(32) DEFAULT NULL COMMENT '记账人',
    book_time DATETIME DEFAULT NULL COMMENT '记账时间',
    total_debit DECIMAL(18,2) DEFAULT 0 COMMENT '借方合计',
    total_credit DECIMAL(18,2) DEFAULT 0 COMMENT '贷方合计',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '状态：已创建/已审核/已记账/已作废',
    source_bill_type VARCHAR(32) DEFAULT NULL COMMENT '来源单据类型',
    source_bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源单据号',
    remark VARCHAR(500) DEFAULT NULL COMMENT '摘要',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（财务域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← creator [本轮补齐]',
    UNIQUE KEY uk_voucher_no (voucher_no),
    INDEX idx_period (period),
    INDEX idx_status (bill_status),
    INDEX idx_creator (creator),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='记账凭证主表';
```

#### 5.10.3 `erp_voucher_detail` 记账凭证明细表

```sql
CREATE TABLE erp_voucher_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    voucher_no VARCHAR(32) NOT NULL COMMENT '凭证编号',
    line_no INT NOT NULL COMMENT '行号',
    subject_code VARCHAR(32) NOT NULL COMMENT '科目编码',
    subject_name VARCHAR(128) NOT NULL COMMENT '科目名称',
    digest VARCHAR(255) NOT NULL COMMENT '摘要',
    debit_amount DECIMAL(18,2) DEFAULT 0 COMMENT '借方金额',
    credit_amount DECIMAL(18,2) DEFAULT 0 COMMENT '贷方金额',
    customer_code VARCHAR(32) DEFAULT NULL COMMENT '客户辅助核算',
    supplier_code VARCHAR(32) DEFAULT NULL COMMENT '供应商辅助核算',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '部门辅助核算',
    emp_code VARCHAR(32) DEFAULT NULL COMMENT '人员辅助核算',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_voucher_line (voucher_no, line_no),
    INDEX idx_voucher (voucher_no),
    INDEX idx_subject (subject_code),
    INDEX idx_dept (dept_code),
    INDEX idx_emp (emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='记账凭证明细表';
```

#### 5.10.4 `erp_account_balance` 科目余额表

```sql
CREATE TABLE erp_account_balance (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    period VARCHAR(7) NOT NULL COMMENT '会计期间：YYYY-MM',
    subject_code VARCHAR(32) NOT NULL COMMENT '科目编码',
    subject_name VARCHAR(128) NOT NULL COMMENT '科目名称',
    begin_debit DECIMAL(18,2) DEFAULT 0 COMMENT '期初借方余额',
    begin_credit DECIMAL(18,2) DEFAULT 0 COMMENT '期初贷方余额',
    current_debit DECIMAL(18,2) DEFAULT 0 COMMENT '本期借方发生额',
    current_credit DECIMAL(18,2) DEFAULT 0 COMMENT '本期贷方发生额',
    end_debit DECIMAL(18,2) DEFAULT 0 COMMENT '期末借方余额',
    end_credit DECIMAL(18,2) DEFAULT 0 COMMENT '期末贷方余额',
    year_debit DECIMAL(18,2) DEFAULT 0 COMMENT '本年借方累计',
    year_credit DECIMAL(18,2) DEFAULT 0 COMMENT '本年贷方累计',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（财务域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [本轮补齐]',
    UNIQUE KEY uk_period_subject (period, subject_code),
    INDEX idx_period (period),
    INDEX idx_subject (subject_code),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科目余额表（科目余额波动分析数据源）';
```

#### 5.10.5 `erp_expense_main` 费用报销单主表

```sql
CREATE TABLE erp_expense_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    expense_no VARCHAR(32) NOT NULL COMMENT '报销单号',
    applicant VARCHAR(32) NOT NULL COMMENT '报销人编码',
    applicant_name VARCHAR(64) NOT NULL COMMENT '报销人姓名',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门',
    expense_type VARCHAR(32) NOT NULL COMMENT '报销类型：差旅费/招待费/办公费/交通费',
    total_amount DECIMAL(12,2) NOT NULL COMMENT '报销总金额',
    bill_date DATE NOT NULL COMMENT '单据日期',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    payee VARCHAR(32) DEFAULT NULL COMMENT '出纳付款人',
    pay_time DATETIME DEFAULT NULL COMMENT '付款时间',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '状态：已创建/审核中/已审核/已付款/已驳回',
    related_project VARCHAR(64) DEFAULT NULL COMMENT '关联项目',
    remark VARCHAR(500) DEFAULT NULL COMMENT '报销事由',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← dept_code [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（报销域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← applicant [本轮补齐]',
    UNIQUE KEY uk_expense_no (expense_no),
    INDEX idx_applicant (applicant),
    INDEX idx_dept (dept_code),
    INDEX idx_status (bill_status),
    INDEX idx_type (expense_type),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='费用报销单主表（费用报销合规检查数据源）';
```

#### 5.10.6 `erp_expense_detail` 费用报销单明细表

```sql
CREATE TABLE erp_expense_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    expense_no VARCHAR(32) NOT NULL COMMENT '报销单号',
    line_no INT NOT NULL COMMENT '行号',
    expense_item VARCHAR(64) NOT NULL COMMENT '费用项目',
    amount DECIMAL(12,2) NOT NULL COMMENT '金额',
    happen_date DATE DEFAULT NULL COMMENT '发生日期',
    place VARCHAR(128) DEFAULT NULL COMMENT '发生地点',
    invoice_count INT DEFAULT 0 COMMENT '发票张数',
    is_standard TINYINT DEFAULT 1 COMMENT '是否符合标准：1是 0否',
    exceed_reason VARCHAR(255) DEFAULT NULL COMMENT '超标原因',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人（随主表回填）[本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人（随主表回填）[本轮补齐]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间 [本轮补齐]',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间 [本轮补齐]',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    UNIQUE KEY uk_expense_line (expense_no, line_no),
    INDEX idx_expense (expense_no),
    INDEX idx_item (expense_item)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='费用报销单明细表';
```

#### 5.10.7 `erp_receivable_ledger` 应收账款台账

```sql
CREATE TABLE erp_receivable_ledger (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(32) NOT NULL COMMENT '台账单号',
    customer_code VARCHAR(32) NOT NULL COMMENT '客户编码',
    customer_name VARCHAR(128) NOT NULL COMMENT '客户名称',
    related_bill_no VARCHAR(32) NOT NULL COMMENT '关联销售单号',
    receivable_amount DECIMAL(18,2) NOT NULL COMMENT '应收金额',
    received_amount DECIMAL(18,2) DEFAULT 0 COMMENT '已收金额',
    balance_amount DECIMAL(18,2) NOT NULL COMMENT '未收余额',
    bill_date DATE NOT NULL COMMENT '立账日期',
    due_date DATE NOT NULL COMMENT '到期日期',
    age_days INT DEFAULT 0 COMMENT '账龄天数',
    is_overdue TINYINT DEFAULT 0 COMMENT '是否逾期：1是 0否',
    bill_status VARCHAR(16) DEFAULT '未结清' COMMENT '状态：未结清/部分结清/已结清',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← 销售部门 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（财务域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← 销售员 [本轮补齐]',
    UNIQUE KEY uk_ledger_no (ledger_no),
    INDEX idx_customer (customer_code),
    INDEX idx_due_date (due_date),
    INDEX idx_status (bill_status),
    INDEX idx_age (age_days),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='应收账款台账（账龄与风险分级数据源）';
```

#### 5.10.8 `erp_payable_ledger` 应付账款台账

```sql
CREATE TABLE erp_payable_ledger (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(32) NOT NULL COMMENT '台账单号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '供应商名称',
    related_bill_no VARCHAR(32) NOT NULL COMMENT '关联采购单号',
    payable_amount DECIMAL(18,2) NOT NULL COMMENT '应付金额',
    paid_amount DECIMAL(18,2) DEFAULT 0 COMMENT '已付金额',
    balance_amount DECIMAL(18,2) NOT NULL COMMENT '未付余额',
    bill_date DATE NOT NULL COMMENT '立账日期',
    due_date DATE NOT NULL COMMENT '到期日期',
    age_days INT DEFAULT 0 COMMENT '账龄天数',
    bill_status VARCHAR(16) DEFAULT '未结清' COMMENT '状态：未结清/部分结清/已结清',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    -- [v1.2 新增 / v1.3 归位] U-07：发票勾稽（2 列）← 原误植于 erp_material_wh_param，v1.3 归位
    match_status VARCHAR(16) DEFAULT '未勾稽' COMMENT '勾稽状态：未勾稽/部分勾稽/已勾稽 [v1.2 新增]',
    invoice_no VARCHAR(32) DEFAULT NULL COMMENT '关联发票号 → erp_invoice_main.invoice_no [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT NOT NULL DEFAULT 0 COMMENT '逻辑删除：0否 1是 [本轮补齐]',
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [本轮补齐]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [本轮补齐]',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 ← 采购部门 [本轮补齐]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（财务域不适用，NULL）[本轮补齐]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 ← 采购员 [本轮补齐]',
    UNIQUE KEY uk_ledger_no (ledger_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_due_date (due_date),
    INDEX idx_status (bill_status),
    INDEX idx_age (age_days),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='应付账款台账';
```

---

### 5.11 U-07 新增表（8 张，2026-12-08 专项裁决）

> **裁决依据**：`09 §13.7` U-07 专项 4 条。方案 B 混合 —— 新增 8 张表 + 现有 3 张表加 9 列，表数 45→53。
>
> **统一规范**：① A4 全 6 通用字段（`id / creator / auditor / created_at / updated_at / is_deleted`）；② A1 `scope_` 前缀三维锚点 + `idx_scope`；③ E-02 **明细表 `erp_invoice_detail` 不补锚点**，随主表 `invoice_no` 过滤；④ 零物理外键；⑤ JSON / TEXT 列不带 `DEFAULT`（避免 MySQL 8.0 ERROR 1101）；⑥ 所有 DDL 均标注 `[v1.2 新增]`。
>
> **对应工具**（`08 §5.M05.A / M06.A` 已同步改指新表）：`query_supplier_price` / `query_batch_trace` / `query_stocktake` / `query_transfer` / `query_finished_inbound` / `query_purchase_invoice` / `query_purchase_return` / `query_production_cost` 与 `do_purchase_invoice_match` / `do_supplier_price_update` / `do_stocktake` / `do_work_order_change`。

#### 5.11.1 `erp_supplier_price` 供应商价格主表（P0）

```sql
CREATE TABLE erp_supplier_price (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    price_type VARCHAR(16) NOT NULL DEFAULT 'agreement' COMMENT '价格类型：agreement 协议价 / tier 阶梯价',
    min_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '阶梯起订量',
    max_qty DECIMAL(16,4) DEFAULT NULL COMMENT '阶梯上限量（NULL 不限）',
    unit_price DECIMAL(18,4) NOT NULL COMMENT '含税单价',
    currency VARCHAR(8) DEFAULT 'CNY' COMMENT '币种',
    effective_date DATE NOT NULL COMMENT '生效日期',
    expire_date DATE DEFAULT NULL COMMENT '失效日期',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_supplier_price (supplier_code, material_code, price_type, min_qty, effective_date),
    INDEX idx_supplier (supplier_code),
    INDEX idx_material (material_code),
    INDEX idx_effective (effective_date),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商价格主表（U-07 新增：协议价/阶梯价）';
```

#### 5.11.2 `erp_serial_number` 序列号台账（P0）

```sql
CREATE TABLE erp_serial_number (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    serial_no VARCHAR(64) NOT NULL COMMENT '序列号（唯一）',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    batch_no VARCHAR(32) DEFAULT NULL COMMENT '批次号',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '当前仓库编码（业务字段）',
    bill_no VARCHAR(32) DEFAULT NULL COMMENT '来源/去向单据号',
    sn_status VARCHAR(16) DEFAULT '在库' COMMENT '状态：在库/已出库/已退库/报废',
    in_date DATETIME DEFAULT NULL COMMENT '入库时间',
    out_date DATETIME DEFAULT NULL COMMENT '出库时间',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_serial_no (serial_no),
    INDEX idx_material (material_code),
    INDEX idx_batch (batch_no),
    INDEX idx_bill (bill_no),
    INDEX idx_status (sn_status),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='序列号台账（U-07 新增：批次追溯）';
```

#### 5.11.3 `erp_stocktake_diff` 盘点差异表（P0）

```sql
CREATE TABLE erp_stocktake_diff (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    bill_no VARCHAR(32) NOT NULL COMMENT '盘点单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '仓库编码（业务字段）',
    book_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '账面数量',
    actual_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '实盘数量',
    diff_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '差异数量（盘盈为正、盘亏为负）',
    diff_type VARCHAR(16) DEFAULT NULL COMMENT '差异类型：盘盈/盘亏/无差异',
    reason VARCHAR(255) DEFAULT NULL COMMENT '差异原因',
    handle_status VARCHAR(16) DEFAULT '待处理' COMMENT '处理状态：待处理/已调整/已忽略'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_stocktake_diff (bill_no, line_no),
    INDEX idx_bill (bill_no),
    INDEX idx_material (material_code),
    INDEX idx_diff_type (diff_type),
    INDEX idx_handle (handle_status),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='盘点差异表（U-07 新增）';
```

#### 5.11.4 `erp_invoice_main` 采购发票主表（P0）

```sql
CREATE TABLE erp_invoice_main (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    invoice_no VARCHAR(32) NOT NULL COMMENT '发票号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    invoice_type VARCHAR(16) DEFAULT '增值税专用发票' COMMENT '发票类型',
    invoice_date DATE NOT NULL COMMENT '开票日期',
    total_amount DECIMAL(18,2) NOT NULL COMMENT '价税合计',
    tax_amount DECIMAL(18,2) DEFAULT 0.00 COMMENT '税额',
    match_status VARCHAR(16) DEFAULT '未勾稽' COMMENT '勾稽状态：未勾稽/部分勾稽/已勾稽',
    related_bill_no VARCHAR(32) DEFAULT NULL COMMENT '关联采购单号',
    red_invoice_flag TINYINT DEFAULT 0 COMMENT '红字发票标记：1是 0否',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_invoice_no (invoice_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_invoice_date (invoice_date),
    INDEX idx_match (match_status),
    INDEX idx_related (related_bill_no),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购发票主表（U-07 新增）';
```

#### 5.11.5 `erp_invoice_detail` 采购发票明细（P0）

```sql
CREATE TABLE erp_invoice_detail (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    invoice_no VARCHAR(32) NOT NULL COMMENT '发票号（关联 erp_invoice_main）',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '数量',
    unit_price DECIMAL(18,4) DEFAULT 0.0000 COMMENT '单价',
    amount DECIMAL(18,2) DEFAULT 0.00 COMMENT '金额',
    tax_rate DECIMAL(8,4) DEFAULT NULL COMMENT '税率'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_invoice_detail (invoice_no, line_no),
    INDEX idx_invoice_no (invoice_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购发票明细（U-07 新增；E-02 明细表不补锚点，随主表 invoice_no 过滤）';
```

#### 5.11.6 `erp_wo_byproduct` 工单副产品表（P1）

```sql
CREATE TABLE erp_wo_byproduct (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '生产工单号',
    line_no INT NOT NULL COMMENT '行号',
    material_code VARCHAR(32) NOT NULL COMMENT '副产品物料编码',
    qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '副产品数量',
    unit VARCHAR(16) DEFAULT NULL COMMENT '计量单位',
    warehouse_code VARCHAR(32) DEFAULT NULL COMMENT '入库仓库编码（业务字段）',
    bill_no VARCHAR(32) DEFAULT NULL COMMENT '副产品入库单号'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_wo_byproduct (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code),
    INDEX idx_bill (bill_no),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单副产品表（U-07 新增）';
```

#### 5.11.7 `erp_wo_change_log` 工单变更历史（P1）

```sql
CREATE TABLE erp_wo_change_log (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '生产工单号',
    change_type VARCHAR(32) NOT NULL COMMENT '变更类型：数量/交期/工艺/备注',
    field_name VARCHAR(64) DEFAULT NULL COMMENT '变更字段名',
    before_value VARCHAR(255) DEFAULT NULL COMMENT '变更前值',
    after_value VARCHAR(255) DEFAULT NULL COMMENT '变更后值',
    change_reason VARCHAR(500) DEFAULT NULL COMMENT '变更原因',
    operator VARCHAR(32) DEFAULT NULL COMMENT '操作人',
    change_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '变更时间'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    INDEX idx_order (order_no),
    INDEX idx_change_type (change_type),
    INDEX idx_change_time (change_time),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单变更历史（U-07 新增）';
```

#### 5.11.8 `erp_cost_allocation` 生产成本归集表（P1）

```sql
CREATE TABLE erp_cost_allocation (
    id BIGINT UNSIGNED PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL COMMENT '生产工单号',
    period VARCHAR(16) NOT NULL COMMENT '成本期间（YYYY-MM）',
    product_code VARCHAR(32) DEFAULT NULL COMMENT '产品编码',
    cost_type VARCHAR(16) DEFAULT '制造成本' COMMENT '成本类型',
    material_cost DECIMAL(18,2) DEFAULT 0.00 COMMENT '材料成本',
    labor_cost DECIMAL(18,2) DEFAULT 0.00 COMMENT '人工成本',
    overhead_cost DECIMAL(18,2) DEFAULT 0.00 COMMENT '制造费用',
    total_cost DECIMAL(18,2) DEFAULT 0.00 COMMENT '总成本',
    finish_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '完工数量',
    unit_cost DECIMAL(18,4) DEFAULT 0.0000 COMMENT '单位成本'
,
    creator VARCHAR(32) DEFAULT NULL COMMENT '制单人 [v1.2 新增]',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人 [v1.2 新增]',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',,
    UNIQUE KEY uk_cost_allocation (order_no, period, cost_type),
    INDEX idx_period (period),
    INDEX idx_product (product_code),
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='生产成本归集表（U-07 新增）';
```

> **增量落地**：已导入 Docker 的库**不重灌**；`database/06_alter_erp_u07.sql` 提供 8 张表 CREATE + 3 张表 ALTER 的增量脚本，`database/02_schema_erp.sql` 已同步为 53 表的全新建库版本。种子数据见 `database/07_seed_erp_u07.sql`。

---

## 6. 表间关系矩阵

> 全部逻辑关联，无物理外键（§2.4）。主子表通过 `单据号` 关联；明细表随主表做权限过滤。

| # | 关系 | 关联列 | 说明 |
| --- | --- | --- | --- |
| 1 | `erp_department` ──< `erp_employee` | `dept_code` | 组织维度来源（T-23） |
| 2 | `erp_employee` ──< `erp_emp_role` >── `erp_role` | `emp_code` / `role_code` | 人员角色 |
| 3 | `erp_role` ──< `erp_data_permission` | `role_code` | R-13 三维权限规则 |
| 4 | `erp_material` ──< `erp_*_detail` | `material_code` | 全链路物料主数据 |
| 5 | `erp_warehouse` ──< `erp_stock` / `erp_stock_batch` / `erp_stock_bill_main` | `warehouse_code` | 仓库维度来源（T-23） |
| 6 | `erp_mrp_plan` → `erp_pr_main` / `erp_po_main` / `erp_wo_main` | `source_bill_no` | 需求→执行 |
| 7 | `erp_pr_main` ──< `erp_pr_detail` | `pr_no` | 请购主子表 |
| 8 | `erp_pr_main` → `erp_po_main` → `erp_po_detail` | `source_pr_no` / `order_no` | 请购转订单 |
| 9 | `erp_po_main` → `erp_stock_bill_main` / `erp_payable_ledger` | `related_bill_no` | 到货入库 / 应付立账 |
| 10 | `erp_so_main` ──< `erp_so_detail` | `order_no` | 销售主子表（R-14 一期） |
| 11 | `erp_so_main` → `erp_stock_bill_main` / `erp_receivable_ledger` | `related_bill_no` | 发货出库 / 应收立账 |
| 12 | `erp_bom` + `erp_stock` → BOM 缺料计算 | `product_code` / `material_code` | T-21 一期单次查询 |
| 13 | `erp_wo_main` ──< `erp_wo_material` / `erp_wo_process` | `order_no` | 工单主子表 |
| 14 | `erp_wo_main` → `erp_stock_bill_main` | `related_bill_no` | 领料/完工入库 |
| 15 | `erp_stock_bill_main` ──< `erp_stock_bill_detail` | `bill_no` | 库存单据主子表 |
| 16 | `erp_stock_bill_detail` → `erp_stock_batch` / `erp_inventory_ledger` | `batch_no` / `bill_no` | 批次与成本台账 |
| 17 | `erp_material_wh_param` → `erp_stock_alert` | `material_code` + `warehouse_code` | 阈值触发预警 |
| 18 | `erp_attendance_record` / `erp_salary_record` → `erp_employee` | `emp_code` | 人事（二期） |
| 19 | `erp_account_subject` ──< `erp_voucher_detail` / `erp_account_balance` | `subject_code` | 财务（二期） |
| 20 | `erp_voucher_main` ──< `erp_voucher_detail` | `voucher_no` | 凭证主子表 |
| 21 | `erp_expense_main` ──< `erp_expense_detail` | `expense_no` | 报销主子表 |
| 22 | **跨库**：`sys_user_data_scope.scope_*` → `erp_*.scope_*` | 三维锚点 | **L2 适配器强制注入，LLM 不可见**（R-07）；v1.2 起覆盖 **28 张**带锚点表 |
| 23 | `erp_supplier` + `erp_material` ──< `erp_supplier_price` | `supplier_code` / `material_code` | U-07 协议价/阶梯价（v1.2 新增） |
| 24 | `erp_stock_batch` ──< `erp_serial_number` | `batch_no` / `material_code` | U-07 序列号批次追溯（v1.2 新增） |
| 25 | `erp_stock_bill_main` ──< `erp_stocktake_diff` | `bill_no` | U-07 盘点差异逐行落盘（v1.2 新增） |
| 26 | `erp_invoice_main` ──< `erp_invoice_detail` | `invoice_no` | U-07 发票主子表；明细随主表过滤（E-02） |
| 27 | `erp_payable_ledger` ↔ `erp_invoice_main` | `invoice_no` / `match_status` | U-07 发票勾稽（v1.2 新增 2 列） |
| 28 | `erp_wo_main` ──< `erp_wo_byproduct` / `erp_wo_change_log` | `order_no` | U-07 副产品与工单变更历史 |
| 29 | `erp_wo_main` ──< `erp_cost_allocation` | `order_no` + `period` | U-07 生产成本归集 |
| 30 | `erp_stock_bill_main` 新增签收/退货列 | `sign_status` / `return_reason` / `refund_status` | U-07 移库签收与采购退货（v1.2 新增 6 列） |

---

## 7. 落地优先级与种子数据

### 7.1 优先级（R-14 已同步：销售回一期）

| 优先级 | 模块范围 | 说明 |
| --- | --- | --- |
| **P0 一期必做** | 组织权限、基础档案、采购订单、**销售订单（R-14 确认）**、生产工单（含 BOM）、库存台账、库存预警 | 覆盖核心演示场景，支撑主业务域 AI 问答；销售订单查询/写操作一期实现 |
| **P1 二期扩展** | 请购单、MRP 计划、工单工序、委外工单、物料借用、费用报销、应收应付、人事、凭证体系 | 完善业务链路完整性，扩展 AI 场景广度（T-19/T-20 按 `场景.md` 全量转工具） |
| **P2 亮点可选** | 多层 BOM 展开、存货成本全逻辑、VMI 模式、完整凭证体系、薪资考勤 | 针对特定岗位面试做深度补充 |

> **原文已更正**：原文件 §13 曾把销售列 P0、PRD R-11 曾把销售列三期——R-14 已统一到一期，本表与原文件 §13（已同步）一致。

### 7.2 种子数据要求（T-03）

| 项 | 要求 |
| --- | --- |
| 依据 | 本文 **53 张表** DDL（v1.2）+ `场景.md` 演示需要；U-07 新增 8 表数据见 `database/07_seed_erp_u07.sql` |
| 数据量 | 各模块**数十条级**（T-03 用户裁决），不搞大规模模拟 |
| 权限样本 | **多维组合权限**：≥2 组用户，每组含 `{组织, 仓库, 业务员}` 三维取值及可见范围；含交叉/越权样本，用于 FR-10 S1~S3 验证（R-06） |
| 锚点回填 | 所有 `scope_*` 列在种子数据插入时**必须回填**（否则 L2 过滤会把数据全挡掉或全放行——这是最容易踩的坑） |
| 演示脚本 | 9 步演示（含呆滞物料、延期工单、BOM 缺料、销售订单）可复现 |
| 日期口径 | 呆滞判定用 `last_out_date` + `slow_days=90`；延期判定 `plan_end_date < 当日 AND bill_status <> 已完工`；逾期判定到货日已过且未到货 |

---

## 8. 补齐对照表（相对原文件，评审重点）

### 8.1 声明与 DDL 不一致的修正

| 项 | 原文件 §1.2 声称 | 原文件实际 | 本文 |
| --- | --- | --- | --- |
| 通用字段 | 所有业务表含制单人/审核人/创建时间/更新时间/逻辑删除 | `created_at` 32/45、`updated_at` 24/45、逻辑删除 8 处 | **45/45 全量补齐** |
| 图表语法 | "所有流程图与 ER 图使用 Mermaid 语法编写"（§使用说明） | 实际 0 个 Mermaid 块、8 个 PNG 外链 | **更正为沿用 PNG**（用户裁决不新增 Mermaid） |
| 物理外键 | 未声明 | 0 个 | **明确 0 个并给出理由**（§2.4） |
| 主键类型 | `BIGINT` | `BIGINT` | 统一 `BIGINT UNSIGNED`（对齐 R-30 ORM） |
| 唯一约束 | 部分表用 `UNIQUE` 列级、部分未加 | 不一致 | 统一显式 `UNIQUE KEY` 命名 |

### 8.2 补齐项统计

| 补齐项 | 涉及表数 | 说明 |
| --- | --- | --- |
| `created_at` | 13 张 | 补至 45/45 |
| `updated_at` | 21 张 | 补至 45/45 |
| `is_deleted` | 37 张 | 补至 45/45 |
| `creator` / `auditor` | 30 张（主为明细表/主数据表） | 补至 45/45，明细表随主表回填 |
| **三维锚点 `scope_*` 三列 + 组合索引** | **28 张**（v1.0 的 21 + U-07 新增 7） | §2.3 清单，T-23 取交集 / R-07 强制注入 |
| 索引补强 | 全部 53 张 | 核心查询维度 + `idx_scope` 组合索引 + 唯一约束显式命名 |
| 主键统一 `BIGINT UNSIGNED` | 53 张 | 对齐 R-30 |

### 8.3 未改动项（保持原样，避免擅自变更）

- **所有业务字段**（物料、单据、金额、状态枚举、精度）逐表原样保留，未删未改；
- `erp_data_permission` 的 R-13 三维定义（`org/warehouse/employee` + `dimension_value`）保持；
- `erp_role.data_scope` 保留为辅助字段（R-13）；
- 原文件 §13 优先级（含 R-14 销售 P0）保持；
- 8 张 PNG 图片文件**一个都没动**，仅在本文修正引用路径；v1.2 另新增 1 张 `u07_new_tables_er.png`（只画 8 张新表）。

---

## 9. 复核点确认结果（2026-12-07 三批确认，✅ 全部通过）

| # | 事项 | 我的处理 | 用户裁决 |
| --- | --- | --- | --- |
| **E-01** | **三维锚点列命名**：T-23 字面是 `dept_code/warehouse_code/emp_code`，但原表已有同名业务字段，直接补会撞车。我采用 `scope_dept_code/scope_wh_code/scope_emp_code` 前缀，值仍取自主数据编码 | 与系统库 `sys_user_data_scope.scope_*` 同名同义；L2 适配器可统一注入 | ✅ **接受 `scope_` 前缀**（A1 重确认 + C-01 合并裁决）：两库物理分离照旧，ERP 表内权限列与业务列区分开；T-23 字段来源口径已在 `03 §13.3.1` 同步加注 |
| E-02 | **明细表不补锚点**，随主表通过单据号过滤 | 避免冗余与双写不一致；§2.3 已列清单 | ✅ **不补，随主表过滤**（A2），不要求逐行独立过滤 |
| E-03 | 人事/财务域的 `scope_wh_code` 允许 NULL（仓库维度不适用） | 取交集时 NULL 维度按"不限制"处理，避免财务数据全被挡 | ✅ **接受 NULL = 不限制**（A3），不改通配默认值、不引入配置标记 |
| E-04 | 明细表也补齐 `creator/auditor`（允许 NULL、随主表回填） | 满足"全 45 张表统一"口径 | ✅ **统一带全 6 字段**（A4 + C-02），不精简 |
| E-05 | 图片引用路径改为 `../流程png/` | 本文在 `docs/`，原文档在根目录，不改会全是死链 | ✅ 无需决定，纯执行修正，已生效 |

> **【v1.2 · U-07 专项 4 条裁决】** ① 方案 B：新增 8 表 + 3 表加 9 列，45→53；② 新表完全沿用 A4/A1/E-02/零物理外键；③ 只补一张新增表 ER 图，原 8 张 PNG 不动；④ 授权收口时一次性同步 `06` DDL、ER 图、`database/` 建库脚本 + 增量 ALTER + 种子数据，**不重灌已导入的库**。备份见 `.workbuddy/backup_20261208/`。
>
> 5 处复核点已于 2026-12-07 全部关闭；v1.2 后本文 **53 张表 DDL 定稿**，无悬空待定项。种子数据一期基线建议值（约 3000~5000 行、3 组织 × 2 仓库 × 3 业务员 × 3 个月、演示单据号段隔离）见 `03 §13.4`（C2 定稿，评估阶段实测校准）。根目录 `ERP测试数据表结构.md` 与 8 张原 PNG 仍未改动。

---

## 10. 变更记录

| 版本 | 裁决 | 变更 |
| --- | --- | --- |
| v1.0 | 本轮 4 项用户裁决 | 首次产出：45 张表补齐后完整 DDL + 8 张 PNG 沿用 + 补齐对照表 + 关系矩阵 + 落地优先级 |
| v1.1 | 2026-12-07 三批确认（A1~A4、B 回填、D 路径） | 状态改「已确认」；§9 复核点 E-01~E-05 回填用户裁决；下一步改为先出《开发计划》；**DDL 未改一列**，原文件与原 PNG 未动 |
| **v1.2** | **2026-12-08 U-07 专项 4 条（13 批 52 条裁决之一）** | **新增 8 张表完整 DDL + 3 张现有表加 9 列（45→53）**；§2.2/§2.3/§4/§5.11/§6/§7.2/§8.2/§9/§10 同步；新增 `u07_new_tables_er.png`；同步 `database/` 建库脚本、增量 ALTER 与种子数据；**原 8 张 PNG 与根目录原文件未动，已导入的库未重灌** |

---

## 资料来源

- 根目录 `ERP测试数据表结构.md`（1309 行 / 45 张表 / 8 张 PNG）——**原始素材，保持不动**
- `docs/01-需求评审纪要.md`、`docs/02-产品需求文档.md` v3.3、`docs/03-概要设计文档.md` v2.3、`docs/04-技术架构文档.md` v1.0
- `制造企业 ERP 业务智能 Agent项目简介.md`、`场景.md`
- 历史裁决：D-03、R-06/R-07/R-11/R-12/R-13/R-14/R-16/R-17/R-30、T-02/T-03/T-21/T-23；**2026-12-08 集中拍板 13 批 52 条（U-07 专项，账本见 `09 §13.7`）**

---

> **状态：已确认**（2026-12-07 三批确认 + 2026-12-08 U-07 专项裁决）。**53 张表 DDL 定稿**；建库脚本 / SQLAlchemy Model / 种子数据按 `07` T2/T3 排期执行，增量 ALTER 不重灌已导入的库。按 S-04，是否进入 T2 须等用户确认本次回填结果。
> 配套 `05-项目系统库数据库设计.md` 同期确认；根目录原文件不覆盖。
