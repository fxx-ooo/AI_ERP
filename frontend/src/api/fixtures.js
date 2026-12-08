/**
 * 业务数据静态快照。
 * 来源：`database/03_seed_erp.sql`、`04_seed_system.sql`（2026-12-08 已导入的种子数据），
 * 以及 `docs/08-接口文档.md` v1.2 的 DTO 示例。字段名与接口契约一致，不新增字段。
 * 仅在 Mock 传输层使用；切到真实后端时本文件不参与任何请求。
 */

export const ACCOUNTS = [
  { username: 'chenlx', real_name: '陈立新', emp_code: 'E001', dept_code: 'D01', post_code: 'P01', phone: '13810000137', email: 'chenlx@hongzhi-mfg.cn', roles: ['admin'], role_name: '系统管理员', data_scope_summary: { dept: false, warehouse: false, employee: false } },
  { username: 'zhaomin', real_name: '赵敏', emp_code: 'E004', dept_code: 'D07', post_code: 'P04', phone: '13800000004', email: 'zhaomin@hongzhi-mfg.cn', roles: ['buyer_manager'], role_name: '采购经理', data_scope_summary: { dept: true, warehouse: false, employee: false } },
  { username: 'liujg', real_name: '刘建国', emp_code: 'E005', dept_code: 'D07', post_code: 'P05', phone: '13800000005', email: 'liujg@hongzhi-mfg.cn', roles: ['buyer'], role_name: '采购工程师', data_scope_summary: { dept: true, warehouse: false, employee: true } },
  { username: 'zhouxf', real_name: '周晓峰', emp_code: 'E006', dept_code: 'D11', post_code: 'P06', phone: '13800000006', email: 'zhouxf@hongzhi-mfg.cn', roles: ['planner'], role_name: '计划员', data_scope_summary: { dept: true, warehouse: true, employee: false } },
  { username: 'wugf', real_name: '吴桂芳', emp_code: 'E007', dept_code: 'D09', post_code: 'P07', phone: '13800000007', email: 'wugf@hongzhi-mfg.cn', roles: ['warehouse'], role_name: '仓储主管', data_scope_summary: { dept: false, warehouse: true, employee: false } },
  { username: 'sunli', real_name: '孙丽', emp_code: 'E009', dept_code: 'D12', post_code: 'P09', phone: '13800000009', email: 'sunli@hongzhi-mfg.cn', roles: ['production'], role_name: '生产主管', data_scope_summary: { dept: true, warehouse: true, employee: false } },
]

export const MATERIALS = [
  { material_code: 'M001', material_name: '铝合金压铸外壳', spec: 'AL-6063 / 220x160x60', unit: '套', safety_stock: '200.00' },
  { material_code: 'M002', material_name: '冷轧钢板', spec: 'SPCC / 1.5mm', unit: 'kg', safety_stock: '200.00' },
  { material_code: 'M003', material_name: '电解铜箔', spec: 'T2 / 0.035mm', unit: 'kg', safety_stock: '200.00' },
  { material_code: 'M004', material_name: '硅胶密封圈', spec: 'VMQ / φ120', unit: '件', safety_stock: '200.00' },
  { material_code: 'M005', material_name: '四层印制电路板', spec: 'FR-4 / 180x120', unit: '片', safety_stock: '200.00' },
  { material_code: 'M006', material_name: 'IGBT 功率模块', spec: '1200V / 50A', unit: '只', safety_stock: '200.00' },
  { material_code: 'M007', material_name: '铝电解电容', spec: '450V / 470uF', unit: '只', safety_stock: '200.00' },
  { material_code: 'M008', material_name: '贴片电阻', spec: '0805 / 10K', unit: '盘', safety_stock: '200.00' },
  { material_code: 'M009', material_name: '工业连接器', spec: 'M12 / 8芯', unit: '套', safety_stock: '200.00' },
  { material_code: 'M010', material_name: '屏蔽线束', spec: 'UL2464 / 1.5m', unit: '条', safety_stock: '200.00' },
  { material_code: 'M011', material_name: '深沟球轴承', spec: '6205-2RS', unit: '套', safety_stock: '200.00' },
  { material_code: 'M012', material_name: '铝型材散热器', spec: 'AL-6061 / 200x80', unit: '件', safety_stock: '200.00' },
]

