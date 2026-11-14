from __future__ import annotations
import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

from tools.ai.client import AIClient, ProviderConfig, ProviderType
from tools.ai.providers.openrouter import OpenRouterProvider
from tools.ai.providers.gemini import GeminiProvider
from tools.ai.models import get_model_spec, MODEL_REGISTRY, ModelRole

logger = logging.getLogger("ai.config")

@dataclass(frozen=True)
class Settings:
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    gemini_api_key: Optional[str] = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com"
    app_domain: str = "https://ai-job-search.dev"
    ai_timeout_seconds: float = 60.0
    ai_max_retries: int = 3
    ai_rate_limit_rpm: int = 60
    ai_rate_limit_tpm: int = 100000
    log_level: str = "INFO"
    data_dir: Path = Path("./data")
    bun_path: str = "bun"
    lualatex_path: str = "lualatex"
    xelatex_path: str = "xelatex"
    # Model IDs - can be overridden via env vars; live API verification pending
    openrouter_model_id: str = "anthropic/claude-3.5-sonnet"
    gemini_model_id: str = "gemini-1.5-pro"

    @property
    def has_openrouter(self) -> bool: return bool(self.openrouter_api_key)
    @property
    def has_gemini(self) -> bool: return bool(self.gemini_api_key)

    def validate(self) -> None:
        if not self.has_openrouter and not self.has_gemini:
            raise ValueError(
                "At least one of OPENROUTER_API_KEY or GEMINI_API_KEY must be set. "
                "Copy .env.example to .env and configure."
            )

@lru_cache
def get_settings() -> Settings:
    from dotenv import load_dotenv
    load_dotenv()
    return Settings(
        openrouter_api_key=os.getenv("OPENROUTER_API_KEY"),
        openrouter_base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
        gemini_api_key=os.getenv("GEMINI_API_KEY"),
        gemini_base_url=os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com"),
        app_domain=os.getenv("APP_DOMAIN", "https://ai-job-search.dev"),
        ai_timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "60")),
        ai_max_retries=int(os.getenv("AI_MAX_RETRIES", "3")),
        ai_rate_limit_rpm=int(os.getenv("AI_RATE_LIMIT_RPM", "60")),
        ai_rate_limit_tpm=int(os.getenv("AI_RATE_LIMIT_TPM", "100000")),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        data_dir=Path(os.getenv("DATA_DIR", "./data")),
        bun_path=os.getenv("BUN_PATH", "bun"),
        lualatex_path=os.getenv("LUALATEX_PATH", "lualatex"),
        xelatex_path=os.getenv("XELATEX_PATH", "xelatex"),
        openrouter_model_id=os.getenv("OPENROUTER_MODEL_ID", "anthropic/claude-3.5-sonnet"),
        gemini_model_id=os.getenv("GEMINI_MODEL_ID", "gemini-1.5-pro"),
    )

def build_ai_client() -> AIClient:
    settings = get_settings()
    settings.validate()

    configs: Dict[ProviderType, ProviderConfig] = {}
    providers = {}

    if settings.has_openrouter:
        configs[ProviderType.OPENROUTER] = ProviderConfig(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
            rate_limit_rpm=settings.ai_rate_limit_rpm,
            rate_limit_tpm=settings.ai_rate_limit_tpm,
            auth_header_name="Authorization",
            auth_header_prefix="Bearer",
            app_domain=settings.app_domain,
        )
        providers[ProviderType.OPENROUTER] = OpenRouterProvider(configs[ProviderType.OPENROUTER])

    if settings.has_gemini:
        configs[ProviderType.GEMINI] = ProviderConfig(
            api_key=settings.gemini_api_key,
            base_url=settings.gemini_base_url,
            timeout_seconds=settings.ai_timeout_seconds,
            max_retries=settings.ai_max_retries,
            rate_limit_rpm=settings.ai_rate_limit_rpm,
            rate_limit_tpm=settings.ai_rate_limit_tpm,
            auth_header_name="x-goog-api-key",
            auth_header_prefix="",
            app_domain=settings.app_domain,
        )
        providers[ProviderType.GEMINI] = GeminiProvider(configs[ProviderType.GEMINI])

    client = AIClient(configs)
    for ptype, provider_impl in providers.items():
        client.register_provider(ptype, provider_impl)

    return client

def _normalize_model_id(model_id: str) -> str:
    model_id = re.sub(r'(-latest|-\d{4}-\d{2}-\d{2}|-preview|-\d+)$', '', model_id)
    return model_id.lower()

async def validate_ai_client(client: AIClient) -> Dict[str, any]:
    report = {
        "providers": {},
        "models": {},
        "warnings": [],
        "errors": []
    }

    for ptype in client.get_available_providers():
        provider = client._providers[ptype]
        healthy = await provider.health_check()
        report["providers"][ptype.value] = {"healthy": healthy}
        if not healthy:
            report["warnings"].append(f"Provider {ptype.value} health check failed")

    for role in ModelRole:
        role_config = MODEL_REGISTRY.get(role)
        if not role_config:
            report["warnings"].append(f"No configuration for role {role.value}")
            continue

        for provider_type in ProviderType:
            provider_config = role_config.get_config(provider_type)
            if not provider_config:
                continue

            provider_impl = client._providers.get(provider_type)
            if not provider_impl:
                report["errors"].append(f"Provider {provider_type.value} not registered but needed for {role.value}")
                continue

            available_models = await provider_impl.list_models()
            model_available = provider_config.model_id in available_models

            normalized_configured = _normalize_model_id(provider_config.model_id)
            normalized_available = [_normalize_model_id(m) for m in available_models]
            model_available = model_available or (normalized_configured in normalized_available)

            supports_structured = provider_config.supports_structured_output

            report["models"][f"{role.value}:{provider_type.value}"] = {
                "model_id": provider_config.model_id,
                "available": model_available,
                "supports_structured_output": supports_structured,
                "configured_structured": provider_config.supports_structured_output,
            }

            if not model_available:
                report["warnings"].append(
                    f"Model {provider_config.model_id} not found in {provider_type.value} available models "
                    f"(checked {len(available_models)} models)"
                )
            elif supports_structured and not provider_config.supports_structured_output:
                report["warnings"].append(
                    f"Model {provider_config.model_id} supports structured output but config has it disabled"
                )

    if report["errors"]:
        raise RuntimeError(f"AI client validation failed: {report['errors']}")

    logger.info("AI client validation complete: %d providers, %d models checked",
                len(report["providers"]), len(report["models"]))
    return report