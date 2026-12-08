-- 完整链路数据校验：引用完整性 / 金额勾稽 / 三维锚点 / 状态与时间线
-- 用法：docker exec -i mysql8.0 mysql -uroot -p --default-character-set=utf8mb4 < 05_verify.sql
SET NAMES utf8mb4;
USE `ai_erp_test`;

SELECT '=== 1. 单据引用完整性（全部应为 0） ===' AS section;
SELECT 'MRP -> 销售订单' AS chk, COUNT(*) AS bad FROM erp_mrp_plan x LEFT JOIN erp_so_main m ON x.source_bill_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '请购 -> MRP', COUNT(*) FROM erp_pr_main x LEFT JOIN erp_mrp_plan m ON x.source_bill_no = m.plan_no WHERE m.plan_no IS NULL
UNION ALL SELECT '采购订单 -> 请购', COUNT(*) FROM erp_po_main x LEFT JOIN erp_pr_main m ON x.source_bill_no = m.pr_no WHERE m.pr_no IS NULL
UNION ALL SELECT '采购入库 -> 采购订单', COUNT(*) FROM erp_stock_bill_main x LEFT JOIN erp_po_main m ON x.related_bill_no = m.order_no WHERE x.bill_type = '采购入库' AND m.order_no IS NULL
UNION ALL SELECT '生产工单 -> 销售订单', COUNT(*) FROM erp_wo_main x LEFT JOIN erp_so_main m ON x.source_bill_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '领料出库 -> 生产工单', COUNT(*) FROM erp_stock_bill_main x LEFT JOIN erp_wo_main m ON x.related_bill_no = m.order_no WHERE x.bill_type = '领料出库' AND m.order_no IS NULL
UNION ALL SELECT '销售出库 -> 销售订单', COUNT(*) FROM erp_stock_bill_main x LEFT JOIN erp_so_main m ON x.related_bill_no = m.order_no WHERE x.bill_type = '销售出库' AND m.order_no IS NULL
UNION ALL SELECT '应收 -> 销售订单', COUNT(*) FROM erp_receivable_ledger x LEFT JOIN erp_so_main m ON x.related_bill_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '应付 -> 采购订单', COUNT(*) FROM erp_payable_ledger x LEFT JOIN erp_po_main m ON x.related_bill_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT 'BOM 子件 -> 物料', COUNT(*) FROM erp_bom x LEFT JOIN erp_material m ON x.child_material_code = m.material_code WHERE m.material_code IS NULL
UNION ALL SELECT '工单用料 -> 物料', COUNT(*) FROM erp_wo_material x LEFT JOIN erp_material m ON x.material_code = m.material_code WHERE m.material_code IS NULL
UNION ALL SELECT '库存余额 -> 物料', COUNT(*) FROM erp_stock x LEFT JOIN erp_material m ON x.material_code = m.material_code WHERE m.material_code IS NULL
UNION ALL SELECT '批次 -> 物料', COUNT(*) FROM erp_stock_batch x LEFT JOIN erp_material m ON x.material_code = m.material_code WHERE m.material_code IS NULL
UNION ALL SELECT '凭证明细 -> 科目', COUNT(*) FROM erp_voucher_detail x LEFT JOIN erp_account_subject s ON x.subject_code = s.subject_code WHERE s.subject_code IS NULL
UNION ALL SELECT '写申请 -> 幂等键', COUNT(*) FROM `ai_erp_system`.sys_write_request x LEFT JOIN `ai_erp_system`.sys_idempotency_key k ON x.idem_key = k.idem_key WHERE k.idem_key IS NULL;

SELECT '=== 2. 明细挂载完整性（全部应为 0） ===' AS section;
SELECT '销售明细' AS chk, COUNT(*) AS bad FROM erp_so_detail x LEFT JOIN erp_so_main m ON x.order_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '请购明细', COUNT(*) FROM erp_pr_detail x LEFT JOIN erp_pr_main m ON x.pr_no = m.pr_no WHERE m.pr_no IS NULL
UNION ALL SELECT '采购明细', COUNT(*) FROM erp_po_detail x LEFT JOIN erp_po_main m ON x.order_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '库存单据明细', COUNT(*) FROM erp_stock_bill_detail x LEFT JOIN erp_stock_bill_main m ON x.bill_no = m.bill_no WHERE m.bill_no IS NULL
UNION ALL SELECT '工单物料明细', COUNT(*) FROM erp_wo_material x LEFT JOIN erp_wo_main m ON x.order_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '工单工序明细', COUNT(*) FROM erp_wo_process x LEFT JOIN erp_wo_main m ON x.order_no = m.order_no WHERE m.order_no IS NULL
UNION ALL SELECT '凭证明细', COUNT(*) FROM erp_voucher_detail x LEFT JOIN erp_voucher_main m ON x.voucher_no = m.voucher_no WHERE m.voucher_no IS NULL
UNION ALL SELECT '报销明细', COUNT(*) FROM erp_expense_detail x LEFT JOIN erp_expense_main m ON x.expense_no = m.expense_no WHERE m.expense_no IS NULL;