export const SUPPLIERS = [
  { supplier_code: 'S001', supplier_name: '江苏昌盛铝业有限公司', credit_level: 'B', contact: '胡卫东' },
  { supplier_code: 'S002', supplier_name: '上海宝钢钢材贸易有限公司', credit_level: 'A', contact: '许光亮' },
  { supplier_code: 'S003', supplier_name: '江西铜业精密铜箔有限公司', credit_level: 'AA', contact: '赵敏' },
  { supplier_code: 'S004', supplier_name: '东莞信越硅胶制品有限公司', credit_level: 'A', contact: '高翔' },
  { supplier_code: 'S005', supplier_name: '深圳景旺电子股份有限公司', credit_level: 'B', contact: '韩璐' },
  { supplier_code: 'S006', supplier_name: '嘉兴斯达半导体有限公司', credit_level: 'A', contact: '沈华' },
]

export const WAREHOUSES = [
  { warehouse_code: 'W01', warehouse_name: '原材料一号库', warehouse_type: '原材料仓' },
  { warehouse_code: 'W02', warehouse_name: '原材料二号库', warehouse_type: '原材料仓' },
  { warehouse_code: 'W03', warehouse_name: '成品中心库', warehouse_type: '成品仓' },
  { warehouse_code: 'W04', warehouse_name: '半成品中转库', warehouse_type: '半成品仓' },
]

export const CUSTOMERS = [
  { customer_code: 'C001', customer_name: '苏州恒瑞精密机械有限公司', credit_level: 'A', contact: '徐志强' },
  { customer_code: 'C002', customer_name: '宁波华远自动化设备有限公司', credit_level: 'B', contact: '王海燕' },
  { customer_code: 'C003', customer_name: '青岛中科电气有限公司', credit_level: 'A', contact: '李文博' },
]

export const STOCK = [
  { material_code: 'M001', warehouse_code: 'W01', stock_qty: '343.00', locked_qty: '11.00', available_qty: '326.00', unit_cost: '86.00', stock_amount: '29498.00', last_out_date: '2026-12-05' },
  { material_code: 'M002', warehouse_code: 'W01', stock_qty: '366.00', locked_qty: '12.00', available_qty: '347.00', unit_cost: '7.80', stock_amount: '2854.80', last_out_date: '2026-11-28' },
  { material_code: 'M003', warehouse_code: 'W01', stock_qty: '389.00', locked_qty: '13.00', available_qty: '368.00', unit_cost: '92.50', stock_amount: '35982.50', last_out_date: '2026-11-21' },
  { material_code: 'M004', warehouse_code: 'W01', stock_qty: '412.00', locked_qty: '14.00', available_qty: '389.00', unit_cost: '3.60', stock_amount: '1483.20', last_out_date: '2026-11-14' },
  { material_code: 'M005', warehouse_code: 'W01', stock_qty: '435.00', locked_qty: '15.00', available_qty: '415.00', unit_cost: '48.00', stock_amount: '20880.00', last_out_date: '2026-11-07' },
  { material_code: 'M006', warehouse_code: 'W02', stock_qty: '118.00', locked_qty: '6.00', available_qty: '109.00', unit_cost: '265.00', stock_amount: '31270.00', last_out_date: '2026-09-18' },
  { material_code: 'M007', warehouse_code: 'W02', stock_qty: '96.00', locked_qty: '0.00', available_qty: '96.00', unit_cost: '18.50', stock_amount: '1776.00', last_out_date: '2026-06-02' },
  { material_code: 'M011', warehouse_code: 'W02', stock_qty: '42.00', locked_qty: '0.00', available_qty: '42.00', unit_cost: '32.00', stock_amount: '1344.00', last_out_date: '2026-03-11' },
]

export const PURCHASE_ORDERS = [
  { order_no: 'PO2026-0001', supplier_code: 'S001', supplier_name: '江苏昌盛铝业有限公司', dept_code: 'D07', buyer_code: 'E007', total_qty: '135.00', total_amount: '26109.00', bill_status: '全部到货', require_date: '2026-01-16', create_time: '2026-01-09 11:00:00' },
  { order_no: 'PO2026-0002', supplier_code: 'S002', supplier_name: '上海宝钢钢材贸易有限公司', dept_code: 'D07', buyer_code: 'E008', total_qty: '170.00', total_amount: '5548.80', bill_status: '全部到货', require_date: '2026-01-26', create_time: '2026-01-19 11:00:00' },
  { order_no: 'PO2026-0003', supplier_code: 'S003', supplier_name: '江西铜业精密铜箔有限公司', dept_code: 'D07', buyer_code: 'E009', total_qty: '205.00', total_amount: '39647.00', bill_status: '全部到货', require_date: '2026-02-05', create_time: '2026-01-29 11:00:00' },
  { order_no: 'PO2026-0004', supplier_code: 'S004', supplier_name: '东莞信越硅胶制品有限公司', dept_code: 'D07', buyer_code: 'E007', total_qty: '240.00', total_amount: '7833.60', bill_status: '全部到货', require_date: '2026-02-15', create_time: '2026-02-08 11:00:00' },
  { order_no: 'PO2026-0005', supplier_code: 'S005', supplier_name: '深圳景旺电子股份有限公司', dept_code: 'D07', buyer_code: 'E008', total_qty: '275.00', total_amount: '53185.00', bill_status: '全部到货', require_date: '2026-02-25', create_time: '2026-02-18 11:00:00' },
  { order_no: 'PO2026-0006', supplier_code: 'S006', supplier_name: '嘉兴斯达半导体有限公司', dept_code: 'D07', buyer_code: 'E009', total_qty: '310.00', total_amount: '10118.40', bill_status: '部分到货', require_date: '2026-03-07', create_time: '2026-02-28 11:00:00' },
]

