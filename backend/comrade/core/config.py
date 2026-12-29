"""Configuration loading, hardware detection, and engine recommendation for ComrAde."""

from __future__ import annotations

import functools
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:
    import tomli as tomllib  # type: ignore[no-redef]

from comrade.core.paths import (
    ConfigurationError,
    get_config_dir,
    get_config_path,
    get_cache_dir,
    get_data_dir,
    DEFAULT_MEMORY_FACTS_PATH,
    DEFAULT_MEMORY_DB_PATH,
    DEFAULT_SKILLS_DIR,
    DEFAULT_PROMPTS_DIR,
    DEFAULT_PERSONAS_DIR,
    DEFAULT_DIGESTS_DIR,
)


# =============================================================================
# Hardware Detection
# =============================================================================

@dataclass(slots=True)
class GpuInfo:
    """Detected GPU metadata."""
    vendor: str = ""
    name: str = ""
    vram_gb: float = 0.0
    compute_capability: str = ""
    count: int = 0


@dataclass(slots=True)
class HardwareInfo:
    """Detected system hardware."""
    platform: str = ""
    cpu_brand: str = ""
    cpu_count: int = 0
    ram_gb: float = 0.0
    gpu: Optional[GpuInfo] = None
    is_apple_silicon: bool = False
    apple_chip: str = ""


