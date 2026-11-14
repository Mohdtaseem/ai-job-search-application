from __future__ import annotations
import abc
import asyncio
import logging
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Generic, List, Optional, TypeVar, Union
from pydantic import BaseModel, ValidationError as PydanticValidationError

T = TypeVar('T', bound=BaseModel)

class ProviderType(Enum):
    OPENROUTER = "openrouter"
    GEMINI = "gemini"

class ModelRole(Enum):
    PROFILE_GENERATION = "profile_generation"
    JOB_ANALYSIS = "job_analysis"
    JOB_RANKING = "job_ranking"
    JOB_RELEVANCE = "job_relevance"
    CV_GENERATION = "cv_generation"
    COVER_LETTER = "cover_letter"
    INTERVIEW_PREP = "interview_prep"

@dataclass(frozen=True)
class ModelSpec:
    provider: ProviderType
    model_id: str
    max_tokens: int
    temperature: float
    supports_json_mode: bool
    supports_structured_output: bool
    cost_per_1k_input: float
    cost_per_1k_output: float

@dataclass(frozen=True)
class ProviderConfig:
    api_key: str
    base_url: str
    timeout_seconds: float = 60.0
    max_retries: int = 3
    rate_limit_rpm: int = 60
    rate_limit_tpm: int = 100000
    auth_header_name: str = "Authorization"
    auth_header_prefix: str = "Bearer"
    app_domain: str = "https://ai-job-search.dev"

class AIError(Exception):
    def __init__(self, message: str, provider: ProviderType,
                 status_code: Optional[int] = None,
                 retry_after: Optional[float] = None,
                 retryable: bool = False,
                 original_error: Optional[Exception] = None):
        self.message = message
        self.provider = provider
        self.status_code = status_code
        self.retry_after = retry_after
        self.retryable = retryable
        self.original_error = original_error
        super().__init__(f"[{provider.value}] {message}")

class RateLimitError(AIError):
    def __init__(self, message: str, provider: ProviderType, retry_after: float, status_code: int = 429):
        super().__init__(message, provider, status_code=status_code, retry_after=retry_after, retryable=True)

class TimeoutError(AIError):
    def __init__(self, message: str, provider: ProviderType):
        super().__init__(message, provider, retryable=True)

class ValidationError(AIError):
    def __init__(self, message: str, provider: ProviderType, original_error: Optional[Exception] = None):
        super().__init__(message, provider, retryable=False, original_error=original_error)

class AuthenticationError(AIError):
    def __init__(self, message: str, provider: ProviderType, status_code: int = 401):
        super().__init__(message, provider, status_code=status_code, retryable=False)

class ProviderUnavailableError(AIError):
    def __init__(self, message: str, provider: ProviderType, last_error: Optional[AIError] = None):
        super().__init__(message, provider, retryable=False)
        self.last_error = last_error

class AIProvider(abc.ABC):
    @abc.abstractmethod
    async def complete(self, messages: list[dict], model: ModelSpec,
                       response_model: Optional[type[T]] = None, **kwargs) -> Union[T, str]:
        pass

    @abc.abstractmethod
    async def count_tokens(self, text: str, model: ModelSpec) -> int:
        pass

    @abc.abstractmethod
    async def health_check(self) -> bool:
        pass

    @abc.abstractmethod
    async def close(self) -> None:
        pass

    @abc.abstractmethod
    async def list_models(self) -> List[str]:
        pass

class TokenBucket:
    def __init__(self, rpm: int, tpm: int):
        self.rpm = rpm
        self.tpm = tpm
        self._request_tokens = float(rpm)
        self._token_tokens = float(tpm)
        self._last_refill = time.monotonic()
        self._lock = asyncio.Lock()

    async def acquire(self, estimated_tokens: int = 1000) -> None:
        async with self._lock:
            now = time.monotonic()
            elapsed = now - self._last_refill
            self._request_tokens = min(self.rpm, self._request_tokens + elapsed * (self.rpm / 60))
            self._token_tokens = min(self.tpm, self._token_tokens + elapsed * (self.tpm / 60))
            self._last_refill = now
            if self._request_tokens >= 1 and self._token_tokens >= estimated_tokens:
                self._request_tokens -= 1
                self._token_tokens -= estimated_tokens
                return
            wait_time = max((1 - self._request_tokens) / (self.rpm / 60),
                           (estimated_tokens - self._token_tokens) / (self.tpm / 60))
            await asyncio.sleep(wait_time)
            await self.acquire(estimated_tokens)

class CircuitBreaker:
    def __init__(self, failure_threshold: int = 5, recovery_timeout: float = 60.0):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.failures = 0
        self.last_failure = 0.0
        self.state = "closed"

    def can_execute(self) -> bool:
        if self.state == "open":
            if time.monotonic() - self.last_failure > self.recovery_timeout:
                self.state = "half-open"
                return True
            return False
        return True

    def record_success(self) -> None:
        self.failures = 0
        self.state = "closed"

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure = time.monotonic()
        if self.failures >= self.failure_threshold:
            self.state = "open"