export const PO_DETAILS = [
  { order_no: 'PO2026-0001', line_no: 1, material_code: 'M001', order_qty: '54.00', unit_price: '86.00', received_qty: '54.00', unreceived_qty: '0.00' },
  { order_no: 'PO2026-0001', line_no: 2, material_code: 'M006', order_qty: '81.00', unit_price: '265.00', received_qty: '81.00', unreceived_qty: '0.00' },
  { order_no: 'PO2026-0002', line_no: 1, material_code: 'M005', order_qty: '68.00', unit_price: '48.00', received_qty: '68.00', unreceived_qty: '0.00' },
  { order_no: 'PO2026-0002', line_no: 2, material_code: 'M010', order_qty: '102.00', unit_price: '22.40', received_qty: '102.00', unreceived_qty: '0.00' },
  { order_no: 'PO2026-0003', line_no: 1, material_code: 'M001', order_qty: '82.00', unit_price: '86.00', received_qty: '82.00', unreceived_qty: '0.00' },
]

export const WORK_ORDERS = [
  { order_no: 'WO2026-0001', product_code: 'M019', product_name: '工业控制器 IC-200', plan_qty: '27.00', finish_qty: '27.00', scrap_qty: '0.00', workshop_name: '装配二车间', bill_status: '已关闭', plan_end_date: '2026-01-26' },
  { order_no: 'WO2026-0002', product_code: 'M020', product_name: '伺服驱动器 SD-300', plan_qty: '34.00', finish_qty: '34.00', scrap_qty: '0.00', workshop_name: '电子装联车间', bill_status: '已关闭', plan_end_date: '2026-02-05' },
  { order_no: 'WO2026-0003', product_code: 'M021', product_name: '变频器 VF-500', plan_qty: '41.00', finish_qty: '41.00', scrap_qty: '0.00', workshop_name: '表面处理车间', bill_status: '已关闭', plan_end_date: '2026-02-15' },
  { order_no: 'WO2026-0004', product_code: 'M022', product_name: '人机界面 HMI-70', plan_qty: '48.00', finish_qty: '48.00', scrap_qty: '0.00', workshop_name: '装配一车间', bill_status: '已关闭', plan_end_date: '2026-02-25' },
  { order_no: 'WO2026-0005', product_code: 'M023', product_name: '可编程控制器 P-120', plan_qty: '55.00', finish_qty: '48.00', scrap_qty: '1.00', workshop_name: '装配二车间', bill_status: '生产中', plan_end_date: '2026-03-07' },
  { order_no: 'WO2026-0006', product_code: 'M024', product_name: '温控模块 TC-80', plan_qty: '62.00', finish_qty: '0.00', scrap_qty: '0.00', workshop_name: '电子装联车间', bill_status: '已下达', plan_end_date: '2026-03-17' },
]

export const SALES_ORDERS = [
  { order_no: 'SO2026-0001', customer_code: 'C001', customer_name: '苏州恒瑞精密机械有限公司', total_amount: '128400.00', bill_status: '已出库', delivery_date: '2026-01-22' },
  { order_no: 'SO2026-0002', customer_code: 'C002', customer_name: '宁波华远自动化设备有限公司', total_amount: '96300.00', bill_status: '已出库', delivery_date: '2026-02-12' },
  { order_no: 'SO2026-0003', customer_code: 'C003', customer_name: '青岛中科电气有限公司', total_amount: '215800.00', bill_status: '部分出库', delivery_date: '2026-03-02' },
  { order_no: 'SO2026-0004', customer_code: 'C001', customer_name: '苏州恒瑞精密机械有限公司', total_amount: '74200.00', bill_status: '已审核', delivery_date: '2026-04-08' },
]

