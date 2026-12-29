# ComrAde Architecture Plan (Based on OpenJarvis)

## Overview
Build a local-first, multi-modal personal AI assistant for macOS (Apple Silicon M2) inspired by OpenJarvis architecture. ComrAde will learn from conversations, read Gmail, control the computer, and run entirely locally.

## Core Principles
1. **Local-First**: All inference runs locally via Ollama/MLX; cloud only when explicitly requested
2. **Persistent Memory**: Automatic fact extraction from conversations, survives across sessions
3. **Modular Agents**: Specialized agents for different tasks (chat, digest, research, code, control)
4. **Skills System**: Procedural skills defined in TOML, discoverable and optimizable
4. **Voice-Native**: Wake word → STT → LLM → TTS pipeline with silence detection
5. **Desktop Integration**: Native macOS automation via AppleScript/pyautogui

---

## Project Structure

```
ComrAde/
├── backend/
│   ├── comrade/
│   │   ├── __init__.py
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py          # TOML config + hardware detection (M2 optimized)
│   │   │   ├── paths.py           # Config/cache/data directories
│   │   │   ├── registry.py        # Plugin registries (agents, tools, skills, speech)
│   │   │   ├── events.py          # Event bus for decoupled communication
│   │   │   ├── credentials.py     # Secure credential storage (keyring)
│   │   │   └── types.py           # Shared dataclasses (Message, ToolCall, etc.)
│   │   ├── memory/
│   │   │   ├── __init__.py
│   │   │   ├── store.py           # LocalFactStore (JSONL), Fact, FactExtractor
│   │   │   └── service.py         # MemoryService (background extraction)
│   │   ├── speech/
│   │   │   ├── __init__.py
│   │   │   ├── stt.py             # Faster-Whisper backend
│   │   │   ├── tts.py             # Kokoro/Cartesia/macOS say backends
│   │   │   └── voice_io.py        # Microphone recording + silence detection
│   │   ├── agents/
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # BaseAgent, ToolUsingAgent
│   │   │   ├── simple.py          # Simple chat agent
│   │   │   ├── orchestrator.py    # Multi-tool reasoning agent
│   │   │   ├── morning_digest.py  # Gmail/Calendar/Health briefing
│   │   │   ├── computer_control.py # Desktop automation agent
│   │   │   └── research.py        # Deep research agent
│   │   ├── tools/
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # BaseTool, ToolSpec, ToolResult
│   │   │   ├── registry.py        # ToolRegistry
│   │   │   ├── file_ops.py        # read, write, list, glob, grep
│   │   │   ├── web_search.py      # DDGS/SerpAPI search
│   │   │   ├── computer.py        # open_app, click, type, screenshot, volume
│   │   │   ├── memory_tools.py    # remember, recall, forget
│   │   │   └── skill_tools.py     # skill_manage (create/list/load/delete)
│   │   ├── channels/
│   │   │   ├── __init__.py
│   │   │   ├── base.py            # BaseChannel, ChannelHandler
│   │   │   ├── gmail.py           # Gmail OAuth2 + polling
│   │   │   └── calendar.py        # Google Calendar API
│   │   ├── skills/
│   │   │   ├── __init__.py
│   │   │   ├── loader.py          # Load TOML skills
│   │   │   └── executor.py        # Execute skill steps
│   │   ├── learning/
│   │   │   ├── __init__.py
│   │   │   ├── extractor.py       # FactExtractor (LLM-based)
│   │   │   └── router.py          # Learned routing (optional)
│   │   └── cli/
│   │       ├── __init__.py
│   │       ├── chat.py            # Voice chat REPL
│   │       ├── init.py            # First-run setup
│   │       ├── config.py          # Config management
│   │       ├── memory.py          # Memory CLI
│   │       ├── skills.py          # Skills CLI
│   │       └── channels.py        # Channel connect/status
│   ├── main.py                    # Entry point
│   ├── requirements.txt
│   └── pyproject.toml
├── frontend/                      # Tauri + React desktop app (optional)
│   ├── src/
│   ├── src-tauri/
│   └── package.json
├── configs/
│   └── comrade/
│       ├── config.toml.example
│       └── prompts/
│           └── personas/
│               ├── comrade.md
│               └── briefing.md
├── .env.example
├── README.md
└── ARCHITECTURE.md
```

---

## Key Components Detail

