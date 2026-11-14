from __future__ import annotations
import abc
from typing import Optional, TypeVar, Union, List
from pydantic import BaseModel

from tools.ai.client import ModelSpec, ProviderType

T = TypeVar('T', bound=BaseModel)

class AIProvider(abc.ABC):
    @abc.abstractmethod
    async def complete(self,
                       messages: list[dict],
                       model: ModelSpec,
                       response_model: Optional[type[T]] = None,
                       **kwargs) -> Union[T, str]:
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