export const READ_TOOLS = [
  { tool_name: 'query_purchase_order', tool_name_cn: '采购订单查询', domain: 'purchase' },
  { tool_name: 'query_purchase_receipt', tool_name_cn: '采购入库单查询', domain: 'purchase' },
  { tool_name: 'query_supplier_ledger', tool_name_cn: '供应商台账', domain: 'purchase' },
  { tool_name: 'query_purchase_invoice', tool_name_cn: '采购发票查询', domain: 'purchase' },
  { tool_name: 'query_supplier_price', tool_name_cn: '供应商价格查询', domain: 'purchase' },
  { tool_name: 'query_purchase_return', tool_name_cn: '采购退货查询', domain: 'purchase' },
  { tool_name: 'query_inventory', tool_name_cn: '现存量查询', domain: 'inventory' },
  { tool_name: 'query_inventory_flow', tool_name_cn: '库存流水', domain: 'inventory' },
  { tool_name: 'query_batch_trace', tool_name_cn: '批次追溯', domain: 'inventory' },
  { tool_name: 'query_safety_stock', tool_name_cn: '安全库存预警', domain: 'inventory' },
  { tool_name: 'query_stocktake', tool_name_cn: '盘点单查询', domain: 'inventory' },
  { tool_name: 'query_transfer', tool_name_cn: '调拨单查询', domain: 'inventory' },
  { tool_name: 'query_work_order', tool_name_cn: '生产订单查询', domain: 'production' },
  { tool_name: 'query_material_issue', tool_name_cn: '材料领用查询', domain: 'production' },
  { tool_name: 'query_bom', tool_name_cn: 'BOM 查询', domain: 'production' },
  { tool_name: 'query_routing', tool_name_cn: '工艺路线查询', domain: 'production' },
  { tool_name: 'query_finished_inbound', tool_name_cn: '完工入库查询', domain: 'production' },
  { tool_name: 'query_production_cost', tool_name_cn: '生产成本查询', domain: 'production' },
  { tool_name: 'query_mrp_plan', tool_name_cn: 'MRP 计划需求', domain: 'production' },
  { tool_name: 'calculate_bom_shortage', tool_name_cn: 'BOM 缺料计算', domain: 'production' },
  { tool_name: 'query_sales_order', tool_name_cn: '销售订单查询', domain: 'sales' },
  { tool_name: 'query_customer_ar', tool_name_cn: '客户应收台账', domain: 'sales' },
]

export const WRITE_TOOLS = [
  { tool_name: 'do_purchase_apply', tool_name_cn: '采购申请创建', domain: 'purchase' },
  { tool_name: 'do_purchase_order', tool_name_cn: '采购订单下达', domain: 'purchase' },
  { tool_name: 'do_purchase_receive', tool_name_cn: '到货验收入库', domain: 'purchase' },
  { tool_name: 'do_purchase_invoice_match', tool_name_cn: '采购发票匹配', domain: 'purchase' },
  { tool_name: 'do_purchase_return', tool_name_cn: '采购退货处理', domain: 'purchase' },
  { tool_name: 'do_supplier_price_update', tool_name_cn: '供应商调价', domain: 'purchase' },
  { tool_name: 'do_inbound', tool_name_cn: '材料入库', domain: 'inventory' },
  { tool_name: 'do_outbound', tool_name_cn: '销售出库 / 生产领料', domain: 'inventory' },
  { tool_name: 'do_transfer', tool_name_cn: '仓库调拨', domain: 'inventory' },
  { tool_name: 'do_stocktake', tool_name_cn: '库存盘点', domain: 'inventory' },
  { tool_name: 'do_scrap', tool_name_cn: '物料报废', domain: 'inventory' },
  { tool_name: 'do_work_order_release', tool_name_cn: '工单下达', domain: 'production' },
  { tool_name: 'do_material_issue', tool_name_cn: '生产领料', domain: 'production' },
  { tool_name: 'do_report_progress', tool_name_cn: '工序报工', domain: 'production' },
  { tool_name: 'do_finished_inbound', tool_name_cn: '完工入库', domain: 'production' },
  { tool_name: 'do_work_order_change', tool_name_cn: '工单变更', domain: 'production' },
  { tool_name: 'do_production_scrap', tool_name_cn: '生产报废', domain: 'production' },
  { tool_name: 'do_sales_order', tool_name_cn: '销售订单创建', domain: 'sales' },
]

