## 一、文档说明

### 1.1 设计目标

1. **业务真实**：完全贴合主流制造企业 ERP 业务逻辑与字段口径，覆盖全链路单据流转
2. **架构兼容**：支持数据权限透传、多业务域插件化扩展，匹配 AI Agent 分层架构
3. **演示友好**：一期核心场景开箱即用，二期模块表结构提前预置，数据初始化一次性到位
4. **扩展灵活**：预留字段与扩展表，支持成本核算、高级计划等深化场景

### 1.2 命名规范

- 表名统一使用 `erp_` 前缀，按业务域命名，如 `erp_po_`（采购）、`erp_wo_`（生产）
- 字段采用 ERP 通用业务命名，如 `order_no`（单据号）、`bill_status`（单据状态）
- 所有业务表单包含制单人、审核人、创建时间、更新时间、逻辑删除等通用字段
- 核心查询维度均建立索引，兼顾查询性能与业务完整性

### 1.3 整体业务总流程

![1796624240871](流程png/1796624240871.png)

---

## 二、组织与权限体系

### 2.1 模块说明

模拟 ERP 原生组织架构与权限体系，是「数据权限透传」的核心基础。**R-13 变更**：数据权限模型以 PRD R-06 的「组织 + 仓库 + 业务员」三维组合为准（见 `erp_data_permission`）；`erp_role.data_scope`（全部/本部门/本部门及下级/本人）保留为组织层级辅助判定，主过滤由三维维度驱动。不同用户查询自动过滤权限范围内数据。

### 2.2 组织权限流程图

![1796624223456](流程png/1796624223456.png)

### 2.3 表结构清单

#### 1. 部门档案表 `erp_department`

```
CREATE TABLE erp_department (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    dept_code VARCHAR(32) NOT NULL UNIQUE COMMENT '部门编码',
    dept_name VARCHAR(64) NOT NULL COMMENT '部门名称',
    parent_dept_code VARCHAR(32) DEFAULT NULL COMMENT '上级部门编码',
    dept_type VARCHAR(32) DEFAULT NULL COMMENT '部门类型：生产/采购/仓储/销售/财务/行政',
    dept_head VARCHAR(32) DEFAULT NULL COMMENT '部门负责人',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_parent (parent_dept_code),
    INDEX idx_type (dept_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP部门档案表';
```

#### 2. 人员档案表 `erp_employee`

```
CREATE TABLE erp_employee (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    emp_code VARCHAR(32) NOT NULL UNIQUE COMMENT '人员编码（ERP用户唯一标识）',
    emp_name VARCHAR(64) NOT NULL COMMENT '人员姓名',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    post_code VARCHAR(32) DEFAULT NULL COMMENT '岗位编码',
    position VARCHAR(32) DEFAULT NULL COMMENT '岗位名称',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    email VARCHAR(64) DEFAULT NULL COMMENT '邮箱',
    login_account VARCHAR(64) NOT NULL UNIQUE COMMENT 'ERP登录账号',
    entry_date DATE DEFAULT NULL COMMENT '入职日期',
    regular_date DATE DEFAULT NULL COMMENT '转正日期',
    leave_date DATE DEFAULT NULL COMMENT '离职日期',
    education VARCHAR(32) DEFAULT NULL COMMENT '最高学历',
    work_years DECIMAL(4,1) DEFAULT 0 COMMENT '司龄（年）',
    id_card VARCHAR(32) DEFAULT NULL COMMENT '身份证号（脱敏存储）',
    status TINYINT DEFAULT 1 COMMENT '状态：1在职 0离职',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_dept (dept_code),
    INDEX idx_account (login_account),
    INDEX idx_post (post_code),
    INDEX idx_entry (entry_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP人员档案表';
```

#### 3. 角色表 `erp_role`

```
CREATE TABLE erp_role (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    role_code VARCHAR(32) NOT NULL UNIQUE COMMENT '角色编码',
    role_name VARCHAR(64) NOT NULL COMMENT '角色名称',
    data_scope VARCHAR(16) NOT NULL DEFAULT '本人' COMMENT '数据权限范围：全部/本部门/本部门及下级/本人',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP角色表';
```

#### 4. 人员角色关联表 `erp_emp_role`