SELECT '=== 3. 金额勾稽（全部应为 0） ===' AS section;
SELECT '销售主表=明细合计' AS chk, COUNT(*) AS bad FROM erp_so_main m JOIN (SELECT order_no, SUM(line_amount) a, SUM(order_qty) q FROM erp_so_detail GROUP BY order_no) d ON m.order_no = d.order_no WHERE ABS(m.total_amount - d.a) > 0.01 OR m.total_qty <> d.q
UNION ALL SELECT '采购主表=明细合计', COUNT(*) FROM erp_po_main m JOIN (SELECT order_no, SUM(line_amount) a, SUM(order_qty) q FROM erp_po_detail GROUP BY order_no) d ON m.order_no = d.order_no WHERE ABS(m.total_amount - d.a) > 0.01 OR m.total_qty <> d.q
UNION ALL SELECT '应收金额=含税销售额', COUNT(*) FROM erp_receivable_ledger r JOIN erp_so_main s ON r.related_bill_no = s.order_no WHERE ABS(r.receivable_amount - (s.total_amount + s.tax_amount)) > 0.01
UNION ALL SELECT '应付金额=含税采购额', COUNT(*) FROM erp_payable_ledger p JOIN erp_po_main o ON p.related_bill_no = o.order_no WHERE ABS(p.payable_amount - (o.total_amount + o.tax_amount)) > 0.01
UNION ALL SELECT '应收余额=应收-已收', COUNT(*) FROM erp_receivable_ledger WHERE ABS(balance_amount - (receivable_amount - received_amount)) > 0.01
UNION ALL SELECT '应付余额=应付-已付', COUNT(*) FROM erp_payable_ledger WHERE ABS(balance_amount - (payable_amount - paid_amount)) > 0.01
UNION ALL SELECT '凭证借贷平衡', COUNT(*) FROM erp_voucher_main v JOIN (SELECT voucher_no, SUM(debit_amount) dr, SUM(credit_amount) cr FROM erp_voucher_detail GROUP BY voucher_no) d ON v.voucher_no = d.voucher_no WHERE ABS(v.total_debit - v.total_credit) > 0.01 OR ABS(v.total_debit - d.dr) > 0.01 OR ABS(v.total_credit - d.cr) > 0.01
UNION ALL SELECT '库存可用量勾稽', COUNT(*) FROM erp_stock WHERE available_qty <> stock_qty - locked_qty - occupy_qty;

SELECT '=== 4. 三维数据权限锚点回填（全部应为 0） ===' AS section;
SELECT 'erp_mrp_plan' AS tbl, COUNT(*) AS missing FROM erp_mrp_plan WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_pr_main', COUNT(*) FROM erp_pr_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_po_main', COUNT(*) FROM erp_po_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_so_main', COUNT(*) FROM erp_so_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_wo_main', COUNT(*) FROM erp_wo_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_outsource_order', COUNT(*) FROM erp_outsource_order WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_stock_bill_main', COUNT(*) FROM erp_stock_bill_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_stock', COUNT(*) FROM erp_stock WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_stock_batch', COUNT(*) FROM erp_stock_batch WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_inventory_ledger', COUNT(*) FROM erp_inventory_ledger WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_material_borrow', COUNT(*) FROM erp_material_borrow WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_vmi_consume', COUNT(*) FROM erp_vmi_consume WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_material_wh_param', COUNT(*) FROM erp_material_wh_param WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_stock_alert', COUNT(*) FROM erp_stock_alert WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_attendance_record', COUNT(*) FROM erp_attendance_record WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_salary_record', COUNT(*) FROM erp_salary_record WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_voucher_main', COUNT(*) FROM erp_voucher_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_account_balance', COUNT(*) FROM erp_account_balance WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_expense_main', COUNT(*) FROM erp_expense_main WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_receivable_ledger', COUNT(*) FROM erp_receivable_ledger WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL
UNION ALL SELECT 'erp_payable_ledger', COUNT(*) FROM erp_payable_ledger WHERE scope_dept_code IS NULL OR scope_wh_code IS NULL OR scope_emp_code IS NULL;