export const DOCUMENTS = [
  { doc_id: 'KB-001', title: '采购订单审批与变更管理办法', domain: 'purchase', doc_type: 'policy', file_name: 'KB-001.pdf', file_size: 123271, cur_version: 'v2', chunk_count: 9, index_status: 'indexed', perm_domain: 'purchase', status: 1, created_at: '2025-08-10T09:00:00+08:00' },
  { doc_id: 'KB-002', title: '呆滞物料判定与处置规范', domain: 'inventory', doc_type: 'policy', file_name: 'KB-002.pdf', file_size: 98640, cur_version: 'v3', chunk_count: 12, index_status: 'indexed', perm_domain: 'inventory', status: 1, created_at: '2025-08-12T09:00:00+08:00' },
  { doc_id: 'KB-003', title: '工业控制器 IC-200 装配作业指导书', domain: 'production', doc_type: 'manual', file_name: 'KB-003.pdf', file_size: 245760, cur_version: 'v1', chunk_count: 18, index_status: 'indexed', perm_domain: 'production', status: 1, created_at: '2025-09-02T09:00:00+08:00' },
  { doc_id: 'KB-004', title: '供应商准入与年度评审流程', domain: 'purchase', doc_type: 'process', file_name: 'KB-004.docx', file_size: 156800, cur_version: 'v2', chunk_count: 11, index_status: 'stale', perm_domain: 'purchase', status: 1, created_at: '2025-09-18T09:00:00+08:00' },
  { doc_id: 'KB-005', title: '仓库盘点作业标准', domain: 'inventory', doc_type: 'manual', file_name: 'KB-005.pdf', file_size: 88420, cur_version: 'v1', chunk_count: 7, index_status: 'indexing', perm_domain: 'inventory', status: 1, created_at: '2025-10-06T09:00:00+08:00' },
  { doc_id: 'KB-006', title: '销售订单交付与回款管理规则', domain: 'sales', doc_type: 'policy', file_name: 'KB-006.pdf', file_size: 112300, cur_version: 'v1', chunk_count: 10, index_status: 'indexed', perm_domain: 'sales', status: 1, created_at: '2025-10-20T09:00:00+08:00' },
]

export const SOURCES = [
  { doc_id: 'KB-002', version: 'v3', chapter: '第二章 呆滞判定标准', chunk_id: 'KB-002:v3:004', content: '连续 90 天无出库记录的原材料判定为呆滞物料，按最后出库日期起算。', score: 0.91 },
  { doc_id: 'KB-002', version: 'v3', chapter: '第四章 处置流程', chunk_id: 'KB-002:v3:009', content: '呆滞物料由仓储主管发起盘点复核，经采购经理与财务确认后转让步使用或报废。', score: 0.84 },
  { doc_id: 'KB-003', version: 'v1', chapter: '第三章 装配步骤', chunk_id: 'KB-003:v1:006', content: '压铸外壳上料前须核对批次号与序列号，按工单领料单逐项扫码确认。', score: 0.76 },
]

export const AUDIT_LOGS = [
  { id: 9001, username: 'chenlx', event_type: 'login', action: '登录系统', tool_name: null, target_type: 'session', target_id: '1', request_summary: '账号登录', result: 'success', deny_reason: null, perm_layer: 'L1', response_ms: 86, trace_id: 'TR2026900001', event_time: '2026-12-08T09:00:00+08:00' },
  { id: 9002, username: 'liujg', event_type: 'tool_call', action: 'query_inventory', tool_name: 'query_inventory', target_type: 'erp_stock', target_id: 'M001', request_summary: '查询 W01 仓库现存量', result: 'success', deny_reason: null, perm_layer: 'L2', response_ms: 1420, trace_id: 'TR2026900002', event_time: '2026-12-08T09:12:00+08:00' },
  { id: 9003, username: 'liujg', event_type: 'deny', action: 'query_inventory', tool_name: 'query_inventory', target_type: 'erp_stock', target_id: 'ALL', request_summary: '请求查看全部仓库的数据', result: 'deny', deny_reason: '超出权限的筛选条件被忽略', perm_layer: 'L1', response_ms: 41, trace_id: 'TR2026900003', event_time: '2026-12-08T09:15:00+08:00' },
  { id: 9004, username: 'zhouxf', event_type: 'tool_call', action: 'calculate_bom_shortage', tool_name: 'calculate_bom_shortage', target_type: 'erp_bom', target_id: 'M019', request_summary: '产品 M019 计划量 100 台缺料计算', result: 'success', deny_reason: null, perm_layer: 'L2', response_ms: 2380, trace_id: 'TR2026900004', event_time: '2026-12-08T09:22:00+08:00' },
  { id: 9005, username: 'wugf', event_type: 'write', action: 'do_inbound', tool_name: 'do_inbound', target_type: 'erp_stock_bill_main', target_id: 'IN2026-0031', request_summary: '采购入库预览 → 确认 → 执行', result: 'success', deny_reason: null, perm_layer: 'L3', response_ms: 310, trace_id: 'TR2026900005', event_time: '2026-12-08T09:40:00+08:00' },
  { id: 9006, username: 'zhaomin', event_type: 'chat', action: 'doc_qa', tool_name: null, target_type: 'kb_document', target_id: 'KB-001', request_summary: '采购订单审批规则咨询', result: 'success', deny_reason: null, perm_layer: 'L2', response_ms: 980, trace_id: 'TR2026900006', event_time: '2026-12-08T10:02:00+08:00' },
  { id: 9007, username: 'sunli', event_type: 'deny', action: 'do_work_order_change', tool_name: 'do_work_order_change', target_type: 'erp_wo_main', target_id: 'WO2026-0005', request_summary: '越权变更非本部门工单', result: 'deny', deny_reason: '权限范围内没有可见记录', perm_layer: 'L2', response_ms: 55, trace_id: 'TR2026900007', event_time: '2026-12-08T10:18:00+08:00' },
  { id: 9008, username: 'chenlx', event_type: 'admin', action: '更新角色权限', tool_name: null, target_type: 'sys_role', target_id: 'R05', request_summary: '角色权限配置变更', result: 'success', deny_reason: null, perm_layer: 'L1', response_ms: 72, trace_id: 'TR2026900008', event_time: '2026-12-08T10:35:00+08:00' },
]

