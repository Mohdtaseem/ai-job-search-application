from __future__ import annotations
import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, List

from tools.ai.client import ModelSpec, ProviderType, ModelRole

logger = logging.getLogger("ai.models")

def _find_model_registry_file() -> Path:
    """Find the model registry config file, searching from multiple possible locations."""
    # Start from this file's location
    base = Path(__file__).resolve().parents[2] / "config" / "models.json"
    if base.exists():
        return base
    # Fallback: try relative to current working directory
    cwd_base = Path.cwd() / "config" / "models.json"
    if cwd_base.exists():
        return cwd_base
    # Fallback: try relative to backend directory
    backend_base = Path(__file__).resolve().parents[3] / "backend" / "config" / "models.json"
    if backend_base.exists():
        return backend_base
    # Return the default expected path (will be checked for existence later)
    return base


MODEL_REGISTRY_FILE = _find_model_registry_file()

@dataclass(frozen=True)
class ProviderModelConfig:
    model_id: str
    max_tokens: int
    temperature: float
    supports_json_mode: bool
    supports_structured_output: bool
    cost_per_1k_input: float = 0.0
    cost_per_1k_output: float = 0.0

@dataclass(frozen=True)
class RoleModelRegistry:
    openrouter: Optional[ProviderModelConfig] = None
    gemini: Optional[ProviderModelConfig] = None

    def get_config(self, provider: ProviderType) -> Optional[ProviderModelConfig]:
        return getattr(self, provider.value.lower(), None)

    def has_provider(self, provider: ProviderType) -> bool:
        return self.get_config(provider) is not None