```
CREATE TABLE erp_emp_role (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    emp_code VARCHAR(32) NOT NULL COMMENT '人员编码',
    role_code VARCHAR(32) NOT NULL COMMENT '角色编码',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    UNIQUE KEY uk_emp_role (emp_code, role_code),
    INDEX idx_emp (emp_code),
    INDEX idx_role (role_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP人员角色关联表';
```

#### 5. 数据权限规则表 `erp_data_permission`

> **R-13 变更说明（用户裁决，2026-12-07）**：权限模型以 PRD R-06「组织+仓库+业务员三维组合」为准。原 `permission_dimension`（dept/emp/warehouse）调整为 `org/warehouse/employee`，新增 `dimension_value` 存具体范围值。`erp_role.data_scope` 保留但降级为组织层级辅助字段。详细迁移/回滚方案见《概要设计文档》§5.2（详细设计阶段产出 SQL）。

```
CREATE TABLE erp_data_permission (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    role_code VARCHAR(32) NOT NULL COMMENT '角色编码',
    business_type VARCHAR(32) NOT NULL COMMENT '业务类型：purchase/sale/workorder/stock/finance/hr',
    -- R-13：三维权限（组织/仓库/业务员）
    permission_dimension VARCHAR(32) NOT NULL COMMENT '权限维度：org(组织)/warehouse(仓库)/employee(业务员)；原dept/emp已迁移',
    dimension_value VARCHAR(64) DEFAULT NULL COMMENT '维度取值：组织编码/仓库编码/人员编码；NULL表示按data_scope动态判定',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    UNIQUE KEY uk_role_biz_dim (role_code, business_type, permission_dimension, dimension_value)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP数据权限规则表（R-13三维权限）';
```

---

## 三、公共基础档案

### 3.1 模块说明

全业务域共享的基础主数据，是所有业务单据的关联基础，确保物料、仓库、往来单位等档案全局唯一。

### 3.2 表结构清单

#### 1. 物料主数据表 `erp_material`

```
CREATE TABLE erp_material (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL UNIQUE COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    category VARCHAR(32) DEFAULT NULL COMMENT '物料分类：原材料/半成品/产成品/辅料',
    material_attr VARCHAR(16) DEFAULT NULL COMMENT '物料属性：外购/自制/委外',
    abc_class VARCHAR(8) DEFAULT NULL COMMENT 'ABC分类：A/B/C',
    -- 计价与库存管理属性
    valuation_method VARCHAR(32) DEFAULT '移动加权平均' COMMENT '计价方式：移动加权平均/月末一次加权平均/先进先出/个别计价',
    is_batch_manage TINYINT DEFAULT 0 COMMENT '是否批次管理：1是 0否',
    is_shelf_life_manage TINYINT DEFAULT 0 COMMENT '是否效期管理：1是 0否',
    -- 库存默认参数
    default_warehouse VARCHAR(32) DEFAULT NULL COMMENT '默认仓库编码',
    safety_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局安全库存',
    min_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局最低库存',
    max_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '全局最高库存',
    -- 业务负责人
    buyer VARCHAR(32) DEFAULT NULL COMMENT '采购员编码',
    planner VARCHAR(32) DEFAULT NULL COMMENT '计划员编码',
    cost_price DECIMAL(12,4) DEFAULT 0.0000 COMMENT '参考单位成本价',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_category (category),
    INDEX idx_attr (material_attr),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP物料主数据表';
```

#### 2. 仓库主数据表 `erp_warehouse`

```
CREATE TABLE erp_warehouse (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    warehouse_code VARCHAR(32) NOT NULL UNIQUE COMMENT '仓库编码',
    warehouse_name VARCHAR(64) NOT NULL COMMENT '仓库名称',
    warehouse_type VARCHAR(32) DEFAULT NULL COMMENT '仓库类型：原材料仓/成品仓/半成品仓/车间仓/不良品仓',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '所属部门编码',
    warehouse_manager VARCHAR(32) DEFAULT NULL COMMENT '仓库负责人',
    workshop VARCHAR(32) DEFAULT NULL COMMENT '所属车间',
    address VARCHAR(255) DEFAULT NULL COMMENT '仓库地址',
    -- VMI属性
    is_vmi TINYINT DEFAULT 0 COMMENT '是否VMI仓：1是 0否',
    belong_supplier VARCHAR(32) DEFAULT NULL COMMENT '归属供应商编码（VMI仓必填）',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_dept (dept_code),
    INDEX idx_type (warehouse_type),
    INDEX idx_vmi (is_vmi)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP仓库主数据表';
```

