from __future__ import annotations
import httpx
import logging
from typing import Optional, Union, List
from pydantic import BaseModel, ValidationError as PydanticValidationError

from tools.ai.providers.base import AIProvider
from tools.ai.client import ModelSpec, ProviderType, AIError, AuthenticationError, ValidationError, RateLimitError

logger = logging.getLogger("ai.providers.openrouter")

class OpenRouterProvider(AIProvider):
    def __init__(self, config: ProviderConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            base_url=config.base_url,
            headers={
                "Authorization": f"{config.auth_header_prefix} {config.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": config.app_domain,
                "X-Title": "AI Job Search"
            },
            timeout=config.timeout_seconds
        )

    async def complete(self, messages: list[dict], model: ModelSpec,
                       response_model: Optional[type[BaseModel]] = None,
                       **kwargs) -> Union[BaseModel, str]:
        payload = {
            "model": model.model_id,
            "messages": messages,
            "max_tokens": model.max_tokens,
            "temperature": model.temperature,
        }

        if response_model and model.supports_structured_output:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": response_model.__name__,
                    "schema": response_model.model_json_schema(),
                    "strict": True
                }
            }
        elif response_model and model.supports_json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            resp = await self._client.post("/chat/completions", json=payload)
            if resp.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.OPENROUTER, 401)
            elif resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", "1"))
                raise RateLimitError("Rate limited", ProviderType.OPENROUTER, retry_after)
            elif resp.status_code >= 500:
                raise AIError(f"Provider error: {resp.text}", ProviderType.OPENROUTER,
                            status_code=resp.status_code, retryable=True)

            resp.raise_for_status()
            data = resp.json()

            choices = data.get("choices", [])
            if not choices:
                raise AIError("No choices in response", ProviderType.OPENROUTER)

            content = choices[0].get("message", {}).get("content", "")

            if response_model:
                try:
                    return response_model.model_validate_json(content)
                except PydanticValidationError as e:
                    raise ValidationError(f"Schema validation failed: {e}", ProviderType.OPENROUTER, e)
            return content

        except httpx.TimeoutException:
            raise AIError("Request timeout", ProviderType.OPENROUTER, retryable=True)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.OPENROUTER, 401)
            # Treat 402 (payment required/insufficient credits) as retryable to trigger fallback
            retryable = e.response.status_code >= 500 or e.response.status_code == 402
            raise AIError(f"HTTP error: {e}", ProviderType.OPENROUTER,
                        status_code=e.response.status_code, retryable=retryable)

    async def count_tokens(self, text: str, model: ModelSpec) -> int:
        return len(text) // 4

    async def health_check(self) -> bool:
        try:
            resp = await self._client.get("/models", timeout=5.0)
            return resp.status_code == 200
        except Exception:
            return False

    async def list_models(self) -> List[str]:
        try:
            resp = await self._client.get("/models", timeout=10.0)
            if resp.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.OPENROUTER, 401)
            resp.raise_for_status()
            data = resp.json()
            models = data.get("data", [])
            return [m["id"] for m in models if "id" in m]
        except AuthenticationError:
            raise
        except httpx.TimeoutException:
            raise AIError("Timeout listing models", ProviderType.OPENROUTER, retryable=True)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.OPENROUTER, 401)
            raise AIError(f"Failed to list models: {e}", ProviderType.OPENROUTER,
                         status_code=e.response.status_code, retryable=e.response.status_code >= 500)
        except Exception as e:
            raise AIError(f"Unexpected error listing models: {e}", ProviderType.OPENROUTER, retryable=False)

    async def close(self) -> None:
        await self._client.aclose()


# Need to import ProviderConfig
from tools.ai.client import ProviderConfig