### 1. Config System (`core/config.py`)
- TOML-based config at `~/.comrade/config.toml`
- Hardware detection for Apple Silicon M2 (recommends MLX engine)
- Engine configs: ollama, mlx, llamacpp
- Memory, speech, agent, tools, channels sections
- Security profiles (personal/shared/server)

### 2. Memory System (`memory/`)
- **Fact**: `text, source, created_at, trust` (auto/trusted/untrusted)
- **LocalFactStore**: JSONL at `~/.comrade/memory_facts.jsonl`, thread-safe, capped at 1000 facts
- **FactExtractor**: LLM-based extraction from conversation exchanges
- **MemoryService**: Background thread, event-driven (CHAT_EXCHANGE_COMPLETED), injection scanner

### 3. Speech System (`speech/`)
- **STT**: Faster-Whisper (CTranslate2) - `base.en` model, hotword support
- **TTS**: Kokoro (local, fast) + Cartesia (cloud fallback) + macOS `say`
- **Voice I/O**: `sounddevice` for mic recording with RMS-based silence detection
- **Wake Word**: Porcupine or simple Whisper-based detection

### 4. Agents (`agents/`)
| Agent | Purpose | Tools |
|-------|---------|-------|
| `simple` | Basic chat | memory, web_search |
| `orchestrator` | Multi-step reasoning | all tools |
| `morning_digest` | Daily briefing | gmail, calendar, weather, news, TTS |
| `computer_control` | Desktop automation | open_app, click, type, screenshot |
| `research` | Deep research | web_search, file_ops, memory |

### 5. Tools (`tools/`)
- **File Ops**: read, write, list, glob, grep, edit
- **Web Search**: DDGS (local) + SerpAPI (optional)
- **Computer Control**: open_app, close_app, click, type_text, press_key, screenshot, volume, press_hotkey
- **Memory**: remember_fact, recall_facts, forget_fact
- **Skills**: skill_manage (create/list/load/delete)

### 6. Channels (`channels/`)
- **Gmail**: OAuth2, polling (30s), publishes CHANNEL_MESSAGE_RECEIVED events
- **Calendar**: Google Calendar API, upcoming events
- **Extensible**: Slack, Discord, iMessage, Telegram, etc.

### 7. Skills (`skills/`)
- TOML format: `name, description, steps[{tool_name, arguments_template, output_key}]`
- Stored in `~/.comrade/skills/*.toml`
- Discoverable by agents, executable via skill_manage tool
- Optimizable via DSPy/GEPA (future)

### 8. CLI (`cli/`)
- `comrade chat [--voice] [--agent] [--model]` - Voice-enabled REPL
- `comrade init [--preset]` - First-run setup
- `comrade memory [list|clear|stats]` - Memory management
- `comrade skills [create|list|load|delete]` - Skills management
- `comrade channels connect gmail` - OAuth flow
- `comrade digest` - Generate morning briefing

---

## Data Flow: Voice Chat Session

```
User says "ComrAde" 
    → Wake word detected (Porcupine/Whisper)
    → UI state: LISTENING
    → Record audio until silence (sounddevice + RMS)
    → STT: Faster-Whisper transcribes
    → Memory: inject relevant facts (context_from_memory)
    → Agent: process with tools (orchestrator/computer_control)
    → Memory: publish CHAT_EXCHANGE_COMPLETED event
    → MemoryService: background fact extraction
    → TTS: Kokoro generates speech
    → Play audio (sounddevice)
    → UI state: SPEAKING → SLEEPING
```

---

## Data Flow: Morning Digest

```
Scheduled (cron 5am) or manual `comrade digest`
    → MorningDigestAgent.run()
    → digest_collect tool: query gmail, calendar, weather, news
    → LLM synthesizes briefing (persona + sections)
    → TTS generates audio file
    → DigestStore saves artifact (text + audio + metadata)
    → Notification via channel (iMessage/Telegram/email)
```

---

## Dependencies (requirements.txt)

```txt
# Core
openai>=2.45.0          # Ollama/MLX compatible client
pyyaml                  # Config parsing (TOML via tomllib/tomli)
python-dotenv           # .env loading
click                   # CLI
rich                    # Terminal UI

# Memory
# (stdlib: json, sqlite3, threading, pathlib)

# Speech
faster-whisper          # STT (CTranslate2)
kokoro-onnx             # TTS (local, fast)
sounddevice             # Mic recording + playback
soundfile               # Audio file I/O
numpy                   # Audio processing
porcupine               # Wake word (optional)

# Channels
google-api-python-client
google-auth-oauthlib
google-auth-httplib2

# Tools
ddgs                    # Web search
pyautogui               # Computer control
pillow                  # Screenshots

# Learning (optional)
dspy                    # DSPy optimizer
gepa                    # GEPA optimizer

# Desktop GUI (optional)
# Tauri + React handled separately
```