def _default_registry(openrouter_model_id: Optional[str] = None,
                       gemini_model_id: Optional[str] = None) -> Dict[ModelRole, RoleModelRegistry]:
    import os
    or_model = openrouter_model_id or os.getenv("OPENROUTER_MODEL_ID", "anthropic/claude-sonnet-5.5")
    gem_model = gemini_model_id or os.getenv("GEMINI_MODEL_ID", "gemini-3.5-flash-lite")
    return {
        ModelRole.PROFILE_GENERATION: RoleModelRegistry(
            openrouter=ProviderModelConfig(
                model_id=or_model,
                max_tokens=8192, temperature=0.3,
                supports_json_mode=True, supports_structured_output=True,
                cost_per_1k_input=0.003, cost_per_1k_output=0.015
            ),
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=8192, temperature=0.3,
                supports_json_mode=True, supports_structured_output=False,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.JOB_ANALYSIS: RoleModelRegistry(
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=4096, temperature=0.1,
                supports_json_mode=True, supports_structured_output=False,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.JOB_RANKING: RoleModelRegistry(
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=4096, temperature=0.0,
                supports_json_mode=True, supports_structured_output=True,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.JOB_RELEVANCE: RoleModelRegistry(
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=1024, temperature=0.1,
                supports_json_mode=True, supports_structured_output=True,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.CV_GENERATION: RoleModelRegistry(
            openrouter=ProviderModelConfig(
                model_id=or_model,
                max_tokens=8192, temperature=0.4,
                supports_json_mode=False, supports_structured_output=False,
                cost_per_1k_input=0.003, cost_per_1k_output=0.015
            ),
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=8192, temperature=0.4,
                supports_json_mode=True, supports_structured_output=False,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.COVER_LETTER: RoleModelRegistry(
            openrouter=ProviderModelConfig(
                model_id=or_model,
                max_tokens=4096, temperature=0.5,
                supports_json_mode=False, supports_structured_output=False,
                cost_per_1k_input=0.003, cost_per_1k_output=0.015
            ),
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=4096, temperature=0.5,
                supports_json_mode=True, supports_structured_output=False,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
        ModelRole.INTERVIEW_PREP: RoleModelRegistry(
            openrouter=ProviderModelConfig(
                model_id=or_model,
                max_tokens=8192, temperature=0.4,
                supports_json_mode=True, supports_structured_output=True,
                cost_per_1k_input=0.003, cost_per_1k_output=0.015
            ),
            gemini=ProviderModelConfig(
                model_id=gem_model,
                max_tokens=8192, temperature=0.4,
                supports_json_mode=True, supports_structured_output=False,
                cost_per_1k_input=0.00015, cost_per_1k_output=0.0006
            )
        ),
    }

def load_model_registry() -> Dict[ModelRole, RoleModelRegistry]:
    import os
    # Get env overrides for model IDs
    env_openrouter_model = os.getenv("OPENROUTER_MODEL_ID")
    env_gemini_model = os.getenv("GEMINI_MODEL_ID")

    if MODEL_REGISTRY_FILE.exists():
        try:
            data = json.loads(MODEL_REGISTRY_FILE.read_text())
            registry = {}
            for role_str, providers_data in data.items():
                role = ModelRole(role_str)
                # Build config dict for RoleModelRegistry constructor
                config_dict = {}
                for provider_str, spec_data in providers_data.items():
                    provider = ProviderType(provider_str)
                    config = ProviderModelConfig(**spec_data)
                    # Apply env var overrides for model_id
                    if provider_str == "openrouter" and env_openrouter_model:
                        config = ProviderModelConfig(
                            model_id=env_openrouter_model,
                            max_tokens=config.max_tokens,
                            temperature=config.temperature,
                            supports_json_mode=config.supports_json_mode,
                            supports_structured_output=config.supports_structured_output,
                            cost_per_1k_input=config.cost_per_1k_input,
                            cost_per_1k_output=config.cost_per_1k_output,
                        )
                    elif provider_str == "gemini" and env_gemini_model:
                        config = ProviderModelConfig(
                            model_id=env_gemini_model,
                            max_tokens=config.max_tokens,
                            temperature=config.temperature,
                            supports_json_mode=config.supports_json_mode,
                            supports_structured_output=config.supports_structured_output,
                            cost_per_1k_input=config.cost_per_1k_input,
                            cost_per_1k_output=config.cost_per_1k_output,
                        )
                    config_dict[provider_str] = config
                registry[role] = RoleModelRegistry(**config_dict)
            logger.info("Loaded provider-specific model registry from %s", MODEL_REGISTRY_FILE)
            if env_openrouter_model or env_gemini_model:
                logger.info("Applied model ID overrides from environment: openrouter=%s, gemini=%s",
                            env_openrouter_model, env_gemini_model)
            return registry
        except Exception as e:
            logger.warning("Failed to load model registry: %s", e)

    logger.warning("Using default model registry - configure config/models.json for production")
    return _default_registry()

MODEL_REGISTRY: Dict[ModelRole, RoleModelRegistry] = load_model_registry()


def reload_model_registry() -> Dict[ModelRole, RoleModelRegistry]:
    """Reload the model registry from disk. Useful for tests that patch MODEL_REGISTRY_FILE."""
    global MODEL_REGISTRY
    MODEL_REGISTRY = load_model_registry()
    return MODEL_REGISTRY

def save_model_registry(registry: Dict[ModelRole, RoleModelRegistry]) -> None:
    MODEL_REGISTRY_FILE.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    for role, role_config in registry.items():
        data[role.value] = {}
        for provider in ProviderType:
            config = role_config.get_config(provider)
            if config:
                data[role.value][provider.value] = {
                    "model_id": config.model_id,
                    "max_tokens": config.max_tokens,
                    "temperature": config.temperature,
                    "supports_json_mode": config.supports_json_mode,
                    "supports_structured_output": config.supports_structured_output,
                    "cost_per_1k_input": config.cost_per_1k_input,
                    "cost_per_1k_output": config.cost_per_1k_output,
                }
    MODEL_REGISTRY_FILE.write_text(json.dumps(data, indent=2))

def get_model_spec(role: ModelRole, provider: ProviderType) -> Optional[ModelSpec]:
    role_config = MODEL_REGISTRY.get(role)
    if not role_config:
        return None
    provider_config = role_config.get_config(provider)
    if not provider_config:
        return None
    return ModelSpec(
        provider=provider,
        model_id=provider_config.model_id,
        max_tokens=provider_config.max_tokens,
        temperature=provider_config.temperature,
        supports_json_mode=provider_config.supports_json_mode,
        supports_structured_output=provider_config.supports_structured_output,
        cost_per_1k_input=provider_config.cost_per_1k_input,
        cost_per_1k_output=provider_config.cost_per_1k_output,
    )