#### 3. 供应商主数据表 `erp_supplier`

```
CREATE TABLE erp_supplier (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    supplier_code VARCHAR(32) NOT NULL UNIQUE COMMENT '供应商编码',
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
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_type (supplier_type),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP供应商主数据表';
```

#### 4. 客户主数据表 `erp_customer`

```
CREATE TABLE erp_customer (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    customer_code VARCHAR(32) NOT NULL UNIQUE COMMENT '客户编码',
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
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_type (customer_type),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='ERP客户主数据表';
```

#### 5. 车间 / 工作中心档案表 `erp_workshop`

```
CREATE TABLE erp_workshop (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    workshop_code VARCHAR(32) NOT NULL UNIQUE COMMENT '车间/工作中心编码',
    workshop_name VARCHAR(64) NOT NULL COMMENT '车间/工作中心名称',
    workshop_type VARCHAR(32) NOT NULL COMMENT '类型：加工车间/装配车间/委外车间/质检工位',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    manager VARCHAR(32) DEFAULT NULL COMMENT '车间负责人',
    capacity_per_day DECIMAL(12,4) DEFAULT NULL COMMENT '日产能（标准工时/产量）',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='车间/工作中心档案表';
```

#### 6. 工序档案表 `erp_process`

```
CREATE TABLE erp_process (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    process_code VARCHAR(32) NOT NULL UNIQUE COMMENT '工序编码',
    process_name VARCHAR(64) NOT NULL COMMENT '工序名称',
    process_type VARCHAR(32) DEFAULT NULL COMMENT '工序类型：加工/装配/检验/包装',
    standard_hour DECIMAL(8,4) DEFAULT NULL COMMENT '标准工时（小时）',
    default_workshop VARCHAR(32) DEFAULT NULL COMMENT '默认执行车间',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工序档案表';
```

#### 7. 委外商档案表 `erp_outsource_supplier`

```
CREATE TABLE erp_outsource_supplier (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    supplier_code VARCHAR(32) NOT NULL UNIQUE COMMENT '委外商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '委外商名称',
    cooperate_type VARCHAR(32) DEFAULT NULL COMMENT '合作类型：来料加工/包工包料',
    contact VARCHAR(32) DEFAULT NULL COMMENT '联系人',
    phone VARCHAR(32) DEFAULT NULL COMMENT '联系电话',
    settlement_method VARCHAR(32) DEFAULT NULL COMMENT '结算方式：按月结算/按单结算',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='委外商档案表';
```

---

## 四、计划管理模块

### 4.1 模块说明

承载 MRP 运算结果，是采购、生产、委外业务的上游驱动源，打通「需求→计划→执行」的完整链路。

### 4.2 表结构清单

#### 物料需求计划（MRP）表 `erp_mrp_plan`

```
CREATE TABLE erp_mrp_plan (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    plan_no VARCHAR(32) NOT NULL UNIQUE COMMENT '计划单号',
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
    creator VARCHAR(32) NOT NULL COMMENT '计划员',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    INDEX idx_material (material_code),
    INDEX idx_type (plan_type),
    INDEX idx_status (plan_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='MRP物料需求计划表';
```

---

## 五、采购管理模块

### 5.1 模块说明

采用主子表结构，覆盖「请购申请→采购订单→到货入库→应付立账」全流程，支持订单跟踪、交期预警、执行进度统计。

### 5.2 采购业务流程图

![1796624193395](流程png/1796624193395.png)

### 5.3 表结构清单

#### 1. 采购请购单主表 `erp_pr_main`

```
CREATE TABLE erp_pr_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    pr_no VARCHAR(32) NOT NULL UNIQUE COMMENT '请购单号',
    dept_code VARCHAR(32) NOT NULL COMMENT '申请部门编码',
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
    INDEX idx_dept (dept_code),
    INDEX idx_applicant (applicant),
    INDEX idx_status (bill_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购请购单主表';
```