class AIClient:
    def __init__(self, configs: Dict[ProviderType, ProviderConfig]):
        self._configs = configs
        self._providers: Dict[ProviderType, AIProvider] = {}
        self._rate_limiters: Dict[ProviderType, TokenBucket] = {}
        self._circuit_breakers: Dict[ProviderType, CircuitBreaker] = {}
        self._logger = logging.getLogger("ai.client")
        self._closed = False

    def register_provider(self, provider: ProviderType, impl: AIProvider) -> None:
        if self._closed:
            raise RuntimeError("Cannot register provider after client closed")
        self._providers[provider] = impl
        cfg = self._configs[provider]
        self._rate_limiters[provider] = TokenBucket(cfg.rate_limit_rpm, cfg.rate_limit_tpm)
        self._circuit_breakers[provider] = CircuitBreaker()

    async def __aenter__(self) -> "AIClient":
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    async def close(self) -> None:
        if self._closed:
            return
        for provider in self._providers.values():
            try:
                await provider.close()
            except Exception as e:
                self._logger.warning("Error closing provider: %s", e)
        self._closed = True

    def get_available_providers(self) -> List[ProviderType]:
        return [p for p in self._providers.keys() if self._circuit_breakers[p].can_execute()]

    def _resolve_provider_order(self, primary: Optional[ProviderType],
                                 role: ModelRole) -> List[ProviderType]:
        from tools.ai.models import get_model_spec

        configured = list(self._providers.keys())
        if primary and primary in configured:
            return [primary] + [p for p in configured if p != primary]

        for p in configured:
            if get_model_spec(role, p) is not None:
                return [p] + [x for x in configured if x != p]
        return configured

    async def complete_with_fallback(self, role: ModelRole, messages: list[dict],
                                      response_model: Optional[type[T]] = None,
                                      primary: Optional[ProviderType] = None) -> Union[T, str]:
        from tools.ai.models import get_model_spec

        providers = self._resolve_provider_order(primary, role)
        available = [p for p in providers if p in self._providers and self._circuit_breakers[p].can_execute()]

        if not available:
            raise ProviderUnavailableError(f"No available providers for role {role.value}",
                                           ProviderType.OPENROUTER)

        last_error: Optional[AIError] = None
        for provider in available:
            model_spec = get_model_spec(role, provider)
            if not model_spec:
                self._logger.warning("No model spec for role %s on provider %s", role.value, provider.value)
                continue

            if not self._circuit_breakers[provider].can_execute():
                self._logger.warning("Circuit breaker open for %s", provider.value)
                continue

            try:
                await self._rate_limiters[provider].acquire()
                result = await self._execute_with_retry(provider, model_spec, messages, response_model)
                self._circuit_breakers[provider].record_success()
                return result

            except AuthenticationError as e:
                last_error = e
                self._circuit_breakers[provider].record_failure()
                continue

            except ValidationError as e:
                raise

            except RateLimitError as e:
                self._circuit_breakers[provider].record_failure()
                last_error = e
                await asyncio.sleep(min(e.retry_after, 30.0))
                continue

            except AIError as e:
                # Fallback on rate limits, payment required, and retryable errors
                if getattr(e, 'retryable', False) or getattr(e, 'status_code', None) == 402:
                    self._circuit_breakers[provider].record_failure()
                    last_error = e
                    continue
                else:
                    raise

        raise ProviderUnavailableError(f"All providers exhausted for {role.value}: {last_error}",
                                       available[0], last_error)

    async def _execute_with_retry(self, provider: ProviderType, model: ModelSpec,
                                   messages: list[dict], response_model: Optional[type[T]]) -> Union[T, str]:
        cfg = self._configs[provider]
        impl = self._providers[provider]

        # max_retries=0 means exactly one attempt (no retries).
        # Positive values mean total attempts = max_retries (preserves existing semantics).
        total_attempts = max(1, cfg.max_retries)
        for attempt in range(total_attempts):
            try:
                return await asyncio.wait_for(
                    impl.complete(messages, model, response_model),
                    timeout=cfg.timeout_seconds
                )
            except asyncio.TimeoutError:
                if attempt == total_attempts - 1:
                    raise TimeoutError(f"Timeout after {total_attempts} attempts", provider)
                await asyncio.sleep(2 ** attempt)
            except RateLimitError:
                # Rate limits should trigger fallback immediately, not retry within provider
                raise
            except AIError as e:
                if not e.retryable or attempt == total_attempts - 1:
                    raise
                wait = min(e.retry_after or (2 ** attempt), 30.0)
                await asyncio.sleep(wait)

    async def check_structured_output_support(self, role: ModelRole, provider: ProviderType) -> bool:
        from tools.ai.models import get_model_spec
        spec = get_model_spec(role, provider)
        if not spec:
            return False
        return spec.supports_structured_output

    async def health_check_all(self) -> Dict[ProviderType, bool]:
        results = {}
        for ptype, provider in self._providers.items():
            try:
                results[ptype] = await provider.health_check()
            except Exception:
                results[ptype] = False
        return results