---

## Configuration Example (`config.toml`)

```toml
[engine]
default = "mlx"  # Apple Silicon optimized
mlx.host = "http://localhost:8080"
ollama.host = "http://localhost:11434"

[intelligence]
default_model = "qwen3.5:4b"  # 4B fits in 8GB unified memory
model_chat = "qwen3.5:4b"
model_code = "qwen3.5:7b"
temperature = 0.7
max_tokens = 2048

[memory]
enabled = true
backend = "local"
extraction_model = "qwen3.5:4b"
max_facts = 1000
facts_path = "~/.comrade/memory_facts.jsonl"

[speech]
backend = "faster-whisper"
model = "base.en"
device = "auto"
compute_type = "float16"
tts_backend = "kokoro"
voice_id = "af_heart"  # Kokoro voice

[agent]
default_agent = "orchestrator"
max_turns = 10
tools = "file_read,file_write,web_search,computer_control,memory_manage,skill_manage"
context_from_memory = true

[tools]
storage.default_backend = "sqlite"
storage.db_path = "~/.comrade/memory.db"
mcp.enabled = true

[channels.gmail]
enabled = true
credentials_path = "~/.comrade/gmail_credentials.json"
token_path = "~/.comrade/gmail_token.json"
poll_interval = 30

[channels.calendar]
enabled = true
credentials_path = "~/.comrade/gcal_credentials.json"
token_path = "~/.comrade/gcal_token.json"

[learning]
enabled = false  # Opt-in for DSPy/GEPA optimization

[security]
profile = "personal"
mode = "redact"
rate_limit_enabled = true
```

---

## Implementation Phases

### Phase 1: Foundation (Week 1)
- [ ] Project structure + pyproject.toml
- [ ] Config system with M2 hardware detection
- [ ] Event bus + registries
- [ ] LocalFactStore + MemoryService + FactExtractor
- [ ] Basic CLI framework

### Phase 2: Speech + Voice Chat (Week 1-2)
- [ ] Faster-Whisper STT backend
- [ ] Kokoro TTS backend
- [ ] Voice I/O (sounddevice + silence detection)
- [ ] Wake word (Porcupine or Whisper-based)
- [ ] Voice chat REPL with memory integration

### Phase 3: Agents + Tools (Week 2)
- [ ] BaseAgent + ToolUsingAgent
- [ ] Simple, Orchestrator, ComputerControl agents
- [ ] File ops, web search, computer control tools
- [ ] Memory tools (remember/recall/forget)
- [ ] Skill system (loader, executor, skill_manage tool)

### Phase 4: Channels + Digest (Week 2-3)
- [ ] Gmail OAuth2 + polling channel
- [ ] Google Calendar channel
- [ ] MorningDigestAgent with TTS audio output
- [ ] Digest CLI command

### Phase 5: Desktop GUI (Week 3)
- [ ] Tauri + React frontend
- [ ] Orb visualization (port from existing PyQt6)
- [ ] WebSocket connection to backend API
- [ ] System tray integration

### Phase 6: Polish + Learning (Week 3-4)
- [ ] Config validation + doctor command
- [ ] Security profiles
- [ ] DSPy/GEPA skill optimization (optional)
- [ ] Documentation + examples
- [ ] Release packaging

---

## macOS M2 Optimizations

1. **Engine**: MLX (Apple's native framework) > Ollama > llama.cpp
2. **Model**: Qwen3.5 4B (fits in 8GB, fast on Neural Engine)
3. **STT**: Faster-Whisper with `compute_type=float16` on Metal
4. **TTS**: Kokoro ONNX (runs on CPU/ANE, very fast)
5. **Memory**: Unified memory architecture - no GPU/CPU copy
6. **Wake Word**: Porcupine (runs on DSP, near-zero CPU)

---

## Security & Privacy

- All inference local by default
- OAuth tokens stored in macOS Keyring
- Injection scanner on memory extraction
- RBAC capabilities for tools
- Audit logging to SQLite
- No telemetry without explicit opt-in

---

## Testing Strategy

- Unit tests for each component (memory, speech, tools, agents)
- Integration tests for voice chat flow
- Memory persistence tests across restarts
- Gmail channel auth flow tests
- Benchmark: STT latency, TTS latency, end-to-end voice turn