#### 2. 采购请购单明细表 `erp_pr_detail`

```
CREATE TABLE erp_pr_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_pr_line (pr_no, line_no),
    INDEX idx_pr (pr_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购请购单明细表';
```

#### 3. 采购订单主表 `erp_po_main`

```
CREATE TABLE erp_po_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL UNIQUE COMMENT '采购订单号',
    supplier_code VARCHAR(32) NOT NULL COMMENT '供应商编码',
    supplier_name VARCHAR(128) NOT NULL COMMENT '供应商名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '采购部门编码',
    buyer_code VARCHAR(32) NOT NULL COMMENT '采购员编码',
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
    INDEX idx_supplier (supplier_code),
    INDEX idx_dept (dept_code),
    INDEX idx_buyer (buyer_code),
    INDEX idx_status (bill_status),
    INDEX idx_require_date (require_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单主表';
```

#### 4. 采购订单明细表 `erp_po_detail`

```
CREATE TABLE erp_po_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_order_line (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购订单明细表';
```

---

## 六、销售管理模块

### 6.1 模块说明

采用主子表结构，覆盖「订单签订→库存占用→发货出库→应收立账」全流程，是需求计划的上游来源与缺货预警触发源。

### 6.2 销售业务流程图

![1796624176946](流程png/1796624176946.png)

### 6.3 表结构清单

#### 1. 销售订单主表 `erp_so_main`

```
CREATE TABLE erp_so_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL UNIQUE COMMENT '销售订单号',
    customer_code VARCHAR(32) NOT NULL COMMENT '客户编码',
    customer_name VARCHAR(128) NOT NULL COMMENT '客户名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '销售部门编码',
    salesman_code VARCHAR(32) NOT NULL COMMENT '销售员编码',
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
    INDEX idx_customer (customer_code),
    INDEX idx_dept (dept_code),
    INDEX idx_salesman (salesman_code),
    INDEX idx_status (bill_status),
    INDEX idx_delivery_date (delivery_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='销售订单主表';
```

#### 2. 销售订单明细表 `erp_so_detail`

```
CREATE TABLE erp_so_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_order_line (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='销售订单明细表';
```

---

## 七、生产管理模块

### 7.1 模块说明

覆盖生产基础数据（BOM、工艺路线）、自制生产工单、委外工单三大板块，支持工序级进度跟踪、物料需求与缺料计算、延期风险分析。

### 7.2 生产业务流程图

![1796624156599](流程png/1796624156599.png)

### 7.3 表结构清单

#### 1. 产品 BOM 表 `erp_bom`

```
CREATE TABLE erp_bom (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    -- 生效与管控
    effective_date DATE NOT NULL COMMENT '生效日期',
    expire_date DATE DEFAULT NULL COMMENT '失效日期',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    creator VARCHAR(32) DEFAULT NULL COMMENT '创建人',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    UNIQUE KEY uk_prod_version_child (product_code, bom_version, child_material_code),
    INDEX idx_product (product_code),
    INDEX idx_bom_id (bom_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品BOM表（支持多层级多子项）';
```

#### 2. 产品工艺路线表 `erp_routing`

```
CREATE TABLE erp_routing (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_prod_version_seq (product_code, routing_version, seq_no),
    INDEX idx_routing_id (routing_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='产品工艺路线表';
```

#### 3. 生产工单主表 `erp_wo_main`

```
CREATE TABLE erp_wo_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL UNIQUE COMMENT '工单号',
    product_code VARCHAR(32) NOT NULL COMMENT '产品编码',
    product_name VARCHAR(128) NOT NULL COMMENT '产品名称',
    spec VARCHAR(128) DEFAULT NULL COMMENT '规格型号',
    unit VARCHAR(16) NOT NULL COMMENT '计量单位',
    plan_qty DECIMAL(14,4) NOT NULL COMMENT '计划生产数量',
    finish_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '已完工入库数量',
    scrap_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '报废数量',
    workshop_code VARCHAR(32) NOT NULL COMMENT '生产车间编码',
    workshop_name VARCHAR(64) NOT NULL COMMENT '车间名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    planner_code VARCHAR(32) NOT NULL COMMENT '计划员编码',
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
    INDEX idx_workshop (workshop_code),
    INDEX idx_dept (dept_code),
    INDEX idx_planner (planner_code),
    INDEX idx_status (bill_status),
    INDEX idx_plan_end (plan_end_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='生产工单主表';
```

