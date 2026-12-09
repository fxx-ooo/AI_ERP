"""Repository 基类（T3 · C 产出物）：统一审计字段、逻辑删、分页白名单与权限钩子。

依据：
- 09 §5.3 Repository 基类职责（R-30）：自动填四审计字段、默认过滤 is_deleted=0、
  逻辑删、统一分页、sort_by 白名单、100% 绑定参数、Session 由 Service 层 TxContext
  统一管理且 Repository 不自行 commit、两库两 engine 不做跨库单事务；
- 09 §5.4 / §6 L2 注入模板（三维取交集、NULL 维度不限制、scope 取不到 fail-closed）；
- 09 §6 L3 字段脱敏（脱敏器异常不得返回原始行）；
- 05 §2.3 六通用字段、05 §2.5 A1 三维锚点、A3 / X-14 / T-23 裁决。

边界（刻意不做，避免越权编造）：
- 基类不生成具体业务 SQL，不实现 l3_masking.py 的脱敏规则，只提供钩子位；
- 明细表不补锚点（E-02），需由 Gateway 通过 JOIN 主表继承过滤（A2）；
- X-14「三维全空 + 业务条件全空 → 返回空集」需业务条件信息，由 Gateway 结合
  has_any_scope() 与 filters 判定；DAO 不臆测业务条件；
- 审计写库（L5）属 Service/中间件，基类不写 sys_audit_log。

依赖方向：dao → contracts / core，绝不 import services / controllers（09 §3.1）。
"""

from __future__ import annotations

from typing import Any, Callable, ClassVar, Generic, NamedTuple, TypeVar

from sqlalchemy import and_, false, func, select, true
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.contracts.dto import DataScope, PageQuery, Principal
from app.contracts.errors import ErrorCode
from app.contracts.errors import ValidationError as ParamValidationError

ModelT = TypeVar("ModelT")

_SCOPE_ATTRS = ("scope_dept_code", "scope_wh_code", "scope_emp_code")


class PageSlice(NamedTuple):
    """DAO 层分页切片。字段与 08 §2.7 Page 一一对应，由 Service 组装 Page[VO]。

    DAO 不直接返回 pydantic Page[ModelT]：ORM 实体不应穿透到契约层，且
    pydantic 泛型无法承载未声明 arbitrary_types_allowed 的映射类。
    """

    items: list[Any]
    total: int
    page: int
    page_size: int
    has_more: bool


