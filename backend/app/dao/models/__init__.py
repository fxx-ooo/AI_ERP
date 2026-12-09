"""ORM 模型包：按物理库分包，sys_* 继承 SysBase、erp_* 继承 ErpBase。

模型只声明业务列 + 索引 + 约束；六通用字段（AuditColumns）与三维锚点
（ScopeColumns）通过 mixin 复用，定义在 dao/database.py。

导入本包即向 SysBase.metadata 注册 22 张系统库表、向 ErpBase.metadata 注册 53 张 ERP 表
（09 §3.1 / 05 §3 / 06 §5，合计 75 表）。按业务域拆模块，避免单文件承载全部表定义：

系统库（SysBase）：
  system.py  4 表  用户/角色/权限点/登录会话
  rbac.py    6 表  关联表/岗位/工具注册/数据权限
  audit.py   1 表  全链路审计
  kb.py      4 表  文档/版本/切片/双索引水位
  write.py   4 表  申请单/审批/冲销/幂等键
  misc.py    3 表  反馈/敏感词/运行时配置

ERP 库（ErpBase，由 gen_erp_models.py 从 02_schema_erp.sql 生成）：
  organization.py  13 表  组织/权限/主数据
  purchase.py       5 表  采购域
  sales.py          2 表  销售域
  production.py     8 表  生产域
  inventory.py     11 表  库存域
  finance.py       12 表  财务域
  quality_hr.py     2 表  质量/人事域
"""

from app.dao.models import (  # noqa: F401
    audit,
    finance,
    inventory,
    kb,
    misc,
    organization,
    production,
    purchase,
    quality_hr,
    rbac,
    sales,
    system,
    write,
)

__all__ = [
    "system", "rbac", "audit", "kb", "write", "misc",
    "organization", "purchase", "sales", "production",
    "inventory", "finance", "quality_hr",
]