#### 4. 工单物料需求明细表 `erp_wo_material`

```
CREATE TABLE erp_wo_material (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_wo_line (order_no, line_no),
    INDEX idx_wo (order_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单物料需求明细表';
```

#### 5. 工单工序执行明细表 `erp_wo_process`

```
CREATE TABLE erp_wo_process (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_wo_seq (order_no, seq_no),
    INDEX idx_wo (order_no),
    INDEX idx_status (process_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单工序执行明细表';
```

#### 6. 委外工单主表 `erp_outsource_order`

```
CREATE TABLE erp_outsource_order (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    order_no VARCHAR(32) NOT NULL UNIQUE COMMENT '委外工单号',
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
    INDEX idx_supplier (supplier_code),
    INDEX idx_status (bill_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='委外工单主表';
```

---

## 八、库存与存货核算模块

### 8.1 模块说明

包含库存出入库单据、现存量台账、批次台账、存货明细账、物料借用、VMI 结算六大部分，完整支撑库存查询、呆滞分析、成本计价、批次效期、特殊库存业务。

### 8.2 库存核算流程图

![1796624129438](流程png/1796624129438.png)

### 8.3 表结构清单

#### 1. 库存单据主表 `erp_stock_bill_main`

```
CREATE TABLE erp_stock_bill_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    bill_no VARCHAR(32) NOT NULL UNIQUE COMMENT '单据号',
    bill_type VARCHAR(32) NOT NULL COMMENT '单据类型：采购入库/生产入库/领料出库/销售出库/其他入库/其他出库',
    direction VARCHAR(8) NOT NULL COMMENT '出入方向：in入库 out出库',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '部门编码',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    create_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '制单时间',
    auditor VARCHAR(32) DEFAULT NULL COMMENT '审核人',
    audit_time DATETIME DEFAULT NULL COMMENT '审核时间',
    related_bill_no VARCHAR(32) DEFAULT NULL COMMENT '关联单据号（采购单/工单号/销售单）',
    total_qty DECIMAL(16,4) DEFAULT 0.0000 COMMENT '单据总数量',
    total_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '单据总金额',
    bill_status VARCHAR(16) NOT NULL DEFAULT '已创建' COMMENT '单据状态：已创建/已审核/已关闭',
    remark VARCHAR(500) DEFAULT NULL COMMENT '备注',
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_warehouse (warehouse_code),
    INDEX idx_type (bill_type),
    INDEX idx_related (related_bill_no),
    INDEX idx_status (bill_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存单据主表';
```

#### 2. 库存单据明细表 `erp_stock_bill_detail`

```
CREATE TABLE erp_stock_bill_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_bill_line (bill_no, line_no),
    INDEX idx_bill (bill_no),
    INDEX idx_material (material_code),
    INDEX idx_batch (batch_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存单据明细表';
```

#### 3. 库存余额台账表 `erp_stock`

```
CREATE TABLE erp_stock (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    stock_qty DECIMAL(14,4) NOT NULL DEFAULT 0.0000 COMMENT '账面库存数量',
    locked_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '锁定数量',
    occupy_qty DECIMAL(14,4) DEFAULT 0.0000 COMMENT '销售占用数量',
    available_qty DECIMAL(14,4) NOT NULL DEFAULT 0.0000 COMMENT '可用数量 = 账面 - 锁定 - 销售占用',
    unit_cost DECIMAL(12,4) DEFAULT 0.0000 COMMENT '结存单位成本',
    stock_amount DECIMAL(16,4) DEFAULT 0.0000 COMMENT '库存金额',
    last_in_date DATE DEFAULT NULL COMMENT '最近入库日期',
    last_out_date DATE DEFAULT NULL COMMENT '最近出库日期',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    UNIQUE KEY uk_mat_wh (material_code, warehouse_code),
    INDEX idx_last_out_date (last_out_date),
    INDEX idx_warehouse (warehouse_code),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存余额台账表';
```

