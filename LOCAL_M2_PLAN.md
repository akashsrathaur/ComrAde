# ComrAde on Apple M2 · Offline implementation plan

**First release goal** — With networking off, say “Read the selected paragraph and draft a shorter version.” See the proposed text beside the orb, approve insertion in an unsaved TextEdit document, hear the result, then interrupt with “Stop.” Changing documents before approval must prevent the edit.

Use [Skydive](https://community.openai.com/t/meet-skydive-use-your-computer-at-the-speed-of-thought/1431315) as the interaction reference and [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) for local inference, measurement and learning from experience. Keep ComrAde’s React/Tauri and Python implementation. This roadmap updates the sequencing in plan.md. It does not depend on either reference product running.

## What the code does today

Paths below are relative to backend/comrade unless otherwise specified.

| Area | Finding | Consequence |
|---|---|---|
| Desktop | frontend/src-tauri/src/python_backend.rs manages a persistent child and JSON lines. frontend/src/App.tsx receives whole messages, states and approval IDs. | Extend this bridge with small events. Keep media out of JSON. |
| Runtime | runtime.py runs listen, agent, synthesis and playback inline. confirm reads the next stdin line itself. | A stop or unrelated command can be delayed or consumed. Fix this before live sessions. |
| Voice | runtime.py repeatedly transcribes clips for up to 30 seconds to detect a wake word. engine.py disables Ollama streaming. | Wake listening and answers are turn-based. Start with explicit activation. |
| Observation | tools/advanced.py grabs a single screen image, resizes it and returns a model description. tools/computer.py has separate coordinate and keyboard actions. | There is no shared target identity or proof that the intended control changed. |
| Offline policy | tools/__init__.py defaults include web search and digest. tools/advanced.py adds Gmail and constructs nested tool lists. speech/tts.py includes Edge TTS. Vision has a loopback check. | A local chat model alone cannot enforce offline behavior. |
| Personalization | runtime.py uses the last 24 history messages and recent facts. memory/ handles background extraction. scheduler.py claims jobs via the CLI worker. | Add relevance, consent and recovery before broader autonomy. |

## 0 · Establish the offline baseline

- Verified machine: Apple M2, 16 GiB unified memory, macOS 27.3.1. Default Python is 3.9.6. Cargo and Ollama were absent from PATH. Eight offline tests passed using bundled Python. Native execution and model performance remain unverified.
- Use Python 3.12, Node/npm, Rust, Xcode tools and scripts/setup.sh in a provisioning step. Cache all model weights, speech files and voices here, or import a prepared offline bundle. Record versions, checksums and sizes. Add a doctor command that checks assets, permissions, disk and local service health without downloading anything.
- Add a shared offline policy to core/config.py, engine.py, speech/, tool construction and CLI entry points. Allow only a dedicated loopback inference service with installed local models. Disable cloud routing in the service, redirects, environment proxies, telemetry, automatic downloads and remote fallback. Reject missing assets with a specific setup message.
- Filter capabilities before constructing delegates and saved skills. Recheck every invocation in agents/base.py and apply the same rules to scheduled jobs. Disable web, Google channels, remote speech and network-capable workflows. Restrict automation to approved local apps and non-synced workspace paths. A separate app can sync independently, so use network isolation for a strict device-wide guarantee.
- **Exit test** — Build and launch the packaged UI offline. Run chat, transcription and speech with external traffic blocked. Monitor the app, child and model server for attempted external connections. Test missing models, remote endpoints and a saved skill requesting Gmail. All must fail locally without sending content.

## 1 · Make the session interruptible

1. In runtime.py give stdin one reader. Dispatch start, cancel, approval and shutdown separately from the turn worker. Serialize output through one writer. Attach session, turn and action IDs to events. Allow one active foreground task.
2. Replace nested reads with expiring approval futures tied to target, exact arguments and action ID. Deny on cancellation, restart, timeout or target change. Allow the control reader to process Stop even during approval.
3. Add cancel commands in frontend/src-tauri/src/commands.rs and main.rs, an always-visible Stop control in App.tsx and a native shortcut. Stop playback and capture immediately, close inference streams, invalidate queued actions and ignore late output. Check cancellation immediately before every side effect. Report anything already committed.
4. Add protocol tests for interleaved messages, wrong IDs, stale approvals, repeated Stop, blocked inference and backend exit. **Exit test** — Stop works during listening, generation, approval and speech. No further action starts after cancellation.

## 2 · Deliver the first useful desktop workflow

Build a typed version of the release demo before adding live audio. This isolates desktop reliability from speech errors.

- Implement a macOS Accessibility adapter in the native layer. Give Python a narrow request/reply interface for reading the approved window, locating a control, performing one allowed action and checking the result. Use macOS permission prompts only when the feature is invoked.
- Represent each observation with app PID, window ID, focused element, role, selection, bounds, revision and timestamp. Keep native element handles behind short-lived IDs. Omit secure fields. Treat document text and visual content as untrusted data.
- Support **Ask** for read-only answers, **Guide** for highlights and **Act** for proposed changes. Show the app, target and text diff. Re-read focus and selection after the approval UI yields focus. Abort on mismatch. Apply one edit, read back the changed range and report verified or uncertain. Never retry an uncertain write automatically.
- **Exit test** — Repeat on disposable TextEdit documents. Cover duplicates, changed selections, denied permissions, locked screen and switching apps. Require zero wrong-target edits. Keep raw mouse tools unavailable in this workflow.

## 3 · Add conversational voice

- Reuse speech/stt.py and installed macOS say voices. Add a bounded microphone buffer, voice activity detection and partial transcripts. Start with push-to-talk, then an explicitly armed conversation mode with a visible microphone indicator and idle expiry.
- Stream engine.py responses through the agent and bridge. Render partial text in ChatWindow.tsx. Speak completed phrases only when the response is safe to narrate. Buffer tool arguments until complete and withhold success claims until verification.
- Route spoken Stop locally without waiting for the planner. Test speaker echo and headphones. Keep the shortcut available if recognition fails. Add an offline wake detector only after measuring false triggers, idle energy and missed commands.
- **Exit test** — Run the release demo by voice, interrupt mid-answer and ask a follow-up. Confirm that playback cannot authorize a tool or trigger its own next turn.

## 4 · Expand to live screen guidance

- Add a scoped ScreenCaptureKit stream for the user-selected window. Begin with change events and a 1–2 Hz sampling cap. Keep only the newest frame in memory. Exclude the orb, pause on lock or scope loss and discard frames when sharing ends. Camera remains an independent, explicit one-shot request.
- Prefer Accessibility events. Use local OCR on changed regions, then send a cropped image to a local vision model only for unresolved questions. Map pixels to display points using current window geometry and scaling. Invalidate highlights after scrolling, moving or resizing.
- Add a click-through guidance overlay. First support read-only visual guidance. Permit visual actions only after independent target checks and approval. On ambiguity, highlight candidates and wait.
- **Exit test** — Guide a user through a local PDF and a sample form with networking off. Test Retina scaling, external displays, stale frames, hidden windows and an on-screen instruction attempting to trigger an action.

## 5 · Add memory, skills and dependable local tasks

- Introduce SQLite full-text retrieval behind the existing memory interface. Import JSONL transactionally, verify counts and retain a user-controlled rollback copy. Support provenance, review, edit, expiry and deletion across indexes and backups. Preserve the in-flight deletion test. Keep screen/audio data out of durable memory by default.
- Let users save a verified sequence as a parameterized skill. Preview changes, validate arguments and replay through the same action policy. Use corrections to suggest preference updates for approval. Evaluate changes against saved synthetic tasks before enabling them.
- Keep specialists sequential with shared time and step limits. Persist job states, checkpoints and outcomes. After a crash reconcile uncertain actions before resuming. Unattended jobs may prepare drafts. Changes requiring consent wait for the user.
- **Exit test** — Recall a preference after restart, forget it permanently, replay a skill against a changed window and recover a job without duplicating a write.

## M2 performance and release checks

Start with the existing qwen3.5:4b setting as a candidate, a 4K context budget, cached base.en transcription and an installed system voice. Verify tool and image support independently. Run one heavy generation at a time, defer extraction during conversation and load a separate vision model only on demand. Compare a smaller quantized model if pressure rises. Keep the engine interface so an alternative local runtime can be benchmarked on identical tasks.

Proposed targets below are engineering goals, not measured results. Record cold starts separately. Run 20 warm trials per task with everyday apps open and report median and p95, task success, peak memory, swap growth and energy impact. Store timing and result codes only.

| Check | Initial release gate |
|---|---|
| Shortcut to speech stopping | p95 under 250 ms |
| End of speech to first spoken reply, simple no-tool prompt | p95 under 3 seconds |
| TextEdit demo | At least 19 of 20 verified completions, zero unintended edits |
| 30-minute mixed voice and screen session | No sustained yellow/red memory pressure or unbounded queue growth |
| Offline, denial and cancellation suites | Zero external requests, unauthorized actions or stale approvals accepted |

Package an arm64 app with its Python environment and a documented local model installation path. Verify signing, permissions, clean-account startup, sleep/wake, backend restart and offline relaunch. Keep live control disabled when a required check fails. Defer parallel agents, custom voice training and always-on camera capture until the core workflow meets these gates.

**First implementation change** — Add offline policy tests and a runtime diagnostics command. Then land the single-reader protocol with cancellation tests as a separate change before building the TextEdit adapter.
