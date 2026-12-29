"""Fact extraction from conversations using an LLM."""

from __future__ import annotations

import json
import logging
from typing import Any, List, Optional

from comrade.core.types import Message, Role

logger = logging.getLogger(__name__)

EXTRACTION_PROMPT = """You are a memory extraction system. Your job is to extract durable, useful facts from a conversation between a user and an assistant.

Extract facts that are:
- Durable: Likely to remain true for weeks/months (preferences, personal info, habits, goals)
- Specific: Concrete and actionable, not vague
- User-centric: About the user, not the assistant
- Non-redundant: Don't repeat facts already known

Do NOT extract:
- Transient state (current mood, temporary context)
- Generic knowledge (facts about the world)
- Assistant's actions or responses
- Speculation or uncertainty

Output format: JSON array of fact strings. Each fact should be a complete, standalone sentence.
Example: ["User prefers dark mode in all applications.", "User works as a cybersecurity researcher at Bennett University.", "User's sister is named Akanksha."]

If no durable facts are found, return an empty array: []"""


class FactExtractor:
    """Extracts durable facts from conversation exchanges using an LLM."""

    def __init__(self, engine: Any, model: str = ""):
        self._engine = engine
        self._model = model

    def extract(self, user_text: str, assistant_text: str) -> List[str]:
        """Extract facts from a user-assistant exchange."""
        if not user_text or not user_text.strip():
            return []

        prompt = (
            f"{EXTRACTION_PROMPT}\n\n"
            f"User: {user_text}\n"
            f"Assistant: {assistant_text}\n\n"
            f"Facts:"
        )

        messages = [
            Message(role=Role.SYSTEM, content=EXTRACTION_PROMPT),
            Message(role=Role.USER, content=f"User: {user_text}\nAssistant: {assistant_text}\n\nFacts:"),
        ]

        try:
            result = self._engine.generate(
                messages,
                model=self._model,
                temperature=0.1,
                max_tokens=512,
            )
            content = result.get("content", "") if isinstance(result, dict) else str(result)
            content = content.strip()

            # Try to parse JSON array
            try:
                facts = json.loads(content)
                if isinstance(facts, list):
                    return [str(f).strip() for f in facts if str(f).strip()]
            except json.JSONDecodeError:
                # Fallback: try to extract from code block or plain text
                import re
                json_match = re.search(r'\[.*\]', content, re.DOTALL)
                if json_match:
                    try:
                        facts = json.loads(json_match.group())
                        if isinstance(facts, list):
                            return [str(f).strip() for f in facts if str(f).strip()]
                    except json.JSONDecodeError:
                        pass

            logger.debug(f"Fact extraction returned non-JSON: {content[:200]}")
            return []

        except Exception as e:
            logger.debug(f"Fact extraction failed: {e}", exc_info=True)
            return []


__all__ = ["FactExtractor", "EXTRACTION_PROMPT"]