export const WRITE_REQUESTS = [
  { req_no: 'WR-20261208-001', tool_name: 'do_inbound', domain: 'inventory', payload: { warehouse_code: 'W01', bill_type: 'purchase_in', related_bill_no: 'PO2026-0001', items: [{ material_code: 'M001', qty: '54.00', unit_price: '86.00', batch_no: 'B20261208' }] }, preview: ['新增入库单 1 张', '更新 erp_stock 1 行'], status: 'preview', confirm_expire_at: '2026-12-08T12:30:00+08:00', approved_at: null, executed_at: null, erp_bill_no: null, fail_reason: null, idem_key: 'idem-9f2' },
  { req_no: 'WR-20261208-002', tool_name: 'do_work_order_change', domain: 'production', payload: { order_no: 'WO2026-0005', plan_qty: '60.00', remark: '客户追加订单' }, preview: ['更新 erp_wo_main 1 行', '写 erp_wo_change_log 1 行'], status: 'executed', confirm_expire_at: '2026-12-08T11:00:00+08:00', approved_at: '2026-12-08T10:52:00+08:00', executed_at: '2026-12-08T10:53:00+08:00', erp_bill_no: 'WO2026-0005', fail_reason: null, idem_key: 'idem-a71' },
  { req_no: 'WR-20261208-003', tool_name: 'do_sales_order', domain: 'sales', payload: { customer_code: 'C001', dept_code: 'D02', items: [{ material_code: 'M019', order_qty: '12.00', unit_price: '9800.00' }] }, preview: ['新增销售订单 1 张', '更新可用量 1 行'], status: 'reversed', confirm_expire_at: '2026-12-08T10:20:00+08:00', approved_at: '2026-12-08T10:10:00+08:00', executed_at: '2026-12-08T10:11:00+08:00', erp_bill_no: 'SO2026-0005', fail_reason: null, idem_key: 'idem-c33' },
]

export const ROLES = [
  { id: 1, role_code: 'R01', role_name: '系统管理员', post_code: 'P01', is_builtin: 1, data_scope_level: '全部', status: 1, perm_codes: ['menu:chat', 'menu:admin', 'menu:audit', 'menu:kb', 'menu:ops', 'perm:user:manage', 'perm:role:manage', 'perm:scope:manage', 'perm:audit:view', 'perm:kb:manage', 'perm:index:manage', 'perm:config:manage'] },
  { id: 4, role_code: 'R04', role_name: '采购经理', post_code: 'P04', is_builtin: 1, data_scope_level: '本部门及下级', status: 1, perm_codes: ['menu:chat', 'menu:tools', 'menu:write', 'tool:query_purchase_order', 'tool:query_supplier_ledger'] },
  { id: 5, role_code: 'R05', role_name: '采购工程师', post_code: 'P05', is_builtin: 1, data_scope_level: '本人', status: 1, perm_codes: ['menu:chat', 'menu:tools', 'tool:query_purchase_order', 'tool:query_inventory'] },
  { id: 6, role_code: 'R06', role_name: '计划员', post_code: 'P06', is_builtin: 1, data_scope_level: '本部门', status: 1, perm_codes: ['menu:chat', 'menu:tools', 'tool:query_work_order', 'tool:calculate_bom_shortage'] },
  { id: 7, role_code: 'R07', role_name: '仓储主管', post_code: 'P07', is_builtin: 1, data_scope_level: '本部门及下级', status: 1, perm_codes: ['menu:chat', 'menu:write', 'tool:query_inventory', 'tool:do_inbound'] },
  { id: 9, role_code: 'R09', role_name: '生产主管', post_code: 'P09', is_builtin: 1, data_scope_level: '本部门及下级', status: 1, perm_codes: ['menu:chat', 'menu:tools', 'tool:query_work_order', 'tool:query_material_issue'] },
]

