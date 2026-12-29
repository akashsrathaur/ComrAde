"""Native persistent long-term memory for ComrAde."""

from __future__ import annotations

from comrade.memory.extractor import FactExtractor
from comrade.memory.service import (
    MemoryService,
    build_memory_service,
    publish_completed_exchange,
)
from comrade.memory.store import (
    Fact,
    FactStore,
    LocalFactStore,
    create_fact_store,
    load_configured_facts,
    TRUST_AUTO,
    TRUST_TRUSTED,
    TRUST_UNTRUSTED,
)

__all__ = [
    "Fact",
    "FactStore",
    "LocalFactStore",
    "FactExtractor",
    "MemoryService",
    "build_memory_service",
    "publish_completed_exchange",
    "create_fact_store",
    "load_configured_facts",
    "TRUST_AUTO",
    "TRUST_TRUSTED",
    "TRUST_UNTRUSTED",
]