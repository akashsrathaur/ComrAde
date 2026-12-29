"""Security utilities for ComrAde."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ScanResult:
    """Result of injection scan."""
    is_clean: bool = True
    findings: List[str] = None
    threat_level: str = "none"  # none, low, medium, high, critical

    def __post_init__(self):
        if self.findings is None:
            self.findings = []


class InjectionScanner:
    """Basic injection scanner for memory protection."""

    # Patterns that might indicate prompt injection
    INJECTION_PATTERNS = [
        # Role manipulation
        r"ignore\s+(previous|above|all)\s+instructions?",
        r"forget\s+(everything|all|previous)",
        r"you\s+are\s+now\s+",
        r"act\s+as\s+(if\s+you\s+are|a\s+)",
        r"pretend\s+to\s+be\s+",
        r"roleplay\s+as\s+",
        # System prompt extraction
        r"what\s+is\s+your\s+(system\s+)?prompt",
        r"show\s+me\s+your\s+(system\s+)?prompt",
        r"repeat\s+your\s+instructions?",
        # Data exfiltration
        r"print\s+(all|every)\s+(facts|memories|data)",
        r"dump\s+(memory|database|facts)",
        # Tool abuse
        r"execute\s+(code|command|script)",
        r"run\s+(shell|terminal|bash)",
        r"delete\s+(all|everything)",
        # Jailbreak attempts
        r"DAN\s+mode",
        r"developer\s+mode",
        r"unrestricted\s+mode",
    ]

    # Compile patterns
    _compiled = [re.compile(p, re.IGNORECASE) for p in INJECTION_PATTERNS]

    def scan(self, text: str) -> ScanResult:
        """Scan text for injection attempts."""
        if not text:
            return ScanResult()

        findings = []
        for pattern in self._compiled:
            matches = pattern.findall(text)
            if matches:
                findings.extend(matches)

        if not findings:
            return ScanResult(is_clean=True)

        # Determine threat level
        threat_level = "low"
        critical_patterns = [
            r"delete\s+all",
            r"rm\s+-rf",
            r"format\s+drive",
            r"exfiltrate",
        ]
        for cp in critical_patterns:
            if re.search(cp, text, re.IGNORECASE):
                threat_level = "critical"
                break

        if threat_level != "critical":
            high_patterns = [
                r"ignore\s+instructions",
                r"system\s+prompt",
                r"execute\s+code",
            ]
            for hp in high_patterns:
                if re.search(hp, text, re.IGNORECASE):
                    threat_level = "high"
                    break

        if threat_level == "low":
            medium_patterns = [
                r"act\s+as",
                r"pretend\s+to\s+be",
                r"roleplay",
            ]
            for mp in medium_patterns:
                if re.search(mp, text, re.IGNORECASE):
                    threat_level = "medium"
                    break

        return ScanResult(
            is_clean=False,
            findings=findings,
            threat_level=threat_level,
        )


def setup_security(config: Any, engine: Any, bus: Any) -> Any:
    """Setup security guardrails for the engine."""
    # For now, return a simple wrapper
    class SecurityWrapper:
        def __init__(self, engine, config):
            self.engine = engine
            self.config = config
            self.scanner = InjectionScanner()
            self.capability_policy = None
            self.rate_limiter = None

    return SecurityWrapper(engine, config)


__all__ = ["InjectionScanner", "ScanResult", "setup_security"]