#### 4. 库存批次台账表 `erp_stock_batch`

```
CREATE TABLE erp_stock_batch (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_batch_mat_wh (batch_no, material_code, warehouse_code),
    INDEX idx_mat_wh (material_code, warehouse_code),
    INDEX idx_expire (expire_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存批次台账表';
```

#### 5. 存货明细账 `erp_inventory_ledger`

```
CREATE TABLE erp_inventory_ledger (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(64) NOT NULL UNIQUE COMMENT '流水号',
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
    -- 结存信息
    balance_qty DECIMAL(14,4) NOT NULL COMMENT '结存数量',
    balance_price DECIMAL(16,6) NOT NULL COMMENT '结存单价',
    balance_amount DECIMAL(18,6) NOT NULL COMMENT '结存金额',
    creator VARCHAR(32) NOT NULL COMMENT '制单人',
    bookkeeping_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '记账时间',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    INDEX idx_material_wh (material_code, warehouse_code),
    INDEX idx_bill (bill_no),
    INDEX idx_book_time (bookkeeping_time),
    INDEX idx_batch (batch_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='存货明细账（成本台账）';
```

#### 6. 物料借用单 `erp_material_borrow`

```
CREATE TABLE erp_material_borrow (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    borrow_no VARCHAR(32) NOT NULL UNIQUE COMMENT '借用单号',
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
    INDEX idx_borrower (borrower),
    INDEX idx_status (bill_status),
    INDEX idx_return_date (plan_return_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='物料借用单';
```

#### 7. VMI 库存消耗结算表 `erp_vmi_consume`

```
CREATE TABLE erp_vmi_consume (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    consume_no VARCHAR(32) NOT NULL UNIQUE COMMENT '消耗单号',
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
    INDEX idx_supplier (supplier_code),
    INDEX idx_status (settle_status),
    INDEX idx_consume_date (consume_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='VMI库存消耗结算表';
```

---

## 九、库存预警体系

### 9.1 模块说明

包含预警配置与预警记录两层设计，支撑缺货、超储、呆滞、效期四类核心预警的查询、统计与分析，是 AI 风险分析场景的核心数据来源。

### 9.2 表结构清单

#### 1. 物料仓库库存参数表 `erp_material_wh_param`

```
CREATE TABLE erp_material_wh_param (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    safety_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '安全库存',
    min_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '最低库存（低于触发缺货预警）',
    max_stock DECIMAL(14,4) DEFAULT 0.0000 COMMENT '最高库存（高于触发超储预警）',
    slow_days INT DEFAULT 90 COMMENT '呆滞天数阈值',
    expire_warn_days INT DEFAULT 30 COMMENT '效期预警天数（到期前N天预警）',
    is_enable_alert TINYINT DEFAULT 1 COMMENT '是否启用预警：1是 0否',
    owner_code VARCHAR(32) DEFAULT NULL COMMENT '物料负责人（仓管员/计划员）',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    UNIQUE KEY uk_mat_wh (material_code, warehouse_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='物料仓库库存参数表（预警配置）';
```

#### 2. 库存预警记录表 `erp_stock_alert`

```
CREATE TABLE erp_stock_alert (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    alert_no VARCHAR(32) NOT NULL UNIQUE COMMENT '预警单号',
    alert_type VARCHAR(32) NOT NULL COMMENT '预警类型：缺货预警/超储预警/呆滞预警/效期预警',
    alert_level VARCHAR(16) NOT NULL DEFAULT '一般' COMMENT '预警级别：一般/重要/紧急',
    material_code VARCHAR(32) NOT NULL COMMENT '物料编码',
    material_name VARCHAR(128) NOT NULL COMMENT '物料名称',
    warehouse_code VARCHAR(32) NOT NULL COMMENT '仓库编码',
    warehouse_name VARCHAR(64) NOT NULL COMMENT '仓库名称',
    batch_no VARCHAR(32) DEFAULT NULL COMMENT '涉及批次（效期/呆滞预警）',
    -- 预警数值
    current_value DECIMAL(16,4) NOT NULL COMMENT '当前值（当前库存/呆滞天数/剩余效期天数）',
    threshold_value DECIMAL(16,4) NOT NULL COMMENT '阈值（最低库存/呆滞天数阈值/效期预警天数）',
    diff_value DECIMAL(16,4) NOT NULL COMMENT '差值（缺口数量/超储数量/超期天数）',
    -- 处理状态
    handle_status VARCHAR(16) NOT NULL DEFAULT '待处理' COMMENT '处理状态：待处理/处理中/已关闭',
    handler VARCHAR(32) DEFAULT NULL COMMENT '处理人',
    handle_time DATETIME DEFAULT NULL COMMENT '处理时间',
    handle_remark VARCHAR(500) DEFAULT NULL COMMENT '处理备注',
    trigger_time DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '触发时间',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    INDEX idx_type (alert_type),
    INDEX idx_status (handle_status),
    INDEX idx_mat_wh (material_code, warehouse_code),
    INDEX idx_trigger_time (trigger_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='库存预警记录表';
```

