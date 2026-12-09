"""LLM 客户端（T7 · R-34 配置化 + X-06，ILLMClient 实现）。

OpenAI 协议兼容；模型/温度/max_tokens/URL/Key 全走 config，不写死（X-06）。
超时 U-17：30s；失败抛 DataSourceError，由上层降级，不编造回答。
本模块不接收 Principal/DataScope（R-07）——PromptBundle 已由上层剥离权限字段。
"""
from __future__ import annotations

from openai import OpenAI

from app.contracts.dto import LLMResult, PromptBundle
from app.contracts.errors import DataSourceError, ErrorCode
from app.core.config import get_settings


class LLMClient:
    def __init__(self) -> None:
        s = get_settings()
        self._client = OpenAI(
            base_url=s.llm_base_url or None,
            api_key=s.llm_api_key or "EMPTY",
            timeout=s.llm_timeout,
        )
        self._model = s.llm_model
        self._temperature = s.llm_temperature
        self._max_tokens = s.llm_max_tokens

    def complete(self, prompt: PromptBundle, timeout_ms: int = 0) -> LLMResult:
        import time
        started = time.monotonic()
        try:
            resp = self._client.chat.completions.create(
                model=prompt.model or self._model,
                temperature=prompt.temperature if prompt.temperature is not None else self._temperature,
                max_tokens=prompt.max_tokens or self._max_tokens,
                messages=[
                    {"role": "system", "content": prompt.system_prompt},
                    {"role": "user", "content": prompt.user_prompt},
                ],
                timeout=(timeout_ms or get_settings().llm_timeout * 1000) / 1000,
            )
            choice = resp.choices[0]
            usage = {
                "prompt_tokens": getattr(resp.usage, "prompt_tokens", 0) if resp.usage else 0,
                "completion_tokens": getattr(resp.usage, "completion_tokens", 0) if resp.usage else 0,
            }
            return LLMResult(
                content=choice.message.content or "",
                model=resp.model, usage=usage,
                finish_reason=choice.finish_reason,
                response_ms=int((time.monotonic() - started) * 1000),
            )
        except Exception as exc:
            raise DataSourceError(
                ErrorCode.ERP_SOURCE_UNAVAILABLE,
                details={"client": "llm", "err": str(exc)},
            ) from exc


class NoOpLLMClient:
    """离线契约测试占位：返回可预测文本，不访问外网。生产由 container 换真实现。"""

    def complete(self, prompt: PromptBundle, timeout_ms: int = 0) -> LLMResult:
        return LLMResult(content="", model="noop", usage={}, finish_reason="stop", response_ms=0)


__all__ = ["LLMClient", "NoOpLLMClient"]
