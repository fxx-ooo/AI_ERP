"""ERP 库 ORM 模型生成器（T3 工程化工具）。

用途：从 database/02_schema_erp.sql（唯一真源）解析 53 张 erp_* 表的列定义、
      索引与唯一约束，自动生成 SQLAlchemy 2.x 声明式模型（同步 Session + pymysql）。
      将来 DDL 变更时重跑本脚本即可保持 ORM 与库表同步，避免手工逐列维护出错。

纪律（与 dao/models/system.py 同构）：
- DDL 是唯一真源；生成器不新增/删减任何业务列；
- 六通用字段走 AuditColumns mixin、三维锚点走 ScopeColumns mixin（列集合对账时从 mixin 展开）；
- MySQL 方言类型：BIGINT UNSIGNED / TINYINT / DECIMAL(p,s) / VARCHAR(n) / DATE / DATETIME / INT；
- 零物理外键；JSON/TEXT 无 DEFAULT（本批 DDL 无 JSON/TEXT 列）；
- 按业务域分包，单文件不超 500 行；依赖方向 dao → contracts/core，不 import services/controllers。

用法：
    python backend/scripts/gen_erp_models.py            # 生成（写文件）
    python backend/scripts/gen_erp_models.py --dry-run # 只解析并打印统计，不写文件
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DDL_PATH = PROJECT_ROOT / "database" / "02_schema_erp.sql"
MODELS_DIR = PROJECT_ROOT / "backend" / "app" / "dao" / "models"

# 六通用字段 / 三维锚点由 mixin 提供，解析时从业务列中剔除（对账时再展开）
AUDIT_COLS = {"id", "creator", "auditor", "created_at", "updated_at", "is_deleted"}
SCOPE_COLS = {"scope_dept_code", "scope_wh_code", "scope_emp_code"}

# 业务域分包：表前缀/关键表名 → 文件名（按 DDL 顺序归类，便于逐文件对账）
DOMAIN_FILES = {
    "organization": ("organization.py", "组织/权限/主数据", [
        "erp_department", "erp_employee", "erp_role", "erp_emp_role", "erp_data_permission",
        "erp_material", "erp_warehouse", "erp_supplier", "erp_customer", "erp_workshop",
        "erp_process", "erp_outsource_supplier", "erp_post",
    ]),
    "purchase": ("purchase.py", "采购域", [
        "erp_mrp_plan", "erp_pr_main", "erp_pr_detail", "erp_po_main", "erp_po_detail",
    ]),
    "sales": ("sales.py", "销售域", ["erp_so_main", "erp_so_detail"]),
    "production": ("production.py", "生产域", [
        "erp_bom", "erp_routing", "erp_wo_main", "erp_wo_material", "erp_wo_process",
        "erp_outsource_order", "erp_wo_byproduct", "erp_wo_change_log",
    ]),
    "inventory": ("inventory.py", "库存域", [
        "erp_stock_bill_main", "erp_stock_bill_detail", "erp_stock", "erp_stock_batch",
        "erp_inventory_ledger", "erp_material_borrow", "erp_vmi_consume",
        "erp_material_wh_param", "erp_stock_alert", "erp_serial_number", "erp_stocktake_diff",
    ]),
    "finance": ("finance.py", "财务域", [
        "erp_account_subject", "erp_voucher_main", "erp_voucher_detail", "erp_account_balance",
        "erp_expense_main", "erp_expense_detail", "erp_receivable_ledger", "erp_payable_ledger",
        "erp_invoice_main", "erp_invoice_detail", "erp_supplier_price", "erp_cost_allocation",
    ]),
    "quality_hr": ("quality_hr.py", "质量/人事域", [
        "erp_attendance_record", "erp_salary_record",
    ]),
}

# 列类型正则：捕获列名、基础类型、(精度,标度)、UNSIGNED、NOT NULL、DEFAULT
CELL_RE = re.compile(
    r"`?(\w+)`?\s+(BIGINT|INT|TINYINT|VARCHAR|DECIMAL|DATE|DATETIME|TEXT|JSON)"
    r"(?:\((\d+)(?:,\d+)?\))?"          # (n) 或 (p,s) —— 只取第一个数（VARCHAR 长度 / DECIMAL 精度）
    r"(?:\s+UNSIGNED)?"
    r"(.*)$",
    re.I,
)
PRECISION_RE = re.compile(r"\(([\d]+),([\d]+)\)")
CREATE_RE = re.compile(r"CREATE TABLE (\w+)\s*\((.*?)\n\)\s*ENGINE=", re.S)
UK_RE = re.compile(r"UNIQUE KEY\s+`?(\w+)`?\s*\(([^)]+)\)", re.I)
IDX_RE = re.compile(r"INDEX\s+`?(\w+)`?\s*\(([^)]+)\)", re.I)


@dataclass
class Column:
    name: str
    base_type: str          # BIGINT/INT/TINYINT/VARCHAR/DECIMAL/DATE/DATETIME
    arg1: str | None        # VARCHAR 长度 / DECIMAL 精度
    arg2: str | None        # DECIMAL 标度
    unsigned: bool
    nullable: bool
    has_default: bool
    default_raw: str | None
    comment: str

    @property
    def is_audit(self) -> bool:
        return self.name in AUDIT_COLS

    @property
    def is_scope(self) -> bool:
        return self.name in SCOPE_COLS


@dataclass
class Table:
    name: str
    columns: list[Column] = field(default_factory=list)
    uniques: list[tuple[str, list[str]]] = field(default_factory=list)
    indexes: list[tuple[str, list[str]]] = field(default_factory=list)
    table_comment: str = ""

    @property
    def class_name(self) -> str:
        return "".join(p.capitalize() for p in self.name.split("_"))

    @property
    def has_scope(self) -> bool:
        # 三维锚点齐全即继承 ScopeColumns；明细表无锚点（E-02）
        return SCOPE_COLS.issubset({c.name for c in self.columns})


def parse_ddl(src: str) -> list[Table]:
    tables: list[Table] = []
    for m in CREATE_RE.finditer(src):
        name, body = m.group(1), m.group(2)
        t = Table(name=name)
        # 表注释
        tail = src[m.end():m.end() + 200]
        cm = re.search(r"COMMENT='([^']*)'", tail)
        t.table_comment = cm.group(1) if cm else ""
        for line in body.splitlines():
            s = line.strip().rstrip(",")
            if not s or s.startswith("--"):
                continue
            if um := UK_RE.match(s):
                t.uniques.append((um.group(1), [c.strip().strip("`") for c in um.group(2).split(",")]))
                continue
            if im := IDX_RE.match(s):
                t.indexes.append((im.group(1), [c.strip().strip("`") for c in im.group(2).split(",")]))
                continue
            if cm2 := CELL_RE.match(s):
                cname, btype, a1, rest = cm2.group(1), cm2.group(2).upper(), cm2.group(3), cm2.group(4)
                pm = PRECISION_RE.search(s)
                arg1 = pm.group(1) if pm else a1
                arg2 = pm.group(2) if pm else None
                # 过滤掉 PRIMARY KEY 行由 mixin 的 id 承担；其余按列处理
                comment_m = re.search(r"COMMENT\s+'([^']*)'", rest)
                default_m = re.search(r"DEFAULT\s+('[^']*'|[\w.]+|\-?\d+)", rest, re.I)
                t.columns.append(Column(
                    name=cname.lower(),
                    base_type=btype,
                    arg1=arg1,
                    arg2=arg2,
                    unsigned=bool(re.search(r"\bUNSIGNED\b", rest, re.I)),
                    nullable="NOT NULL" not in rest.upper(),
                    has_default=default_m is not None,
                    default_raw=default_m.group(1) if default_m else None,
                    comment=comment_m.group(1) if comment_m else "",
                ))
        tables.append(t)
    return tables


def sql_type_to_py(c: Column) -> tuple[str, str]:
    """返回 (Python 注解, SQLAlchemy 列构造)。"""
    bt, a1, a2 = c.base_type, c.arg1, c.arg2
    if bt == "BIGINT":
        return "int", "BIGINT(unsigned=True)" if c.unsigned else "BIGINT"
    if bt == "INT":
        return "int", "INTEGER"
    if bt == "TINYINT":
        return "int", "TINYINT" + ("(unsigned=True)" if c.unsigned else "")
    if bt == "VARCHAR":
        return ("str" if not c.nullable else "str | None"), f"String({a1 or 32})"
    if bt == "DECIMAL":
        return "Decimal", f"DECIMAL({a1},{a2})" if a2 else "DECIMAL(18,4)"
    if bt == "DATE":
        return "date", "Date"
    if bt == "DATETIME":
        return "datetime", "DateTime"
    raise ValueError(f"未映射的类型: {c.name} {bt}")


def render_column(c: Column) -> str:
    py_ann, sa_type = sql_type_to_py(c)
    # 可空列注解用 | None；DECIMAL 用 Decimal | None
    if c.nullable and not py_ann.endswith("| None"):
        py_ann = f"{py_ann} | None"
    parts = [sa_type, f"nullable={c.nullable}"]
    if c.comment:
        # 注释用双引号包裹 —— 转义其中的双引号（与包裹符一致）
        safe = c.comment.replace('"', '\\"')
        parts.append(f'comment="{safe}"')
    # 默认值：DDL 的 DEFAULT 用 server_default 忠实还原（注意字符串要加引号）
    if c.has_default and c.default_raw is not None:
        raw = c.default_raw
        if raw.upper() == "NULL":
            pass  # DEFAULT NULL = 可空列默认行为，无需显式 server_default（显式写 NULL 会 NameError）
        elif raw.upper() == "CURRENT_TIMESTAMP":
            parts.append("server_default=func.now()")
        elif raw.startswith("'"):
            parts.append(f'server_default="{raw.strip(chr(39))}"')
        else:
            # 数值默认（1 / 30 / 0.0000 等）须以字符串传入，SQLAlchemy server_default 不接受 int/float
            parts.append(f'server_default="{raw}"')
    return f"    {c.name}: Mapped[{py_ann}] = mapped_column({', '.join(parts)})"


def render_table(t: Table) -> str:
    lines: list[str] = []
    bases = ["AuditColumns"]
    if t.has_scope:
        bases.append("ScopeColumns")
    bases.append("ErpBase")
    lines.append(f"class {t.class_name}({', '.join(bases)}):")
    lines.append(f'    """{t.name} — {t.table_comment}。"""')
    lines.append("")
    lines.append(f'    __tablename__ = "{t.name}"')
    args: list[str] = []
    for uk_name, cols in t.uniques:
        cols_repr = ", ".join(f'"{c}"' for c in cols)
        args.append(f"UniqueConstraint({cols_repr}, name=\"{uk_name}\")")
    for idx_name, cols in t.indexes:
        cols_repr = ", ".join(f'"{c}"' for c in cols)
        args.append(f"Index(\"{idx_name}\", {cols_repr})")
    if t.table_comment:
        args.append(f'{{"comment": "{t.table_comment}"}}')
    if args:
        lines.append("    __table_args__ = (")
        for a in args:
            lines.append(f"        {a},")
        lines.append("    )")
        lines.append("")
    for c in t.columns:
        if c.is_audit or c.is_scope:
            continue  # mixin 提供
        lines.append(render_column(c))
    return "\n".join(lines)


def render_module(fname: str, label: str, tables: list[Table]) -> str:
    need_decimal = any(c.base_type == "DECIMAL" for t in tables for c in t.columns)
    need_integer = any(c.base_type == "INT" for t in tables for c in t.columns)
    need_func = any(c.has_default and c.default_raw and c.default_raw.upper() == "CURRENT_TIMESTAMP"
                    for t in tables for c in t.columns)
    need_scope = any(t.has_scope for t in tables)
    header = [
        f'"""ERP 库 ORM 模型（T3 · {label}）：{len(tables)} 张 erp_* 表。',
        "",
        "由 backend/scripts/gen_erp_models.py 从 database/02_schema_erp.sql 自动生成，勿手工修改。",
        "列定义 / 索引 / 唯一约束逐字对齐 DDL；六通用字段走 AuditColumns mixin" +
        ("、三维锚点走 ScopeColumns mixin" if need_scope else "") + "。",
        "零物理外键；同步 Session + pymysql（R-30 受控变更）。",
        '"""',
        "",
        "from __future__ import annotations",
        "",
        "from datetime import date, datetime" + ("\nfrom decimal import Decimal" if need_decimal else ""),
        "",
        "from sqlalchemy import Date, DateTime, Index, Integer, String, UniqueConstraint" +
        (", func" if need_func else ""),
        "from sqlalchemy.dialects.mysql import BIGINT" +
        (", INTEGER" if need_integer else "") + ", TINYINT" +
        (", DECIMAL" if need_decimal else ""),
        "from sqlalchemy.orm import Mapped, mapped_column",
        "",
        "from app.dao.database import AuditColumns, " +
        ("ScopeColumns, " if need_scope else "") + "ErpBase",
        "",
        "",
    ]
    body = "\n\n\n".join(render_table(t) for t in tables)
    all_names = ", ".join(f'"{t.class_name}"' for t in tables)
    return "\n".join(header) + body + f"\n\n\n__all__ = [{all_names}]\n"


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    src = DDL_PATH.read_text(encoding="utf-8")
    tables = parse_ddl(src)
    print(f"解析 DDL: {len(tables)} 张表")

    # 校验：覆盖完整、无重复、53 张
    all_domain_tables = [n for _, _, names in DOMAIN_FILES.values() for n in names]
    if len(all_domain_tables) != len(set(all_domain_tables)):
        print("ERROR: 业务域分包表中存在重复")
        return 2
    ddl_names = {t.name for t in tables}
    if set(all_domain_tables) != ddl_names:
        print(f"ERROR: 分包表与 DDL 不一致 仅DDL={sorted(ddl_names - set(all_domain_tables))} "
              f"仅分包={sorted(set(all_domain_tables) - ddl_names)}")
        return 2

    table_by_name = {t.name: t for t in tables}
    for key, (fname, label, names) in DOMAIN_FILES.items():
        subset = [table_by_name[n] for n in names]
        content = render_module(fname, label, subset)
        scope_n = sum(1 for t in subset if t.has_scope)
        print(f"  {fname}: {len(subset)} 表 / {len(content.splitlines())} 行 / 含锚点 {scope_n} 表"
              f"{' [DRY-RUN 未写]' if dry_run else ''}")
        if not dry_run:
            (MODELS_DIR / fname).write_text(content, encoding="utf-8")

    if dry_run:
        print("[DRY-RUN] 解析与渲染成功，未写入文件")
    else:
        print(f"生成完成 → {MODELS_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