SELECT '=== 5. 业务链路覆盖统计 ===' AS section;
SELECT (SELECT COUNT(*) FROM erp_so_main) AS 销售订单,
       (SELECT COUNT(*) FROM erp_mrp_plan) AS MRP计划,
       (SELECT COUNT(*) FROM erp_pr_main) AS 请购单,
       (SELECT COUNT(*) FROM erp_po_main) AS 采购订单,
       (SELECT COUNT(*) FROM erp_stock_bill_main WHERE bill_type = '采购入库') AS 采购入库,
       (SELECT COUNT(*) FROM erp_wo_main) AS 生产工单,
       (SELECT COUNT(*) FROM erp_stock_bill_main WHERE bill_type = '领料出库') AS 领料出库,
       (SELECT COUNT(*) FROM erp_stock_bill_main WHERE bill_type = '生产入库') AS 完工入库,
       (SELECT COUNT(*) FROM erp_stock_bill_main WHERE bill_type = '销售出库') AS 销售出库,
       (SELECT COUNT(*) FROM erp_receivable_ledger) AS 应收台账,
       (SELECT COUNT(*) FROM erp_payable_ledger) AS 应付台账,
       (SELECT COUNT(*) FROM erp_voucher_main) AS 记账凭证,
       (SELECT COUNT(*) FROM erp_receivable_ledger WHERE bill_status = '已结清') AS 已回款核销,
       (SELECT COUNT(*) FROM erp_payable_ledger WHERE bill_status = '已结清') AS 已付款核销;

SELECT '=== 6. 首笔订单全链路时间线 ===' AS section;
SELECT '销售订单' AS 环节, order_no AS 单据号, DATE(create_time) AS 业务日期, bill_status AS 状态 FROM erp_so_main WHERE order_no = 'SO2026-0001'
UNION ALL SELECT 'MRP计划', plan_no, plan_date, plan_status FROM erp_mrp_plan WHERE plan_no = 'MRP2026-0001'
UNION ALL SELECT '请购单', pr_no, DATE(create_time), bill_status FROM erp_pr_main WHERE pr_no = 'PR2026-0001'
UNION ALL SELECT '采购订单', order_no, DATE(create_time), bill_status FROM erp_po_main WHERE order_no = 'PO2026-0001'
UNION ALL SELECT '采购入库', bill_no, DATE(create_time), bill_status FROM erp_stock_bill_main WHERE bill_no = 'RK2026-0001'
UNION ALL SELECT '领料出库', bill_no, DATE(create_time), bill_status FROM erp_stock_bill_main WHERE bill_no = 'LL2026-0001'
UNION ALL SELECT '生产工单', order_no, plan_start_date, bill_status FROM erp_wo_main WHERE order_no = 'WO2026-0001'
UNION ALL SELECT '完工入库', bill_no, DATE(create_time), bill_status FROM erp_stock_bill_main WHERE bill_no = 'SC2026-0001'
UNION ALL SELECT '销售出库', bill_no, DATE(create_time), bill_status FROM erp_stock_bill_main WHERE bill_no = 'XS2026-0001'
UNION ALL SELECT '应收台账', ledger_no, bill_date, bill_status FROM erp_receivable_ledger WHERE ledger_no = 'YS2026-0001'
UNION ALL SELECT '应付台账', ledger_no, bill_date, bill_status FROM erp_payable_ledger WHERE ledger_no = 'YF2026-0001'
UNION ALL SELECT '记账凭证', voucher_no, voucher_date, bill_status FROM erp_voucher_main WHERE voucher_no = 'PZ2026-0001';

SELECT '=== 7. 异常与演示样本（延期/呆滞/缺货/逾期） ===' AS section;
SELECT (SELECT COUNT(*) FROM erp_wo_main WHERE plan_end_date < '2026-12-08' AND bill_status NOT IN ('已完工', '已关闭')) AS 延期工单,
       (SELECT COUNT(*) FROM erp_stock WHERE last_out_date < DATE_SUB('2026-12-08', INTERVAL 90 DAY)) AS 呆滞物料,
       (SELECT COUNT(*) FROM erp_stock_alert WHERE alert_type = '缺货预警') AS 缺货预警,
       (SELECT COUNT(*) FROM erp_stock_alert WHERE handle_status = '待处理') AS 待处理预警,
       (SELECT COUNT(*) FROM erp_receivable_ledger WHERE is_overdue = 1) AS 逾期应收,
       (SELECT COUNT(*) FROM erp_po_main WHERE bill_status IN ('部分到货', '已审核')) AS 在途采购;
