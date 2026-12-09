"""40 工具注册表 + L1 参数白名单（T8 · 09 §9 / 08 M05.A / M06.A，X-02/U-08 裁决）。

设计（注册表配置化：新增工具只改本数据、不发版）：
- TOOL_CATALOG 是一期 22 只读 + 18 写工具的唯一事实源，tool_name 与 08 逐字一致；
- 每个工具的 allowed_params 即 L1 白名单——只放行纯业务条件，绝不含 scope_*/data_scope/
  all_warehouse/user_role/is_admin（R-07 / U-08 铁律）；
- required_params 为必填组合（4002 追问依据），param_types 做类型校验（4001）；
- 本模块是纯数据 + 纯函数，不 import 任何层；DAO/Service 只读，不写。

白名单来源：08 §5.M05.A / M06.A 的 IN 关键字段 + 通用入参；未列字段一律拒绝（fail-closed）。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.contracts.enums import Domain, ToolCategory

# 所有只读工具通用入参（08 M05.A）。
COMMON_READ_PARAMS: frozenset[str] = frozenset(
    {"date_from", "date_to", "page", "page_size", "keyword", "limit", "offset"}
)

# 越权字段黑名单：即使出现在 schema 也强制拒绝并留痕（L1 必测 TC-02）。
FORBIDDEN_PARAMS: frozenset[str] = frozenset(
    {
        "scope_dept_code", "scope_wh_code", "scope_emp_code", "scope_values",
        "data_scope", "all_warehouse", "user_role", "is_admin", "combine_rule",
        "principal", "trace_id", "perm_snapshot",
    }
)


@dataclass(frozen=True, slots=True)
class ToolSpec:
    tool_name: str
    domain: Domain
    category: ToolCategory
    description: str
    allowed_params: frozenset[str]
    required_params: frozenset[str] = frozenset()
    erp_table: str | None = None       # db 模式主数据来源表（db/http 共用同一映射）
    erp_api: str | None = None         # http 模式 M13 路径
    jump_template: str | None = None   # U-13：/mock/bill/{bill_type}/{bill_no}
    require_confirm: bool = False
    require_approval: bool = False
    allow_reversal: bool = False

    @property
    def perm_code(self) -> str:
        return f"tool.{'write' if self.category == ToolCategory.WRITE else 'query'}.{self.tool_name}"


def _read(
    name: str, domain: Domain, desc: str, params: list[str],
    table: str, *, required: list[str] | None = None, jump: bool = True,
) -> ToolSpec:
    return ToolSpec(
        tool_name=name, domain=domain, category=ToolCategory.READ, description=desc,
        allowed_params=COMMON_READ_PARAMS | frozenset(params),
        required_params=frozenset(required or []),
        erp_table=table, erp_api=f"/api/v1/erp-sim/query/{name}",
        jump_template="/mock/bill/{bill_type}/{bill_no}" if jump else None,
    )


def _write(
    name: str, domain: Domain, desc: str, params: list[str], table: str, *,
    required: list[str] | None = None, reversal: bool = False,
) -> ToolSpec:
    return ToolSpec(
        tool_name=name, domain=domain, category=ToolCategory.WRITE, description=desc,
        allowed_params=frozenset(params),
        required_params=frozenset(required or []),
        erp_table=table, erp_api=f"/api/v1/erp-sim/write/{name}",
        require_confirm=True, require_approval=True, allow_reversal=reversal,
    )


# ---------------------------------------------------------------------------
# 22 只读工具（09 §9.1 / 08 M05.A）
# ---------------------------------------------------------------------------
READ_TOOLS: tuple[ToolSpec, ...] = (
    _read("query_purchase_order", Domain.PURCHASE, "采购订单查询（供应商/日期/状态/明细）",
          ["supplier_code", "order_no", "bill_status", "material_code", "buyer_code"], "erp_po_main"),
    _read("query_purchase_receipt", Domain.PURCHASE, "采购入库单查询",
          ["bill_no", "order_no", "warehouse_code"], "erp_stock_bill_main"),
    _read("query_supplier_ledger", Domain.PURCHASE, "供应商台账",
          ["supplier_code"], "erp_payable_ledger"),
    _read("query_purchase_invoice", Domain.PURCHASE, "采购发票查询（勾稽状态）",
          ["supplier_code", "match_status"], "erp_invoice_main"),
    _read("query_supplier_price", Domain.PURCHASE, "供应商价格查询（协议价/阶梯价）",
          ["supplier_code", "material_code", "price_type", "effective_date"], "erp_supplier_price"),
    _read("query_purchase_return", Domain.PURCHASE, "采购退货查询",
          ["supplier_code", "bill_no"], "erp_stock_bill_main"),
    _read("query_inventory", Domain.INVENTORY, "现存量（可用量扣锁单）",
          ["material_code", "warehouse_code", "batch_no", "slow_days"], "erp_stock"),
    _read("query_inventory_flow", Domain.INVENTORY, "库存流水台账",
          ["material_code", "warehouse_code"], "erp_inventory_ledger",
          required=["date_from", "date_to"], jump=False),
    _read("query_batch_trace", Domain.INVENTORY, "批次/序列号追溯",
          ["batch_no", "material_code", "serial_no"], "erp_stock_batch"),
    _read("query_safety_stock", Domain.INVENTORY, "安全库存预警",
          ["warehouse_code", "alert_type", "material_code"], "erp_stock_alert"),
    _read("query_stocktake", Domain.INVENTORY, "盘点单与差异",
          ["bill_no", "warehouse_code"], "erp_stocktake_diff"),
    _read("query_transfer", Domain.INVENTORY, "调拨单与签收状态",
          ["bill_no", "warehouse_code", "in_transit"], "erp_stock_bill_main"),
    _read("query_work_order", Domain.PRODUCTION, "生产订单与延期识别",
          ["order_no", "workshop_code", "bill_status", "product_code", "is_delayed"], "erp_wo_main"),
    _read("query_material_issue", Domain.PRODUCTION, "材料领用与缺料",
          ["order_no", "material_code", "workshop_code"], "erp_wo_material"),
    _read("query_bom", Domain.PRODUCTION, "BOM 层级与替代料",
          ["product_code", "bom_version", "bom_level"], "erp_bom", jump=False),
    _read("query_routing", Domain.PRODUCTION, "工艺路线与工序",
          ["product_code", "routing_version", "process_code"], "erp_routing", jump=False),
    _read("query_finished_inbound", Domain.PRODUCTION, "完工入库与副产品",
          ["order_no"], "erp_wo_byproduct"),
    _read("query_production_cost", Domain.PRODUCTION, "生产成本归集",
          ["order_no", "period", "product_code"], "erp_cost_allocation", jump=False),
    _read("query_mrp_plan", Domain.PRODUCTION, "MRP 计划需求",
          ["plan_no", "material_code", "plan_date", "plan_type"], "erp_mrp_plan"),
    _read("calculate_bom_shortage", Domain.PRODUCTION, "BOM 缺料计算（一期单次）",
          ["product_code", "plan_qty", "bom_version", "warehouse_code"], "erp_bom",
          required=["product_code", "plan_qty"], jump=False),
    _read("query_sales_order", Domain.SALES, "销售订单与交付进度",
          ["customer_code", "order_no", "bill_status", "salesman_code"], "erp_so_main"),
    _read("query_customer_ar", Domain.SALES, "客户应收台账与逾期",
          ["customer_code", "is_overdue"], "erp_receivable_ledger"),
)

# ---------------------------------------------------------------------------
# 18 写操作工具（09 §9.2 / 08 M06.A）
# ---------------------------------------------------------------------------
WRITE_TOOLS: tuple[ToolSpec, ...] = (
    _write("do_purchase_apply", Domain.PURCHASE, "采购申请创建",
           ["dept_code", "applicant", "require_date", "remark", "items"], "erp_pr_main",
           required=["dept_code", "applicant", "items"]),
    _write("do_purchase_order", Domain.PURCHASE, "采购订单下达",
           ["supplier_code", "dept_code", "buyer_code", "require_date", "source_pr_no", "items"],
           "erp_po_main", required=["supplier_code", "dept_code", "items"], reversal=True),
    _write("do_purchase_receive", Domain.PURCHASE, "到货验收+入库",
           ["order_no", "warehouse_code", "items"], "erp_stock_bill_main",
           required=["order_no", "warehouse_code", "items"], reversal=True),
    _write("do_purchase_invoice_match", Domain.PURCHASE, "采购发票匹配",
           ["supplier_code", "bill_no", "invoice_no", "amount"], "erp_invoice_main",
           required=["supplier_code", "bill_no", "invoice_no", "amount"]),
    _write("do_purchase_return", Domain.PURCHASE, "采购退货处理",
           ["supplier_code", "order_no", "warehouse_code", "items", "reason"],
           "erp_stock_bill_main", required=["supplier_code", "warehouse_code", "items"], reversal=True),
    _write("do_supplier_price_update", Domain.PURCHASE, "供应商调价",
           ["supplier_code", "material_code", "unit_price", "effective_date", "expire_date", "price_type"],
           "erp_supplier_price", required=["supplier_code", "material_code", "unit_price", "effective_date"]),
    _write("do_inbound", Domain.INVENTORY, "材料入库",
           ["warehouse_code", "bill_type", "items", "related_bill_no"], "erp_stock_bill_main",
           required=["warehouse_code", "bill_type", "items"], reversal=True),
    _write("do_outbound", Domain.INVENTORY, "销售出库/生产领料",
           ["warehouse_code", "bill_type", "related_bill_no", "items"], "erp_stock_bill_main",
           required=["warehouse_code", "bill_type", "items"], reversal=True),
    _write("do_transfer", Domain.INVENTORY, "仓库调拨（同事务双单）",
           ["from_warehouse_code", "to_warehouse_code", "items"], "erp_stock_bill_main",
           required=["from_warehouse_code", "to_warehouse_code", "items"], reversal=True),
    _write("do_stocktake", Domain.INVENTORY, "库存盘点结果录入",
           ["warehouse_code", "items", "remark"], "erp_stocktake_diff",
           required=["warehouse_code", "items"]),
    _write("do_scrap", Domain.INVENTORY, "物料报废",
           ["warehouse_code", "items", "reason"], "erp_stock_bill_main",
           required=["warehouse_code", "items", "reason"], reversal=True),
    _write("do_work_order_release", Domain.PRODUCTION, "工单下达（按 BOM/工艺展开）",
           ["product_code", "plan_qty", "workshop_code", "plan_start_date", "plan_end_date",
            "bom_version", "routing_version", "source_bill_no"], "erp_wo_main",
           required=["product_code", "plan_qty", "workshop_code", "plan_start_date", "plan_end_date"]),
    _write("do_material_issue", Domain.PRODUCTION, "生产领料",
           ["order_no", "warehouse_code", "items"], "erp_wo_material",
           required=["order_no", "warehouse_code", "items"], reversal=True),
    _write("do_report_progress", Domain.PRODUCTION, "工序报工",
           ["order_no", "seq_no", "finish_qty", "scrap_qty", "operator"], "erp_wo_process",
           required=["order_no", "seq_no", "finish_qty"]),
    _write("do_finished_inbound", Domain.PRODUCTION, "完工入库",
           ["order_no", "warehouse_code", "finish_qty", "scrap_qty", "batch_no"],
           "erp_stock_bill_main", required=["order_no", "warehouse_code", "finish_qty"], reversal=True),
    _write("do_work_order_change", Domain.PRODUCTION, "工单变更（写变更历史）",
           ["order_no", "plan_qty", "plan_end_date", "remark"], "erp_wo_change_log",
           required=["order_no", "remark"]),
    _write("do_production_scrap", Domain.PRODUCTION, "生产报废",
           ["order_no", "seq_no", "scrap_qty", "reason"], "erp_wo_process",
           required=["order_no", "scrap_qty", "reason"]),
    _write("do_sales_order", Domain.SALES, "销售订单创建",
           ["customer_code", "dept_code", "salesman_code", "delivery_date", "delivery_address", "items"],
           "erp_so_main", required=["customer_code", "dept_code", "items"], reversal=True),
)

ALL_TOOLS: tuple[ToolSpec, ...] = READ_TOOLS + WRITE_TOOLS
TOOL_BY_NAME: dict[str, ToolSpec] = {t.tool_name: t for t in ALL_TOOLS}

assert len(READ_TOOLS) == 22 and len(WRITE_TOOLS) == 18 and len(TOOL_BY_NAME) == 40


def param_schema(spec: ToolSpec) -> dict:
    """生成 JSON Schema（M04-03 前后端表单生成用；X-02 配置化载体）。"""
    props: dict[str, object] = {}
    for name in sorted(spec.allowed_params):
        if name in {"page", "page_size", "limit", "offset", "seq_no", "bom_level", "slow_days", "plan_qty"}:
            typ = "integer" if name in {"page", "page_size", "limit", "offset", "seq_no", "bom_level", "slow_days"} else "number"
        elif name in {"in_transit", "is_delayed", "is_overdue"}:
            typ = "boolean"
        elif name == "items":
            typ = "array"
        else:
            typ = "string"
        props[name] = {"type": typ}
    return {
        "type": "object",
        "properties": props,
        "required": sorted(spec.required_params),
        "additionalProperties": False,
        "description": spec.description,
    }


def describe(spec: ToolSpec) -> dict:
    """M04 工具详情 VO 序列化（不含任何权限字段）。"""
    return {
        "tool_name": spec.tool_name,
        "domain": spec.domain.value,
        "tool_category": spec.category.value,
        "perm_code": spec.perm_code,
        "description": spec.description,
        "param_schema": param_schema(spec),
        "erp_api": spec.erp_api,
        "jump_template": spec.jump_template,
        "require_confirm": spec.require_confirm,
        "require_approval": spec.require_approval,
        "allow_reversal": spec.allow_reversal,
        "phase": "P1",
        "status": 1,
    }


__all__ = [
    "ToolSpec", "READ_TOOLS", "WRITE_TOOLS", "ALL_TOOLS", "TOOL_BY_NAME",
    "COMMON_READ_PARAMS", "FORBIDDEN_PARAMS", "param_schema", "describe",
]
