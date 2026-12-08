-- 增量迁移：U-07 专项裁决（2026-12-08）
-- 【2026-12-08 受控修正】8 张新表 DDL 拼接缺陷已修（同 02_schema_erp.sql：双逗号 +
--   scope_* 列错置于索引之后）；仅修语法与列顺序，列集合零改动，备份见 .bak。
-- 用途：给【已导入的 ai_erp_test 库】补 8 张新表 + 3 张现有表 9 列；不 TRUNCATE、不重灌任何既有数据。
-- 依据：docs/06-ERP测试数据库设计.md v1.2 §5.11；全新建库请用 02_schema_erp.sql（53 表版本）。
-- 幂等：CREATE TABLE IF NOT EXISTS；ALTER 前请确认列不存在（MySQL 8.0 不支持 ADD COLUMN IF NOT EXISTS）。
SET NAMES utf8mb4;
USE `ai_erp_test`;

CREATE TABLE IF NOT EXISTS erp_supplier_price (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_supplier_price (supplier_code, material_code, price_type, min_qty, effective_date),
    INDEX idx_supplier (supplier_code),
    INDEX idx_material (material_code),
    INDEX idx_effective (effective_date),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='供应商价格主表（U-07 新增：协议价/阶梯价）';

CREATE TABLE IF NOT EXISTS erp_serial_number (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_serial_no (serial_no),
    INDEX idx_material (material_code),
    INDEX idx_batch (batch_no),
    INDEX idx_bill (bill_no),
    INDEX idx_status (sn_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='序列号台账（U-07 新增：批次追溯）';

CREATE TABLE IF NOT EXISTS erp_stocktake_diff (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_stocktake_diff (bill_no, line_no),
    INDEX idx_bill (bill_no),
    INDEX idx_material (material_code),
    INDEX idx_diff_type (diff_type),
    INDEX idx_handle (handle_status),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='盘点差异表（U-07 新增）';

CREATE TABLE IF NOT EXISTS erp_invoice_main (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_invoice_no (invoice_no),
    INDEX idx_supplier (supplier_code),
    INDEX idx_invoice_date (invoice_date),
    INDEX idx_match (match_status),
    INDEX idx_related (related_bill_no),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购发票主表（U-07 新增）';

CREATE TABLE IF NOT EXISTS erp_invoice_detail (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    UNIQUE KEY uk_invoice_detail (invoice_no, line_no),
    INDEX idx_invoice_no (invoice_no),
    INDEX idx_material (material_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='采购发票明细（U-07 新增；E-02 明细表不补锚点，随主表 invoice_no 过滤）';

CREATE TABLE IF NOT EXISTS erp_wo_byproduct (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_wo_byproduct (order_no, line_no),
    INDEX idx_order (order_no),
    INDEX idx_material (material_code),
    INDEX idx_bill (bill_no),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单副产品表（U-07 新增）';

CREATE TABLE IF NOT EXISTS erp_wo_change_log (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    INDEX idx_order (order_no),
    INDEX idx_change_type (change_type),
    INDEX idx_change_time (change_time),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单变更历史（U-07 新增）';

CREATE TABLE IF NOT EXISTS erp_cost_allocation (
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
    is_deleted TINYINT DEFAULT 0 COMMENT '逻辑删除：0否 1是',
    scope_dept_code VARCHAR(32) DEFAULT NULL COMMENT '组织维度锚点 [v1.2 新增]',
    scope_wh_code VARCHAR(32) DEFAULT NULL COMMENT '仓库维度锚点（NULL 不限制）[v1.2 新增]',
    scope_emp_code VARCHAR(32) DEFAULT NULL COMMENT '业务员维度锚点 [v1.2 新增]',
    UNIQUE KEY uk_cost_allocation (order_no, period, cost_type),
    INDEX idx_period (period),
    INDEX idx_product (product_code),
    INDEX idx_scope (scope_dept_code, scope_wh_code, scope_emp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='生产成本归集表（U-07 新增）';

-- ===== 现有 3 张表加 9 列 =====
ALTER TABLE `erp_stock_bill_main`
    ADD COLUMN `sign_status` VARCHAR(16) DEFAULT NULL COMMENT '签收状态：待签收/已签收/拒收 [v1.2 新增]',
    ADD COLUMN `sign_time` DATETIME DEFAULT NULL COMMENT '签收时间 [v1.2 新增]',
    ADD COLUMN `sign_by` VARCHAR(32) DEFAULT NULL COMMENT '签收人 [v1.2 新增]',
    ADD COLUMN `return_reason` VARCHAR(255) DEFAULT NULL COMMENT '退货原因 [v1.2 新增]',
    ADD COLUMN `red_invoice_flag` TINYINT DEFAULT 0 COMMENT '红字发票标记：1是 0否 [v1.2 新增]',
    ADD COLUMN `refund_status` VARCHAR(16) DEFAULT NULL COMMENT '退款状态：未退款/部分退款/已退款 [v1.2 新增]';

ALTER TABLE `erp_payable_ledger`
    ADD COLUMN `match_status` VARCHAR(16) DEFAULT '未勾稽' COMMENT '勾稽状态：未勾稽/部分勾稽/已勾稽 [v1.2 新增]',
    ADD COLUMN `invoice_no` VARCHAR(32) DEFAULT NULL COMMENT '关联发票号 → erp_invoice_main.invoice_no [v1.2 新增]',
    ADD INDEX `idx_match` (`match_status`),
    ADD INDEX `idx_invoice` (`invoice_no`);

ALTER TABLE `erp_material`
    ADD COLUMN `serial_managed` TINYINT DEFAULT 0 COMMENT '是否序列号管理：1是 0否 [v1.2 新增 U-07]';

-- ===== 校验 =====
SELECT COUNT(*) AS erp_table_count FROM information_schema.tables
 WHERE table_schema = 'ai_erp_test' AND table_name LIKE 'erp\_%';
