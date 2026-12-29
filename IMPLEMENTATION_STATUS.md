# ComrAde offline M2 verification · 28 December 2026

Launch with [Start ComrAde.command](Start%20ComrAde.command). The launcher supplies the macOS network restriction and private model server. The inner app depends on this workspace. See [README](README.md) for setup and validation.

| Milestone | Outcome | Evidence |
|---|---|---|
| Phase 0 | Passed local baseline | Native arm64 app and Python child launched together. Ollama 0.40.26 reported Metal on M2, cloud disabled. External IPv4 and IPv6 probes returned EPERM. Qwen 3.5 4B answered 17 + 25 correctly. Samantha and Whisper base.en passed a generated-audio round trip. |
| Phase 1 | Passed automated checks | Single reader, queued turns, expiring approvals, Stop and Shift-Command-Period. Live cancellation was acknowledged in about 1 ms in one backend test. Listening and playback cancellation used simulated devices. Physical speaker latency and manual shortcut use remain unmeasured. |
| Phase 2 | Partially verified | Ask, Guide and Act target an unsaved TextEdit document. The native helper refused access with Accessibility off. A disposable in-memory fixture tested a real local rewrite. Approval, cancellation, stale target errors and unverified writes have regression tests. Guide currently gives text instructions only. |
| Phases 3–5 | On hold | Live TextEdit validation is pending. |

The latest offline check passed 28 tests plus real speech, inference, cancellation and fixture checks. Run `scripts/check-offline.sh` with the desktop closed to repeat. External connection denial was tested at the process level. No device-wide traffic capture was performed.

Accessibility remains off by user choice. No real document was read or edited. The remaining Phase 2 checks involve disposable unsaved TextEdit documents, changed selections, duplicate windows, switching apps, lock state, verified readback and a visual guide. Do not mark this phase complete based on mock tests alone.

---

## Historical implementation notes before the offline M2 work

The following describes an older build. Its setup, supported tools and outstanding dependencies have changed.

# ComrAde implementation and verification

This pass follows the existing `plan.md` and `ARCHITECTURE.md`. No cloud model provider was introduced. The existing React/Tauri UI and Python architecture were retained.

## Fixed integration defects

- Desktop now starts a persistent Python backend and forwards actual state, messages, errors, and tool activity instead of a placeholder response.
- Tauri commands and frontend arguments/settings now agree. Settings persistence and backend restart are connected.
- Text conversation history is preserved in the desktop session and CLI; memory context is included in generation.
- Ollama function-call arguments and OpenAI-compatible tool message serialization are handled correctly.
- Sensitive agent actions fail closed without approval. Desktop confirmation is tied to the specific tool invocation ID.
- Memory clearing invalidates in-progress extraction so stale jobs cannot write back cleared data.
- Added opt-in wake-word / microphone request handling, local Ollama camera/screen analysis, and bounded specialist delegation.
- Added Excel creation, confirmed Gmail sending, saved-skill execution, and persistent foreground scheduling.
- Fixed Gmail collection to retrieve real unread metadata without marking messages read; corrected Calendar primary ID.
- Repaired configuration documentation and dependency mismatches; added project-local setup and dev scripts.

## Validation performed

| Check | Result |
| --- | --- |
| Python 3.12 compileall | Pass |
| Offline unittest suite (8 tests) | Pass |
| TypeScript type check | Pass |
| Vite production build | Pass |
| TOML and JSON parse checks | Pass |
| Bash setup / dev script syntax | Pass |

Offline unit tests use a fake engine and temporary stores. They cover two-turn protocol history, an approved tool loop, denied unapproved actions, ID-bound confirmation, tool-turn limits, persistent memory, stale memory extraction after deletion, and one-time schedule claiming.

## Remaining blockers / incomplete capabilities

- The system's default Python is 3.9.6. A bundled 3.12 runtime was available for offline testing only; the ComrAde dependencies and local inference server/model were not installed. Node was available through a bundled runtime. Cargo/Rust and Ollama were not present on PATH.
- The Rust/Tauri native build was **not** compiled or launched in this pass. Native app packaging, OAuth, microphone, camera, screen capture, physical mouse automation, and model inference need integration testing after setup and permission grants.
- Voice wake listening is explicitly armed for a 30-second window; always-on low-power wake detection and login autostart remain future work.
- Screen-understanding uses screenshots and a configured multimodal model, not a complete accessibility-tree planner or reliable unattended controller.
- Scheduled tasks are foreground/opt-in. A claimed job is not automatically retried following a crash.
- Multi-agent delegation is sequential, bounded, and not a production-grade concurrent autonomous agent fleet. Defensive security is a file-review specialist, not continuous monitoring.
- Gmail sending supports approved workspace attachments, but live delivery and attachment handling still need testing. Google authorization is required before live Gmail/Calendar use.
- Local memory is JSONL with provenance and a scanner, not encrypted vector storage. Keychain, full RBAC, audit database, DSPy/GEPA learning, and Windows support remain incomplete.
- A self-contained macOS installer containing Python dependencies is not produced yet.

## How to continue

Install the prerequisites listed in README, run `./scripts/setup.sh`, start Ollama or your chosen local engine, and launch `./scripts/dev.sh`. Use the existing config example to enable camera vision and Google channels. Run the full native build and repeat the integration tests on the actual macOS device before considering production release.

## Later verification · Screen Guide

Accessibility was subsequently enabled and tested with an unsaved TextEdit fixture. Voice follow-ups and spoken interruption passed synthesized tests. The user confirmed live voice operation. Phase 4 adds an explicitly selected ScreenCaptureKit window, local Vision text recognition, optional Qwen image crops and click-through text highlights. The generated form and PDF test passed under offline restrictions, including a changed label and hidden window. The backend suite passed 40 tests.

Remaining work includes external display and lock testing, accessibility event integration, and finer-grained change tracking. The current implementation samples whole selected windows once per second and uses OCR when the pixels change. No visual action execution is enabled.

## Phase 5 · Local memory, skill replay and crash recovery

The isolated offline suite passed 46 tests and the speech, chat, cancellation, TextEdit fixture and memory smoke checks. Independent desktop backend processes saved a synthetic preference, recalled it through Qwen and verified an empty review list after deletion. Existing personal facts were not used for testing.

SQLite import and expiry, stale extraction protection, approved parameterized file workflows, denied replay and uncertain daily jobs are covered. Visual actions remain outside the replay allowlist. Changed-window replay was not tested on a live document. The scheduler logs the last started action and requires manual review of uncertain outcomes. It does not automatically resume mid-workflow. Preference corrections are explicit through /memory edit. Automatic correction suggestions are not implemented.

## macOS communications and control verification

The local suite passed 81 backend tests and the UI denial checks. Mail account discovery still returned macOS error −10004 on the development Mac. The sample window can verify typing and button presses after Accessibility approval. Real chat editors, delivery, and permission persistence across macOS relaunches still require live verification. No live messages were sent.