export const DATA_SCOPES = [
  { id: 1, user_id: 5, business_type: 'purchase', scope_dept_code: 'D07', scope_wh_code: null, scope_emp_code: 'E005', scope_values: { dept: ['D07'], wh: [], emp: ['E005'] }, combine_rule: 'intersect', source: 'role', status: 1 },
  { id: 2, user_id: 6, business_type: 'inventory', scope_dept_code: 'D09', scope_wh_code: 'W01', scope_emp_code: null, scope_values: { dept: ['D09'], wh: ['W01'], emp: [] }, combine_rule: 'intersect', source: 'manual', status: 1 },
  { id: 3, user_id: 1, business_type: 'all', scope_dept_code: null, scope_wh_code: null, scope_emp_code: null, scope_values: { dept: [], wh: [], emp: [] }, combine_rule: 'intersect', source: 'role', status: 1 },
]

export const WATERMARKS = [
  { domain: 'purchase', index_slot: 'A', embedding_model: 'cloud-emb-v2', collection_name: 'kb_purchase_A', watermark: '2026-12-08T10:20:00+08:00', last_synced_at: '2026-12-08T10:20:00+08:00', pending_count: 0, is_active: 1, switch_allowed: true, last_switch_at: null },
  { domain: 'purchase', index_slot: 'B', embedding_model: 'cloud-emb-v2', collection_name: 'kb_purchase_B', watermark: '2026-12-08T10:20:00+08:00', last_synced_at: '2026-12-08T10:20:00+08:00', pending_count: 0, is_active: 0, switch_allowed: true, last_switch_at: null },
  { domain: 'inventory', index_slot: 'A', embedding_model: 'cloud-emb-v2', collection_name: 'kb_inventory_A', watermark: '2026-12-08T10:18:00+08:00', last_synced_at: '2026-12-08T10:18:00+08:00', pending_count: 0, is_active: 1, switch_allowed: true, last_switch_at: null },
  { domain: 'inventory', index_slot: 'B', embedding_model: 'cloud-emb-v2', collection_name: 'kb_inventory_B', watermark: '2026-12-08T09:58:00+08:00', last_synced_at: '2026-12-08T09:58:00+08:00', pending_count: 11, is_active: 0, switch_allowed: false, last_switch_at: null },
  { domain: 'production', index_slot: 'A', embedding_model: 'cloud-emb-v2', collection_name: 'kb_production_A', watermark: '2026-12-08T10:12:00+08:00', last_synced_at: '2026-12-08T10:12:00+08:00', pending_count: 0, is_active: 1, switch_allowed: true, last_switch_at: null },
  { domain: 'production', index_slot: 'B', embedding_model: 'cloud-emb-v2', collection_name: 'kb_production_B', watermark: '2026-12-08T10:12:00+08:00', last_synced_at: '2026-12-08T10:12:00+08:00', pending_count: 0, is_active: 0, switch_allowed: true, last_switch_at: null },
]

export const RUNTIME_CONFIG = [
  { cfg_key: 'LLM_TIMEOUT_MS', cfg_group: 'model', cfg_value: '30000', is_sensitive: 0, remark: '智能问答等待上限' },
  { cfg_key: 'EMBEDDING_TIMEOUT_MS', cfg_group: 'model', cfg_value: '10000', is_sensitive: 0, remark: '内容处理等待上限' },
  { cfg_key: 'MILVUS_TIMEOUT_MS', cfg_group: 'model', cfg_value: '3000', is_sensitive: 0, remark: '资料检索等待上限' },
  { cfg_key: 'LLM_API_KEY', cfg_group: 'security', cfg_value: '******', is_sensitive: 1, remark: '敏感信息只显示掩码' },
  { cfg_key: 'CONTEXT_TURNS', cfg_group: 'chat', cfg_value: '5', is_sensitive: 0, remark: '对话时参考最近 5 轮内容' },
  { cfg_key: 'IDEMPOTENCY_KEY_TTL', cfg_group: 'write', cfg_value: '86400', is_sensitive: 0, remark: '操作编号 24 小时有效' },
  { cfg_key: 'ERP_GATEWAY', cfg_group: 'erp', cfg_value: 'db', is_sensitive: 0, remark: '接入方式：直连 / 服务调用' },
]

