from __future__ import annotations
import httpx
import logging
import re
from typing import Optional, Union, List
from pydantic import BaseModel, ValidationError as PydanticValidationError

from tools.ai.providers.base import AIProvider
from tools.ai.client import ModelSpec, ProviderType, AIError, AuthenticationError, ValidationError, RateLimitError

logger = logging.getLogger("ai.providers.gemini")

class GeminiProvider(AIProvider):
    def __init__(self, config: ProviderConfig):
        self.config = config
        self._client = httpx.AsyncClient(
            base_url=f"{config.base_url}/v1beta",
            headers={
                "x-goog-api-key": config.api_key,
                "Content-Type": "application/json",
            },
            timeout=config.timeout_seconds
        )

    def _build_payload(self, messages: list[dict], model: ModelSpec,
                       response_model: Optional[type[BaseModel]] = None) -> dict:
        system_instruction = None
        contents = []

        for msg in messages:
            if msg["role"] == "system":
                system_instruction = msg["content"]
            elif msg["role"] == "user":
                contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
            elif msg["role"] == "assistant":
                contents.append({"role": "model", "parts": [{"text": msg["content"]}]})

        payload = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": model.max_tokens,
                "temperature": model.temperature,
            }
        }

        if system_instruction:
            payload["systemInstruction"] = {"parts": [{"text": system_instruction}]}

        if response_model:
            if model.supports_structured_output:
                payload["generationConfig"]["responseMimeType"] = "application/json"
                payload["generationConfig"]["responseSchema"] = response_model.model_json_schema()
            elif model.supports_json_mode:
                payload["generationConfig"]["responseMimeType"] = "application/json"

        return payload

    def _extract_text_from_candidate(self, candidate: dict) -> Optional[str]:
        content = candidate.get("content", {})
        parts = content.get("parts", [])
        texts = []
        for part in parts:
            if "text" in part:
                texts.append(part["text"])
            elif "functionCall" in part:
                continue
        return "".join(texts) if texts else None

    def _handle_finish_reason(self, candidate: dict) -> None:
        finish_reason = candidate.get("finishReason", "STOP")
        if finish_reason == "SAFETY":
            safety_ratings = candidate.get("safetyRatings", [])
            raise AIError(f"Response blocked by safety filter: {safety_ratings}",
                         ProviderType.GEMINI, retryable=False)
        elif finish_reason == "RECITATION":
            raise AIError("Response blocked due to recitation", ProviderType.GEMINI, retryable=False)
        elif finish_reason not in ("STOP", "MAX_TOKENS"):
            raise AIError(f"Unexpected finishReason: {finish_reason}", ProviderType.GEMINI, retryable=False)

    async def complete(self, messages: list[dict], model: ModelSpec,
                       response_model: Optional[type[BaseModel]] = None,
                       **kwargs) -> Union[BaseModel, str]:
        payload = self._build_payload(messages, model, response_model)
        url = f"/models/{model.model_id}:generateContent"

        try:
            resp = await self._client.post(url, json=payload)
            if resp.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.GEMINI, 401)
            elif resp.status_code == 429:
                retry_after = float(resp.headers.get("Retry-After", "1"))
                raise RateLimitError("Rate limited", ProviderType.GEMINI, retry_after)
            elif resp.status_code >= 400:
                raise AIError(f"Provider error: {resp.text}", ProviderType.GEMINI,
                            status_code=resp.status_code, retryable=resp.status_code >= 500)

            resp.raise_for_status()
            data = resp.json()

            candidates = data.get("candidates", [])
            if not candidates:
                prompt_feedback = data.get("promptFeedback", {})
                block_reason = prompt_feedback.get("blockReason")
                if block_reason:
                    raise AIError(f"Prompt blocked: {block_reason}", ProviderType.GEMINI, retryable=False)
                raise AIError("No candidates in response", ProviderType.GEMINI)

            content = None
            for candidate in candidates:
                self._handle_finish_reason(candidate)
                text = self._extract_text_from_candidate(candidate)
                if text is not None:
                    content = text
                    break

            if content is None:
                raise AIError("No text content in any candidate", ProviderType.GEMINI)

            # Parse and validate when response_model is provided and either:
            # - structured output is supported (schema sent to model), OR
            # - JSON mode is supported (responseMimeType=application/json set, model returns JSON)
            if response_model and (model.supports_structured_output or model.supports_json_mode):
                try:
                    return response_model.model_validate_json(content)
                except PydanticValidationError as e:
                    json_match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
                    if json_match:
                        try:
                            return response_model.model_validate_json(json_match.group(1))
                        except PydanticValidationError:
                            pass
                    raise ValidationError(f"Schema validation failed: {e}", ProviderType.GEMINI, e)
            return content

        except httpx.TimeoutException:
            raise AIError("Request timeout", ProviderType.GEMINI, retryable=True)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.GEMINI, 401)
            raise AIError(f"HTTP error: {e}", ProviderType.GEMINI,
                        status_code=e.response.status_code, retryable=e.response.status_code >= 500)

    async def count_tokens(self, text: str, model: ModelSpec) -> int:
        url = f"/models/{model.model_id}:countTokens"
        try:
            resp = await self._client.post(url, json={"contents": [{"parts": [{"text": text}]}]})
            resp.raise_for_status()
            return resp.json().get("totalTokens", len(text) // 4)
        except Exception:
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
                raise AuthenticationError("Invalid API key", ProviderType.GEMINI, 401)
            resp.raise_for_status()
            data = resp.json()
            models = data.get("models", [])
            return [m["name"].split("/")[-1] for m in models if "name" in m]
        except httpx.TimeoutException:
            raise AIError("Timeout listing models", ProviderType.GEMINI, retryable=True)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                raise AuthenticationError("Invalid API key", ProviderType.GEMINI, 401)
            raise AIError(f"Failed to list models: {e}", ProviderType.GEMINI,
                         status_code=e.response.status_code, retryable=e.response.status_code >= 500)
        except Exception as e:
            raise AIError(f"Unexpected error listing models: {e}", ProviderType.GEMINI, retryable=False)

    async def close(self) -> None:
        await self._client.aclose()


# Need to import ProviderConfig
from tools.ai.client import ProviderConfig