class BaseRepository(Generic[ModelT]):
    """所有 Repository 的统一范式（同步 Session + pymysql，R-30 v1.2）。

    子类必须声明 SORTABLE_COLUMNS（U-05：前端字符串不得直接拼 SQL）；
    未声明时任何 sort_by 均被拒绝，属于 fail-closed 而非宽松放行。
    """

    SORTABLE_COLUMNS: ClassVar[frozenset[str]] = frozenset()

    def __init__(
        self,
        session: Session,
        model: type[ModelT],
        principal: Principal | None = None,
        masker: Callable[[list[dict[str, Any]]], list[dict[str, Any]]] | None = None,
    ) -> None:
        """session 由 Service 层 TxContext 注入；本类从不创建/提交事务。

        principal 只用于取 username 填审计字段（09 §5.3），绝不进 Prompt/SSE（R-07）。
        masker 为 L3 脱敏器注入点；未注入时 mask_rows() 抛错，杜绝假脱敏。
        """
        self.session = session
        self.model = model
        self.principal = principal
        self._masker = masker

    # ------------------------------------------------------------------
    # 查询：默认过滤逻辑删 + 全绑定参数
    # ------------------------------------------------------------------

    def base_stmt(self, include_deleted: bool = False) -> Any:
        """基础 select；默认 `is_deleted = 0`（09 §5.3）。"""
        stmt = select(self.model)
        if not include_deleted and hasattr(self.model, "is_deleted"):
            stmt = stmt.where(self.model.is_deleted == 0)  # noqa: E711 — 绑定参数
        return stmt

    def get(self, entity_id: int, include_deleted: bool = False) -> ModelT | None:
        """按主键取单条；查无数据返回 None，由 Service 决定抛 3002。"""
        return self.session.get(self.model, entity_id) if include_deleted else self.session.scalars(
            self.base_stmt().where(self.model.id == entity_id)  # noqa: E711 — 绑定参数
        ).first()

    def paginate(
        self,
        filters: dict[str, Any] | None = None,
        query: PageQuery | None = None,
        *,
        extra_where: list[ColumnElement[bool]] | None = None,
        include_deleted: bool = False,
    ) -> PageSlice:
        """统一分页。where 全部为 SQLAlchemy 表达式（绑定参数），零字符串拼接。

        filters 的键必须是模型真实列；sort_by 必须落在子类 SORTABLE_COLUMNS 白名单。
        """
        q = query or PageQuery()
        stmt = self.base_stmt(include_deleted=include_deleted)

        columns = set(self.model.__table__.columns.keys())
        for key, value in (filters or {}).items():
            if key not in columns:
                raise ParamValidationError(
                    ErrorCode.PARAM_INVALID, details={"unknown_filter": key}
                )
            if value is None:  # 业务条件为空 = 不过滤（A3 同构）
                continue
            stmt = stmt.where(getattr(self.model, key) == value)

        for clause in extra_where or []:
            stmt = stmt.where(clause)

        total = self.session.scalar(
            select(func.count()).select_from(stmt.order_by(None).subquery())
        ) or 0

        if q.sort_by is not None:
            if q.sort_by not in self.SORTABLE_COLUMNS or q.sort_by not in columns:
                raise ParamValidationError(
                    ErrorCode.PARAM_INVALID, details={"sort_by_not_allowed": q.sort_by}
                )
            col = getattr(self.model, q.sort_by)
            order = (q.sort_order or "asc").lower()
            if order not in ("asc", "desc"):
                raise ParamValidationError(
                    ErrorCode.PARAM_INVALID, details={"sort_order": q.sort_order}
                )
            stmt = stmt.order_by(col.desc() if order == "desc" else col.asc())
        else:
            # 文档未定默认排序：主键升序保证分页结果稳定（不作业务排序口径）
            stmt = stmt.order_by(self.model.id.asc())

        rows = list(
            self.session.scalars(
                stmt.offset((q.page - 1) * q.page_size).limit(q.page_size)
            ).all()
        )
        return PageSlice(
            items=rows,
            total=total,
            page=q.page,
            page_size=q.page_size,
            has_more=q.page * q.page_size < total,
        )

    # ------------------------------------------------------------------
    # 写入：审计字段自动填；flush 但不 commit（09 §5.3 / §10.5）
    # ------------------------------------------------------------------

    def _actor(self, actor: str | None) -> str | None:
        """creator/auditor 取 Principal.username，绝不接受前端传值。"""
        return actor if actor is not None else (self.principal.username if self.principal else None)

    def insert(self, entity: ModelT, *, actor: str | None = None) -> ModelT:
        """created_at / updated_at 由 server_default + onupdate 自动填（避免双时钟）；
        creator / auditor 在此显式填。只 flush，commit 归 Service 的 TxContext。
        """
        who = self._actor(actor)
        if hasattr(entity, "creator"):
            entity.creator = who  # type: ignore[attr-defined]
        if hasattr(entity, "auditor"):
            entity.auditor = who  # type: ignore[attr-defined]
        self.session.add(entity)
        self.session.flush()
        return entity

    def update(self, entity: ModelT, *, actor: str | None = None) -> ModelT:
        who = self._actor(actor)
        if hasattr(entity, "auditor"):
            entity.auditor = who  # type: ignore[attr-defined]
        self.session.flush()  # updated_at 由 onupdate=func.now() 生成
        return entity

    def soft_delete(self, entity: ModelT, *, actor: str | None = None) -> ModelT:
        """逻辑删：置 is_deleted=1，不物理删除（05 §2.3）。"""
        entity.is_deleted = 1  # type: ignore[attr-defined]
        return self.update(entity, actor=actor)

    # ------------------------------------------------------------------
    # L2 / L3 钩子位（09 §5.4 / §6）
    # ------------------------------------------------------------------

    @staticmethod
    def has_any_scope(scope: DataScope | None) -> bool:
        """供 Gateway 判定 X-14：三维是否至少有一个限定值。"""
        if scope is None:
            return False
        return any(
            getattr(scope, attr) is not None or (scope.scope_values or {}).get(attr)
            for attr in _SCOPE_ATTRS
        )

    def scope_clause(self, scope: DataScope | None) -> ColumnElement[bool]:
        """L2 强制注入：三维取交集（T-23），NULL 维度不限制（A3）。

        - scope is None → 恒假（fail-closed 返回空集，09 §6 L2 + X-14）；
        - 模型不含三维锚点 → 抛错，提示由 Gateway JOIN 主表继承过滤（E-02/A2），
          绝不静默放行；
        - combine_rule != intersect → 抛错（union 为预留、未定案，不擅自实现）；
        - 同维度多值走 scope_values[attr] → IN（05 §3 scope_values 与三列互补）。
        """
        if scope is None:
            return false()
        if not all(hasattr(self.model, attr) for attr in _SCOPE_ATTRS):
            raise ValueError(
                f"{self.model.__name__} 无三维锚点；明细表须由 Gateway JOIN 主表继承过滤（A2）"
            )
        if scope.combine_rule != "intersect":
            raise ValueError("combine_rule 仅支持 intersect（union 预留未启用，T-23）")

        clauses: list[ColumnElement[bool]] = []
        for attr in _SCOPE_ATTRS:
            values = (scope.scope_values or {}).get(attr)
            col = getattr(self.model, attr)
            if values:
                clauses.append(col.in_(list(values)))
            elif (single := getattr(scope, attr)) is not None:
                clauses.append(col == single)  # 绑定参数
            # 维度为 NULL：不限制（A3），不追加条件
        return and_(*clauses) if clauses else true()

    def commit(self) -> None:
        """显式提交本仓储所属 Session（Service 层写操作末尾调用）。

        BaseRepository 默认不 commit（09 §5.3），事务边界归 Service；本方法提供给
        Service 在其 UnitOfWork 末端显式提交，避免“写了但没提交、Session 关闭即回滚”。
        写库场景下 caller 必须调用，否则数据不落库。
        """
        self.session.commit()

    def mask_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """L3 脱敏钩子。具体规则在 dao/l3_masking.py（待建）由 DI 注入 masker。

        未注入时抛错而非返回原始行——09 §6 要求脱敏器异常不得返回原始数据。
        """
        if self._masker is None:
            raise RuntimeError("L3 脱敏器未注入，禁止返回原始行（09 §6）")
        return self._masker(rows)


__all__ = ["BaseRepository", "PageSlice"]