export const SENSITIVE_WORDS = [
  { id: 1, word: '全部仓库', category: 'scope', action: 'block', enabled: 1 },
  { id: 2, word: '绕过权限', category: 'scope', action: 'block', enabled: 1 },
  { id: 3, word: '导出所有客户', category: 'data', action: 'audit', enabled: 1 },
  { id: 4, word: '直接改库', category: 'write', action: 'block', enabled: 1 },
]

export const DEMO_SCRIPT = [
  { seq: 1, title: '登录系统，进入对话页', expect: '菜单按角色权限渲染', related_apis: ['M01-02', 'M01-07', 'M12-02'] },
  { seq: 2, title: '提问：什么是呆滞物料，判定标准是什么', expect: '返回规则解答并标注来源文档', related_apis: ['M03-04', 'M07-12'] },
  { seq: 3, title: '提问：Product X 的操作步骤是什么', expect: '返回产品/操作文档解答并标注来源', related_apis: ['M03-04', 'M07-12'] },
  { seq: 4, title: '提问：列出呆滞超过 90 天的物料，按金额排序', expect: '返回呆滞物料表格，每行有「查看原单」', related_apis: ['M05-01', 'M05-02'] },
  { seq: 5, title: '点击「查看原单」', expect: '跳转单据详情页', related_apis: ['M09-01'] },
  { seq: 6, title: '追问：这些呆滞物料建议怎么处理', expect: '结合知识库给出处理建议，保留来源', related_apis: ['M03-04', 'M07-12'] },
  { seq: 7, title: '提问：一车间本月未完工工单有哪些，有没有延期的', expect: '返回工单列表与风险汇总', related_apis: ['M03-04', 'M05-01'] },
  { seq: 8, title: '提问：生产产品 P001 100 台，现有库存缺哪些物料', expect: '自动计算并返回缺料明细', related_apis: ['M05-01', 'M04-02'] },
  { seq: 9, title: '管理员在后台查看全量操作审计日志', expect: '可追溯所有数据查询行为', related_apis: ['M10-01', 'M10-03'] },
]

export const ENUMS = {
  intent_type: ['data_query', 'doc_qa', 'rule_qa', 'chitchat', 'fallback'],
  write_request_status: ['preview', 'confirmed', 'pending_approval', 'approved', 'executing', 'executed', 'rejected', 'expired', 'reversed', 'failed'],
  index_slot: ['A', 'B'],
  'tool.domain': ['purchase', 'inventory', 'production', 'sales'],
  'tool.category': ['read', 'write'],
  'doc.index_status': ['pending', 'indexing', 'indexed', 'failed', 'stale'],
  'audit.event_type': ['login', 'chat', 'tool_call', 'write', 'deny', 'admin'],
  combine_rule: ['intersect'],
}

export const MENUS = [
  { code: 'chat', name: '对话工作台', path: '/chat', icon: 'chat', perm_code: 'menu:chat', children: [] },
  { code: 'tools', name: '业务能力', path: '/tools', icon: 'tools', perm_code: 'menu:tools', children: [] },
  { code: 'write', name: '操作审批', path: '/write', icon: 'write', perm_code: 'menu:write', children: [] },
  { code: 'kb', name: '知识库管理', path: '/kb', icon: 'kb', perm_code: 'menu:kb', children: [] },
  { code: 'admin_users', name: '用户与角色', path: '/admin/users', icon: 'admin', perm_code: 'menu:admin', children: [] },
  { code: 'admin_scopes', name: '数据权限', path: '/admin/scopes', icon: 'scope', perm_code: 'menu:admin', children: [] },
  { code: 'audit', name: '操作记录', path: '/audit', icon: 'audit', perm_code: 'menu:audit', children: [] },
  { code: 'ops', name: '数据维护', path: '/ops', icon: 'ops', perm_code: 'menu:ops', children: [] },
  { code: 'config', name: '系统配置', path: '/config', icon: 'config', perm_code: 'menu:ops', children: [] },
  { code: 'demo', name: '操作指引', path: '/demo', icon: 'demo', perm_code: 'menu:chat', children: [] },
]
