from abc import ABC, abstractmethod
from typing import Dict, Any
from stealthops.llm.schemas import LLMContext, StructuredAction


class LLMProvider(ABC):
    """Abstract interface for LLM providers."""

    @abstractmethod
    async def generate_action(self, context: LLMContext) -> StructuredAction:
        """Generate structured action based on current context."""
        pass

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        """Test provider connectivity, auth, and response parsing."""
        pass