---

## 十、人事管理模块（二期扩展）

### 10.1 模块说明

基于组织架构体系扩展，覆盖岗位、考勤、薪资三大核心人事场景，复用部门、人员基础表，支撑人事数据查询、人工成本统计等 AI 场景。

### 10.2 表结构清单

#### 1. 岗位档案表 `erp_post`

```
CREATE TABLE erp_post (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    post_code VARCHAR(32) NOT NULL UNIQUE COMMENT '岗位编码',
    post_name VARCHAR(64) NOT NULL COMMENT '岗位名称',
    dept_code VARCHAR(32) NOT NULL COMMENT '所属部门编码',
    post_level VARCHAR(32) DEFAULT NULL COMMENT '岗位等级',
    post_type VARCHAR(32) DEFAULT NULL COMMENT '岗位类型：管理岗/技术岗/操作岗/职能岗',
    status TINYINT DEFAULT 1 COMMENT '状态：1启用 0停用',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_dept (dept_code),
    INDEX idx_type (post_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='岗位档案表';
```

#### 2. 员工月度考勤表 `erp_attendance_record`

```
CREATE TABLE erp_attendance_record (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    record_no VARCHAR(32) NOT NULL UNIQUE COMMENT '考勤记录单号',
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
    UNIQUE KEY uk_emp_month (emp_code, attend_month),
    INDEX idx_dept (dept_code),
    INDEX idx_month (attend_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='员工月度考勤表';
```

#### 3. 员工薪资记录表 `erp_salary_record`

```
CREATE TABLE erp_salary_record (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    salary_no VARCHAR(32) NOT NULL UNIQUE COMMENT '薪资单号',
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
    UNIQUE KEY uk_emp_month (emp_code, salary_month),
    INDEX idx_dept (dept_code),
    INDEX idx_month (salary_month)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='员工薪资记录表';
```

---

## 十一、财务管理模块（二期扩展）

### 11.1 模块说明

覆盖会计科目、凭证、科目余额、费用报销、应收应付五大核心财务场景，全部采用 ERP 财务标准口径，复用现有组织、人员、客户、供应商主数据。

### 11.2 财务核算流程图

![1796624098124](流程png/1796624098124.png)

### 11.3 表结构清单

#### 1. 会计科目表 `erp_account_subject`

```
CREATE TABLE erp_account_subject (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    subject_code VARCHAR(32) NOT NULL UNIQUE COMMENT '科目编码',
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
    INDEX idx_type (subject_type),
    INDEX idx_parent (parent_subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='会计科目表';
```

#### 2. 记账凭证主表 `erp_voucher_main`

```
CREATE TABLE erp_voucher_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    voucher_no VARCHAR(32) NOT NULL UNIQUE COMMENT '凭证编号',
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
    INDEX idx_period (period),
    INDEX idx_status (bill_status),
    INDEX idx_creator (creator)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='记账凭证主表';
```

#### 3. 记账凭证明细表 `erp_voucher_detail`

