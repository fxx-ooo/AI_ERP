# 2026-12-08 工作记录

## [14:05] - [代码生成]: T5 契约层 protocols.py + errors.py

- **文件**: `backend/app/contracts/protocols.py`, `backend/app/contracts/errors.py`
- **决策**: 用户指定两份同批、顺序为先接口后错误码；DTO 依 09 §4.4 归属 dto.py，本轮用 TYPE_CHECKING 前向引用不提前落盘；错误码严格照 09 §11.1/11.2，码表单一真源。
- **验证**: py_compile 双通过；protocols 17/17 协议类、方法全 async、零实现体；errors 16 码 HTTP 零错配、9 类覆盖 15 码、负向用例全拒、7001 零内部细节泄漏；联合导入通过；__pycache__ 已被 git 忽略。
- **遗留**: dto.py 未落盘（类型检查待闭环）；dep_check.py 静态门禁未写；错误审计落库待全局异常中间件。

## [14:09] - [代码生成 + 阻塞点]: core/logging.py 完成；DTO 字段缺口待裁决

- **文件**: `backend/app/core/logging.py`
- **决策**: X-20 已裁决，零新增依赖；trace_id 用 contextvars 承载并在 finally 配对 reset；敏感键屏蔽含 scope_* 与 Bearer，限长 500 字。
- **验证**: 8 项自检全过（UUIDv4 / 并发隔离 / 递归脱敏 / 限长 / JSON 格式 / 幂等配置）；分层依赖扫描零违规。
- **阻塞**: protocols.py 引用 39 个 DTO，仅 16 个有权威字段来源，23 个在全部文档无字段定义。按「不擅自决定」停下，未编造字段；已向用户裁决字段来源策略与基类选型。

## [14:20] - [代码生成]: T5 框架收官 dto.py + dep_check.py

- **决策**: 用户裁决 DTO=「文档提取+空壳」、基类=「统一 pydantic」；ParamSchema 用 RootModel[dict] 承载 JSON Schema，10 个无字段类型留空壳标 TODO。
- **文件**: `backend/app/contracts/dto.py`(480行), `backend/scripts/dep_check.py`
- **验证**: 39 引用零缺失、19 类字段逐字对账一致、10 空壳；dep_check 注入 4 类违规 4/4 捕获零误报；五模块联合导入通过。
- **修复**: dto.py 漏定义 ParamSchema（补 RootModel）；dep_check 自定义路径 bug（relative_to 改用传入 app_root）。
- **阻塞**: T3 进建库前需确认——09 R-30 async 与 pymysql 同步冲突是否改文档、开发解释器是否装 pymysql、是否允许本地 Docker 建 aierp_* 空库。

## [14:45] - [配置变更 + 数据库迁移]: T3 前置全部完成

- **文件**: docs/04 v1.2, docs/09 v1.2, requirements.lock(+pymysql==1.2.4), database/02+06 受控修正
- **决策**: 用户裁决——同步修订文档、装驱动入 lock、运行时替换库名（脚本不动）、修脚本语法 bug 并重建。
- **验证**: pip_audit 0 漏洞；脚本修复逐表列集合对账一致；aierp_sys 22 表 / aierp_erp 53 表建成；原 ai_erp_* 未动；75 表逐列差异归零；U-07 九列落表正确。
- **发现**: database 02/06 的 U-07 8 张表 DDL 有系统性拼接 bug（双逗号 + scope 列在索引后，ERROR 1064），已受控修正。
- **下一步**: T3 ORM 模型（75 表分批），同步 Session + pymysql，DSN 指向 aierp_*。

## [14:52] - [代码生成]: dto.py 空壳补全（用户授权自定义）

- **文件**: `backend/app/contracts/dto.py`（480→603 行，+.bak 备份）
- **决策**: 用户授权「空壳先自定义、加注释、后续再改」。10 个空壳字段全部基于文档线索（08 JSON 示例 / 09 叙述 / 01_schema_system.sql DDL）推断，逐类注释标注依据，标 `[自定义]`；PromptBundle 严守 R-07 零权限字段。
- **验证**: 空壳归零；39 引用零缺失；19 权威类字段逐字未变；10 新类实例化+JSON 往返一致（含 Citation 前向引用）；权限字段零泄漏；五模块联合导入 OK；dep_check 退出码 0（扫 0 文件属正确——controllers/services 尚无代码）。
- **遗留**: 500 行「上限」查无出处（agent 上轮口误，非项目约束），不删字；T3 ORM 为重大节点，待起步方案确认。

