"""ORM 模型包：按物理库分包，sys_* 继承 SysBase、erp_* 继承 ErpBase。

模型只声明业务列 + 索引 + 约束；六通用字段（AuditColumns）与三维锚点
（ScopeColumns）通过 mixin 复用，定义在 dao/database.py。

导入本包即向 SysBase.metadata 注册全部 22 张系统库表（09 §3.1 / 05 §3）。
按业务域拆模块，避免单文件承载全部表定义：
  system.py  4 表  用户/角色/权限点/登录会话
  rbac.py    6 表  关联表/岗位/工具注册/数据权限
  audit.py   1 表  全链路审计
  kb.py      4 表  文档/版本/切片/双索引水位
  write.py   4 表  申请单/审批/冲销/幂等键
  misc.py    3 表  反馈/敏感词/运行时配置
"""

from app.dao.models import audit, kb, misc, rbac, system, write  # noqa: F401

__all__ = ["system", "rbac", "audit", "kb", "write", "misc"]