def _run_cmd(cmd: List[str]) -> str:
    """Run a command and return stripped stdout, or empty string on failure."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return result.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""


def _detect_nvidia_gpu() -> Optional[GpuInfo]:
    if not shutil.which("nvidia-smi"):
        return None
    raw = _run_cmd([
        "nvidia-smi",
        "--query-gpu=name,memory.total,count,compute_cap",
        "--format=csv,noheader,nounits",
    ])
    if not raw:
        return None
    try:
        first_line = raw.splitlines()[0]
        parts = [p.strip() for p in first_line.split(",")]
        name = parts[0]
        vram_mb = float(parts[1])
        count = int(parts[2])
        compute_capability = parts[3] if len(parts) > 3 else ""
        return GpuInfo(
            vendor="nvidia",
            name=name,
            vram_gb=round(vram_mb / 1024, 1),
            compute_capability=compute_capability,
            count=count,
        )
    except (IndexError, ValueError):
        return None


def _detect_amd_gpu() -> Optional[GpuInfo]:
    if not shutil.which("rocm-smi"):
        return None
    raw = _run_cmd(["rocm-smi", "--showproductname"])
    if not raw:
        return None
    name = raw.splitlines()[0] if raw else "AMD GPU"
    vram_gb = 0.0
    try:
        vram_raw = _run_cmd(["rocm-smi", "--showmeminfo", "vram"])
        for line in vram_raw.splitlines():
            if "Total Memory (B):" in line:
                vram_bytes = int(line.split(":")[-1].strip())
                vram_gb = round(vram_bytes / (1024**3), 1)
                break
    except (ValueError, IndexError):
        pass
    count = 1
    try:
        allinfo_raw = _run_cmd(["rocm-smi", "--showallinfo"])
        import re
        gpu_ids = set(re.findall(r"GPU\[(\d+)\]", allinfo_raw))
        if gpu_ids:
            count = len(gpu_ids)
    except (ValueError, IndexError):
        pass
    return GpuInfo(vendor="amd", name=name, vram_gb=vram_gb, count=count)


def _detect_apple_gpu() -> Optional[GpuInfo]:
    if platform.system() != "Darwin":
        return None
    raw = _run_cmd(["system_profiler", "SPDisplaysDataType"])
    if "Apple" not in raw:
        return None
    ram_gb = _total_ram_gb()
    for line in raw.splitlines():
        line = line.strip()
        if "Chipset Model" in line:
            name = line.split(":")[-1].strip()
            return GpuInfo(vendor="apple", name=name, vram_gb=ram_gb, count=1)
    return GpuInfo(vendor="apple", name="Apple Silicon", vram_gb=ram_gb, count=1)


def _detect_cpu_brand() -> str:
    """Best-effort CPU brand string."""
    if platform.system() == "Darwin":
        brand = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
        if brand:
            return brand
    cpuinfo = Path("/proc/cpuinfo")
    if cpuinfo.exists():
        try:
            for line in cpuinfo.read_text().splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or "unknown"


def _total_ram_gb() -> float:
    try:
        if platform.system() == "Darwin":
            raw = _run_cmd(["sysctl", "-n", "hw.memsize"])
            return round(int(raw) / (1024**3), 1) if raw else 0.0
        if platform.system() == "Windows":
            import ctypes
            class _MemoryStatusEx(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = _MemoryStatusEx()
            stat.dwLength = ctypes.sizeof(_MemoryStatusEx)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
                return round(stat.ullTotalPhys / (1024**3), 1)
            return 0.0
        meminfo = Path("/proc/meminfo")
        if meminfo.exists():
            for line in meminfo.read_text().splitlines():
                if line.startswith("MemTotal"):
                    kb = int(line.split()[1])
                    return round(kb / (1024**2), 1)
    except (OSError, ValueError, AttributeError):
        pass
    return 0.0


def _detect_apple_chip() -> str:
    """Detect Apple Silicon chip variant (M1, M2, M3, Pro, Max, Ultra)."""
    if platform.system() != "Darwin":
        return ""
    raw = _run_cmd(["sysctl", "-n", "machdep.cpu.brand_string"])
    if "Apple" in raw:
        # e.g., "Apple M2 Max"
        return raw.replace("Apple ", "").strip()
    return ""


def detect_hardware() -> HardwareInfo:
    """Auto-detect hardware capabilities with graceful fallbacks."""
    gpu = _detect_nvidia_gpu() or _detect_amd_gpu() or _detect_apple_gpu()
    apple_chip = _detect_apple_chip()
    is_apple = gpu is not None and gpu.vendor == "apple"
    return HardwareInfo(
        platform=platform.system().lower(),
        cpu_brand=_detect_cpu_brand(),
        cpu_count=os.cpu_count() or 1,
        ram_gb=_total_ram_gb(),
        gpu=gpu,
        is_apple_silicon=is_apple,
        apple_chip=apple_chip,
    )


# =============================================================================
# Engine Recommendation
# =============================================================================

def recommend_engine(hw: HardwareInfo) -> str:
    """Suggest the best inference engine for the detected hardware."""
    gpu = hw.gpu
    if gpu is None:
        return "llamacpp"
    if gpu.vendor == "apple":
        return "mlx"  # Apple's native framework, best for M-series
    if gpu.vendor == "nvidia":
        datacenter_keywords = ("A100", "H100", "H200", "L40", "A10", "A30", "H800")
        if any(kw in gpu.name for kw in datacenter_keywords):
            return "ollama"
        return "ollama"
    if gpu.vendor == "amd":
        amd_datacenter_keywords = ("MI300", "MI325", "MI350", "MI355")
        if any(kw in gpu.name for kw in amd_datacenter_keywords):
            return "ollama"
        return "ollama"
    return "llamacpp"


def _available_memory_gb(hw: HardwareInfo) -> float:
    """Return usable memory in GB for model loading."""
    gpu = hw.gpu
    if gpu and gpu.vram_gb > 0:
        return gpu.vram_gb * max(gpu.count, 1) * 0.9
    if hw.ram_gb > 0:
        return (hw.ram_gb - 4) * 0.8  # Reserve 4GB for system
    return 0.0


# Model tier mapping: (max_ram_gb, model_id)
_MODEL_TIERS = [
    (4, "qwen3.5:1.5b"),
    (8, "qwen3.5:4b"),
    (16, "qwen3.5:7b"),
    (32, "qwen3.5:14b"),
    (64, "qwen3.5:32b"),
]
_MODEL_TIER_FALLBACK = "qwen3.5:7b"


def recommend_model(hw: HardwareInfo, engine: str) -> str:
    """Suggest a default model for the selected engine and hardware."""
    available_gb = _available_memory_gb(hw)
    if available_gb <= 0:
        return ""
    
    # For MLX on Apple Silicon, prefer MLX-compatible models
    if engine == "mlx" and hw.is_apple_silicon:
        if available_gb <= 8:
            return "qwen3.5:4b-mlx"
        elif available_gb <= 16:
            return "qwen3.5:7b-mlx"
        else:
            return "qwen3.5:14b-mlx"
    
    # Generic tier mapping for Ollama/llama.cpp
    model_id = _MODEL_TIER_FALLBACK
    for max_ram, tier_model in _MODEL_TIERS:
        if available_gb <= max_ram:
            model_id = tier_model
            break
    return model_id


# =============================================================================
# Configuration Dataclasses
# =============================================================================

@dataclass(slots=True)
class OllamaEngineConfig:
    host: str = "http://localhost:11434"


@dataclass(slots=True)
class MLXEngineConfig:
    host: str = "http://localhost:8080"


@dataclass(slots=True)
class LlamaCppEngineConfig:
    host: str = "http://localhost:8080"
    binary_path: str = ""


@dataclass(slots=True)
class EngineConfig:
    default: str = "auto"
    ollama: OllamaEngineConfig = field(default_factory=OllamaEngineConfig)
    mlx: MLXEngineConfig = field(default_factory=MLXEngineConfig)
    llamacpp: LlamaCppEngineConfig = field(default_factory=LlamaCppEngineConfig)


@dataclass(slots=True)
class IntelligenceConfig:
    default_model: str = ""
    model_chat: str = ""
    model_short: str = ""
    model_long: str = ""
    model_code: str = ""
    vision_model: str = ""
    fallback_model: str = ""
    model_path: str = ""
    quantization: str = "none"
    preferred_engine: str = ""
    provider: str = "local"
    temperature: float = 0.7
    max_tokens: int = 2048
    top_p: float = 0.9
    top_k: int = 40
    repetition_penalty: float = 1.0
    stop_sequences: str = ""


@dataclass(slots=True)
class MemoryConfig:
    enabled: bool = True
    backend: str = "local"
    extraction_model: str = ""
    max_facts: int = 1000
    facts_path: str = str(DEFAULT_MEMORY_FACTS_PATH)
    db_path: str = str(DEFAULT_MEMORY_DB_PATH)
    context_top_k: int = 5
    context_min_score: float = 0.0
    context_max_tokens: int = 2048


@dataclass(slots=True)
class SpeechConfig:
    backend: str = "faster-whisper"
    model: str = "base.en"
    language: str = ""
    device: str = "auto"
    compute_type: str = "int8"
    tts_backend: str = "macos-say"
    voice_id: str = "Samantha"
    tts_speed: float = 1.0
    voice_enabled: bool = False
    wake_word: str = "comrade"
    wake_word_sensitivity: float = 0.5


@dataclass(slots=True)
class AgentConfig:
    default_agent: str = "orchestrator"
    max_turns: int = 10
    tools: str = ""
    system_prompt: str = ""
    system_prompt_path: str = ""
    context_from_memory: bool = True


@dataclass(slots=True)
class ToolsConfig:
    storage: MemoryConfig = field(default_factory=MemoryConfig)
    enabled: str = ""


@dataclass(slots=True)
class GmailChannelConfig:
    enabled: bool = False
    credentials_path: str = ""
    token_path: str = ""
    user_id: str = "me"
    poll_interval: int = 30


@dataclass(slots=True)
class CalendarChannelConfig:
    enabled: bool = False
    user_id: str = "primary"
    credentials_path: str = ""
    token_path: str = ""


@dataclass(slots=True)
class ChannelsConfig:
    gmail: GmailChannelConfig = field(default_factory=GmailChannelConfig)
    calendar: CalendarChannelConfig = field(default_factory=CalendarChannelConfig)


@dataclass(slots=True)
class LearningConfig:
    enabled: bool = False
    routing_policy: str = "heuristic"
    intelligence_policy: str = "none"
    agent_policy: str = "none"
    skills_optimizer: str = "dspy"
    min_traces: int = 20


@dataclass(slots=True)
class SecurityConfig:
    profile: str = "personal"
    mode: str = "redact"
    scan_input: bool = True
    scan_output: bool = True
    secret_scanner: bool = True
    pii_scanner: bool = True
    rate_limit_enabled: bool = True
    rate_limit_rpm: int = 60
    rate_limit_burst: int = 10
    enforce_tool_confirmation: bool = True


@dataclass(slots=True)
class ServerConfig:
    host: str = "127.0.0.1"
    port: int = 8000
    agent: str = "orchestrator"
    model: str = ""
    workers: int = 1
    cors_origins: List[str] = field(default_factory=lambda: [
        "http://localhost:3000",
        "http://localhost:5173",
        "tauri://localhost",
        "http://tauri.localhost",
    ])


@dataclass(slots=True)
class ComradeConfig:
    """Root configuration container."""
    engine: EngineConfig = field(default_factory=EngineConfig)
    intelligence: IntelligenceConfig = field(default_factory=IntelligenceConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    speech: SpeechConfig = field(default_factory=SpeechConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    tools: ToolsConfig = field(default_factory=ToolsConfig)
    channels: ChannelsConfig = field(default_factory=ChannelsConfig)
    learning: LearningConfig = field(default_factory=LearningConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    
    # Internal: config directory path
    _config_dir: Path = field(default_factory=get_config_dir, repr=False)


# =============================================================================
# Config Loading
# =============================================================================

def _merge_dict(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively merge override into base."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _merge_dict(result[key], value)
        else:
            result[key] = value
    return result


def _dict_to_dataclass(cls: type, data: Dict[str, Any]) -> Any:
    """Convert dict to dataclass instance, handling nested dataclasses."""
    import dataclasses
    from typing import get_type_hints
    
    # Use get_type_hints to resolve forward references
    type_hints = get_type_hints(cls)
    field_types = {f.name: type_hints.get(f.name, f.type) for f in dataclasses.fields(cls)}
    
    kwargs = {}
    for key, value in data.items():
        if key in field_types:
            field_type = field_types[key]
            if dataclasses.is_dataclass(field_type) and isinstance(value, dict):
                kwargs[key] = _dict_to_dataclass(field_type, value)
            else:
                kwargs[key] = value
    return cls(**kwargs)


def load_config(config_path: Optional[str] = None) -> ComradeConfig:
    """Load configuration from TOML file with hardware detection defaults."""
    # Start with hardware-detected defaults
    hw = detect_hardware()
    engine_default = "ollama"
    model_default = "qwen3.5:4b"
    
    config = ComradeConfig()
    config.engine.default = engine_default
    config.intelligence.default_model = model_default
    config.intelligence.model_chat = model_default
    config.intelligence.model_code = model_default
    
    # Override for Apple Silicon
    if hw.is_apple_silicon:
        config.speech.device = "auto"  # Metal auto-detection
        config.speech.compute_type = "int8"
    
    # Load user config if exists
    path = Path(config_path) if config_path else get_config_path()
    if path.exists():
        try:
            with open(path, "rb") as f:
                user_config = tomllib.load(f)
            # Merge user config into defaults
            config_dict = _config_to_dict(config)
            merged = _merge_dict(config_dict, user_config)
            config = _dict_to_dataclass(ComradeConfig, merged)
            config._config_dir = get_config_dir()
        except Exception as e:
            print(f"Warning: Failed to load config from {path}: {e}")
    
    # Desktop settings override config only when explicitly supplied.
    for env, target, key in [("COMRADE_ENGINE", config.engine, "default"), ("COMRADE_MODEL", config.intelligence, "default_model"), ("COMRADE_VOICE_BACKEND", config.speech, "tts_backend"), ("COMRADE_VOICE_ID", config.speech, "voice_id"), ("COMRADE_WAKE_WORD", config.speech, "wake_word")]:
        if os.environ.get(env):
            setattr(target, key, os.environ[env])
    if "COMRADE_VOICE_ENABLED" in os.environ:
        config.speech.voice_enabled = os.environ["COMRADE_VOICE_ENABLED"].lower() == "true"

    config.channels.gmail.enabled = config.channels.calendar.enabled = False
    if os.getenv("COMRADE_OLLAMA_HOST"):
        config.engine.ollama.host = os.environ["COMRADE_OLLAMA_HOST"]
    # Ensure directories exist
    from comrade.core.paths import ensure_directories
    ensure_directories()
    
    return config


def _config_to_dict(config: ComradeConfig) -> Dict[str, Any]:
    """Convert config to dict for merging."""
    import dataclasses
    def convert(obj: Any) -> Any:
        if dataclasses.is_dataclass(obj):
            return {f.name: convert(getattr(obj, f.name)) for f in dataclasses.fields(obj) if f.name != "_config_dir"}
        elif isinstance(obj, list):
            return [convert(item) for item in obj]
        elif isinstance(obj, dict):
            return {k: convert(v) for k, v in obj.items()}
        else:
            return obj
    return convert(config)


def save_config(config: ComradeConfig, config_path: Optional[str] = None) -> None:
    """Save configuration to TOML file."""
    import tomli_w
    path = Path(config_path) if config_path else get_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _config_to_dict(config)
    with open(path, "wb") as f:
        tomli_w.dump(data, f)


def create_default_config() -> ComradeConfig:
    """Create a default configuration with hardware detection."""
    return load_config()


__all__ = [
    "GpuInfo",
    "HardwareInfo",
    "detect_hardware",
    "recommend_engine",
    "recommend_model",
    "EngineConfig",
    "IntelligenceConfig",
    "MemoryConfig",
    "SpeechConfig",
    "AgentConfig",
    "ToolsConfig",
    "GmailChannelConfig",
    "CalendarChannelConfig",
    "ChannelsConfig",
    "LearningConfig",
    "SecurityConfig",
    "ServerConfig",
    "ComradeConfig",
    "load_config",
    "save_config",
    "create_default_config",
]