## [14:35] - [代码生成]: T3 起步——ORM 地基 + 系统库核心 4 表

- **文件**: `backend/app/dao/database.py`(158行), `backend/app/dao/models/system.py`(139行), `backend/app/dao/models/__init__.py`
- **决策**: 双 DeclarativeBase(SysBase/ErpBase) 独立 metadata 实现 A1 物理分离；engine/sessionmaker 用 lru_cache 延迟初始化（import 零 fail-fast）；六字段+三锚点用 mixin；主键 MySQL BIGINT(unsigned=True) 对齐 DDL；同步 engine+pymysql（R-30 受控变更已落地）。
- **验证**: ORM↔DDL 逐列一致(23/13/13/17)；约束索引齐全、FK=0、双 Base 隔离；真实连库（口令容器注入未打印）ORM↔aierp_sys 逐列一致；compileall/联合导入/门禁全过。
- **踩坑**: 验证脚本误用 SQLite 测 MySQL 专用 pool_timeout（非代码 bug），改 MySQL DSN 重跑通过；make_engine 的 pool_* 限定 MySQL。
- **下一步**: 系统库剩余 18 表 / ERP 53 表分批 / Repository 基类(base.py)，待用户定方向。

## [14:34] - [代码生成]: T3 续做——系统库 18 表 + Repository 基类

- **文件**: `backend/app/dao/models/{rbac,audit,kb,write,misc,__init__}.py`（6 文件）、`backend/app/dao/repositories/{base,__init__}.py`（2 文件）
- **决策**: 22 表按业务域拆 6 模块（`system`4/`rbac`6/`audit`1/`kb`4/`write`4/`misc`3），`__init__` 统一导入注册；`BaseRepository` 泛型 + `PageSlice`(NamedTuple) 承接分页，DAO 不返回 pydantic Page 以免 ORM 实体穿透；L2/L3 只留钩子位（具体规则不编造），L3 未注入 masker 即抛错。
- **验证**: 22 表逐列/约束 0 差异、FK=0、双库隔离、真实连库逐列一致（原库未动）；基类用独立 SQLite 内存库跑 9 组 CRUD/白名单/L2/L3 行为测试全过；compileall + dep_check + 联合导入全过。
- **踩坑防护**: 测试模型必须用通用 SQLAlchemy 类型，不能复用 MySQL 方言 mixin（BIGINT unsigned / LONGTEXT 在 SQLite 编译不过）；验证数据与项目库物理隔离。
- **下一步**: ERP 53 表分批 / 具体 Repository 实现 / Controller-Service 骨架，待用户点选。

## [14:20] - [代码生成]: T3 收口——ERP 库 53 表 ORM 模型 + 生成器

- **文件**: `backend/scripts/gen_erp_models.py`(307行)、`backend/app/dao/models/{organization,purchase,sales,production,inventory,finance,quality_hr}.py`(7个/共1528行)、`models/__init__.py`(重写注册75表)
- **决策**: 工程化生成器从 DDL 唯一真源自动映射，可复现；53 表按 8 业务域分包（单文件≤333行）；六字段/三维锚点走 mixin；MySQL 方言类型；零 FK；数值 default 一律字符串化（SQLAlchemy server_default 拒 int）。
- **验证**: 纸面 53/53 表逐列+约束零差异；真实连库 aierp_erp53+aierp_sys22 逐列一致（原库未动）；compileall/dep_check/联合导入/证伪全过。
- **踩坑**: 生成器 4 bug（has_scope all→issubset、DEFAULT NULL NameError、注释转义方向、INTEGER 漏 import + 数值 default），均 dry-run/抽查/对账抓到并修复。
- **下一步**: 具体业务 Repository（用户/工具注册/写操作/幂等键）→ Controller/Service 骨架 + DI 容器让门禁上岗。
