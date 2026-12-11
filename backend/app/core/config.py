"""应用配置单一真源（T5 框架第 1 份产出物）。

设计依据：09 §3.3 配置清单、.env.example、07 T2 裁决。
约束：
- 只在此处读环境变量；业务代码不得直接 os.getenv（DI 装配见 09 §3.2）。
- 所有键与 .env.example 一一对应，敏感项不落代码、不落日志。
- 【本次受控变更】MYSQL_*_DSN 采用 mysql+pymysql（用户 2026-12-08 裁决：
  本地 conda 无 aiomysql）。09 文档 R-30 约定 async engine，pymysql 为同步驱动，
  T3 起 ORM/Repository 需相应改为同步 engine 或另行安装异步驱动，届时走受控变更确认。
  本框架阶段不实例化任何 engine，故此变更暂不影响其余层。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

# 从 backend/ 上一级（仓库根）加载 .env；不存在时全部走默认值，不报错。
_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(_ROOT / ".env", override=False)


def _env(name: str, default: str = "") -> str:
    import os

    return os.getenv(name, default)


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} 必须是整数，实际值={raw!r}") from exc


def _env_bool(name: str, default: bool) -> bool:
    raw = _env(name).strip().lower()
    if raw == "":
        return default
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} 必须是布尔值，实际值={raw!r}")


class Settings(BaseModel):
    """只读配置集；字段默认值与 .env.example 保持一致。"""

    # 让 default_factory 产生的默认值也走 field_validator，
    # 否则缺 .env 时会静默接受含 CHANGE_ME 的 DSN（fail-open 缺陷）。
    model_config = ConfigDict(validate_default=True)

    # 应用运行
    app_env: str = Field(default_factory=lambda: _env("APP_ENV", "dev"))
    log_level: str = Field(default_factory=lambda: _env("LOG_LEVEL", "INFO"))
    trace_id_header: str = Field(default_factory=lambda: _env("TRACE_ID_HEADER", "X-Trace-Id"))

    # 数据库（两库物理分离；本次受控变更：DSN 用 pymysql）
    mysql_host: str = Field(default_factory=lambda: _env("MYSQL_HOST", "localhost"))
    mysql_port: int = Field(default_factory=lambda: _env_int("MYSQL_PORT", 3306))
    mysql_sys_db: str = Field(default_factory=lambda: _env("MYSQL_SYS_DB", "aierp_sys"))
    mysql_erp_db: str = Field(default_factory=lambda: _env("MYSQL_ERP_DB", "aierp_erp"))
    mysql_sys_dsn: str = Field(
        default_factory=lambda: _env(
            "MYSQL_SYS_DSN",
            "mysql+pymysql://root:CHANGE_ME@localhost:3306/aierp_sys",
        )
    )
    mysql_erp_dsn: str = Field(
        default_factory=lambda: _env(
            "MYSQL_ERP_DSN",
            "mysql+pymysql://root:CHANGE_ME@localhost:3306/aierp_erp",
        )
    )

    # 缓存 / 会话
    redis_url: str = Field(default_factory=lambda: _env("REDIS_URL", "redis://localhost:6379/0"))
    query_cache_ttl: int = Field(default_factory=lambda: _env_int("QUERY_CACHE_TTL", 3600))
    chunk_cache_ttl: int = Field(default_factory=lambda: _env_int("CHUNK_CACHE_TTL", 3600))
    chat_context_ttl: int = Field(default_factory=lambda: _env_int("CHAT_CONTEXT_TTL", 1800))

    # 向量库双索引
    milvus_uri: str = Field(default_factory=lambda: _env("MILVUS_URI", "http://localhost:19530"))
    active_index_slot: str = Field(default_factory=lambda: _env("ACTIVE_INDEX_SLOT", "A"))
    embedding_a_model: str = Field(
        default_factory=lambda: _env("EMBEDDING_A_MODEL", "text-embedding-3-small")
    )
    embedding_b_model: str = Field(default_factory=lambda: _env("EMBEDDING_B_MODEL", "bge-m3"))

    # LLM / Embedding（配置化，值不入文档/代码）
    llm_base_url: str = Field(default_factory=lambda: _env("LLM_BASE_URL", ""))
    llm_api_key: str = Field(default_factory=lambda: _env("LLM_API_KEY", ""))
    llm_model: str = Field(default_factory=lambda: _env("LLM_MODEL", ""))
    llm_temperature: float = Field(default_factory=lambda: float(_env("LLM_TEMPERATURE", "0.2")))
    llm_max_tokens: int = Field(default_factory=lambda: _env_int("LLM_MAX_TOKENS", 2048))
    llm_timeout: int = Field(default_factory=lambda: _env_int("LLM_TIMEOUT", 30))
    embedding_base_url: str = Field(default_factory=lambda: _env("EMBEDDING_BASE_URL", ""))
    embedding_api_key: str = Field(default_factory=lambda: _env("EMBEDDING_API_KEY", ""))
    embedding_timeout: int = Field(default_factory=lambda: _env_int("EMBEDDING_TIMEOUT", 10))

    # 鉴权
    jwt_secret: str = Field(default_factory=lambda: _env("JWT_SECRET", "CHANGE_ME"))
    jwt_algorithm: str = Field(default_factory=lambda: _env("JWT_ALGORITHM", "HS256"))
    token_ttl: int = Field(default_factory=lambda: _env_int("TOKEN_TTL", 28800))

    # 验证码
    captcha_ttl: int = Field(default_factory=lambda: _env_int("CAPTCHA_TTL", 300))

    # ERP 数据访问（C 方案双实现）
    erp_gateway: str = Field(default_factory=lambda: _env("ERP_GATEWAY", "db"))
    internal_erp_token: str = Field(default_factory=lambda: _env("INTERNAL_ERP_TOKEN", "CHANGE_ME"))

    # 异步任务
    celery_broker_url: str = Field(
        default_factory=lambda: _env("CELERY_BROKER_URL", "redis://localhost:6379/1")
    )

    # 审计导出文件目录（相对项目 backend 根；T-17 导出落盘位置）
    export_dir: str = Field(default_factory=lambda: _env("EXPORT_DIR", "exports"))

    # 写操作
    write_confirm_ttl: int = Field(default_factory=lambda: _env_int("WRITE_CONFIRM_TTL", 600))
    idempotency_key_ttl: int = Field(
        default_factory=lambda: _env_int("IDEMPOTENCY_KEY_TTL", 86400)
    )

    # 检索
    rrf_k: int = Field(default_factory=lambda: _env_int("RRF_K", 60))
    rerank_enabled: bool = Field(default_factory=lambda: _env_bool("RERANK_ENABLED", False))

    @field_validator("active_index_slot")
    @classmethod
    def _check_slot(cls, value: str) -> str:
        if value not in {"A", "B"}:
            raise ValueError(f"ACTIVE_INDEX_SLOT 只能是 A 或 B，实际值={value!r}")
        return value

    @field_validator("erp_gateway")
    @classmethod
    def _check_gateway(cls, value: str) -> str:
        if value not in {"db", "http"}:
            raise ValueError(f"ERP_GATEWAY 只能是 db 或 http，实际值={value!r}")
        return value

    @field_validator("mysql_sys_dsn", "mysql_erp_dsn")
    @classmethod
    def _check_dsn(cls, value: str) -> str:
        if not value.startswith("mysql+"):
            raise ValueError("MySQL DSN 必须以 mysql+<driver>:// 开头")
        if "CHANGE_ME" in value:
            raise ValueError("MySQL DSN 含占位口令 CHANGE_ME，请先在 .env 中配置真实值")
        return value


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """应用级单例。缺配置时抛 ValueError（fail-fast），不静默降级。"""
    return Settings()


# 框架阶段自检用：不触发真实连接，只验证配置可构造。
# 真实口令由 .env 提供；未提供时 get_settings() 会 fail-fast，符合预期。