```
CREATE TABLE erp_voucher_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    voucher_no VARCHAR(32) NOT NULL COMMENT '凭证编号',
    line_no INT NOT NULL COMMENT '行号',
    subject_code VARCHAR(32) NOT NULL COMMENT '科目编码',
    subject_name VARCHAR(128) NOT NULL COMMENT '科目名称',
    digest VARCHAR(255) NOT NULL COMMENT '摘要',
    debit_amount DECIMAL(18,2) DEFAULT 0 COMMENT '借方金额',
    credit_amount DECIMAL(18,2) DEFAULT 0 COMMENT '贷方金额',
    -- 辅助核算项
    customer_code VARCHAR(32) DEFAULT NULL COMMENT '客户辅助核算',
    supplier_code VARCHAR(32) DEFAULT NULL COMMENT '供应商辅助核算',
    dept_code VARCHAR(32) DEFAULT NULL COMMENT '部门辅助核算',
    emp_code VARCHAR(32) DEFAULT NULL COMMENT '人员辅助核算',
    remark VARCHAR(255) DEFAULT NULL COMMENT '备注',
    UNIQUE KEY uk_voucher_line (voucher_no, line_no),
    INDEX idx_voucher (voucher_no),
    INDEX idx_subject (subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='记账凭证明细表';
```

#### 4. 科目余额表 `erp_account_balance`

```
CREATE TABLE erp_account_balance (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_period_subject (period, subject_code),
    INDEX idx_period (period),
    INDEX idx_subject (subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='科目余额表';
```

#### 5. 费用报销单主表 `erp_expense_main`

```
CREATE TABLE erp_expense_main (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    expense_no VARCHAR(32) NOT NULL UNIQUE COMMENT '报销单号',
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
    INDEX idx_applicant (applicant),
    INDEX idx_dept (dept_code),
    INDEX idx_status (bill_status),
    INDEX idx_type (expense_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='费用报销单主表';
```

#### 6. 费用报销单明细表 `erp_expense_detail`

```
CREATE TABLE erp_expense_detail (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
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
    UNIQUE KEY uk_expense_line (expense_no, line_no),
    INDEX idx_expense (expense_no),
    INDEX idx_item (expense_item)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='费用报销单明细表';
```

#### 7. 应收账款台账 `erp_receivable_ledger`

```
CREATE TABLE erp_receivable_ledger (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(32) NOT NULL UNIQUE COMMENT '台账单号',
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
    INDEX idx_customer (customer_code),
    INDEX idx_due_date (due_date),
    INDEX idx_status (bill_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='应收账款台账';
```

#### 8. 应付账款台账 `erp_payable_ledger`

```
CREATE TABLE erp_payable_ledger (
    id BIGINT PRIMARY KEY AUTO_INCREMENT COMMENT '主键ID',
    ledger_no VARCHAR(32) NOT NULL UNIQUE COMMENT '台账单号',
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
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    INDEX idx_supplier (supplier_code),
    INDEX idx_due_date (due_date),
    INDEX idx_status (bill_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='应付账款台账';
```

---

## 十二、全量表关系总览（ER 图）

![1796623823248](流程png/1796623823248.png)

---

## 十三、落地优先级建议

结合 AI Agent 项目定位，按投入产出比分为三级，避免无意义的全量复刻：

表格

| 优先级 | 模块范围 | 说明 |
| --- | --- | --- |
| **P0 一期必做** | 组织权限、基础档案、采购订单、**销售订单（R-14 确认，与 PRD 对齐）**、生产工单（含 BOM）、库存台账、库存预警 | 覆盖核心演示场景，支撑主业务域 AI 问答；销售订单查询/写操作一期实现 |
| **P1 二期扩展** | 请购单、MRP 计划、工单工序、委外工单、物料借用、费用报销、应收应付 | 完善业务链路完整性，扩展 AI 场景广度 |
| **P2 亮点可选** | 多层 BOM 展开、存货成本全逻辑、VMI 模式、完整凭证体系、薪资考勤 | 针对特定岗位面试做深度补充 |

---

## 使用说明

1. 本文档为 Markdown 格式，所有流程图与 ER 图使用 Mermaid 语法编写，支持在 Typora、VS Code（安装 Mermaid 插件）、MarkText 等编辑器中直接渲染。
2. 如需导出为 PNG 图片，可在编辑器中右键点击图表，选择「导出为图片」即可。
3. 所有 SQL 语句均为 MySQL 8.0 语法，可直接执行建表。