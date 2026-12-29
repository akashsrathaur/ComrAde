# ComrAde

Local-first multimodal personal desktop assistant for macOS Apple Silicon. ComrAde combines a React/Tauri orb interface with a Python backend, local inference, persistent memory, voice, tools, and bounded specialist agents. The original seven-phase vision remains in `plan.md` and the architecture in `ARCHITECTURE.md`.

See the [offline M2 implementation plan](LOCAL_M2_PLAN.md) for the proposed build sequence and acceptance tests.

## Standalone Mac app

Open ComrAde.app in Applications. On a fresh Mac, choose **Download models** once (about 4.3 GB), **Use local files…** to import a folder containing models, whisper and voices, or **Later** to quit. The model installer checks SHA-256 hashes and reuses verified files on retry. Models stay in `~/Library/Application Support/ComrAde/Inference` across app replacements. Normal use runs offline.

Enable Microphone for wake listening, Screen Recording for Screen Guide and Accessibility for TextEdit, or continue with text only. macOS may request permission again after an update. This local build is ad hoc signed for Apple Silicon and has not been notarized.

Developers can run `scripts/package-mac.sh` after the offline development build to create `.local/installer/ComrAde.app` with the runtimes and no model weights.

## Offline M2 development build

Double-click **Start ComrAde.command** in the project directory or run `./scripts/local.sh`. Quit with Command-Q. This starts a private Ollama instance on 127.0.0.1 port 11438, checks the model and voices, and launches the embedded UI. Keep the project directory and its hidden .local folder together. The development app bundle depends on this checkout and its Python environment.

Use the launcher for offline isolation. It runs the app, Python child and model service under a macOS sandbox profile that blocks outbound IP connections except loopback. Running the inner binary, dev server or Python directly skips this OS restriction. Other apps and system services are outside this boundary. Use a local folder without sync for files. The default workspace is `~/Library/Application Support/ComrAde/Workspace`. Memory and configuration use `~/.comrade` unless COMRADE_HOME is set.

Web search, Google channels, network speech and unscoped desktop input are disabled. Commands can use local files, memory, saved skills, speech and spreadsheets. The offline launcher uses the local Qwen model, Whisper base.en and an installed macOS voice. No microphone or camera is needed for the generated-audio test. Grant device access only when using the relevant feature.

## Verify

Quit the app before checks that start their own model service.

```bash
./scripts/local.sh --check
./scripts/check-offline.sh
./scripts/local.sh --cli chat
./scripts/local.sh --cli schedule list
```

The full check runs network-denial probes, backend tests, a speech round trip and a real chat turn in an isolated home. It uses no package manager. To rebuild the UI and native binary with cached dependencies run `scripts/build-local.sh` with a compatible Node binary in COMRADE_NODE. The default is node on PATH.

## Provisioning a new checkout

Setup needs internet access unless you transfer a compatible dependency cache and model files. Install Python 3.12, Node/npm, Rust and Xcode command-line tools. Run `scripts/setup.sh`, then `cargo fetch --locked --manifest-path frontend/src-tauri/Cargo.toml` using the same CARGO_HOME as the build script. Place the macOS Ollama distribution including its libraries in `.local/bin/`. Run `scripts/provision.sh` to cache Whisper and Qwen, then `scripts/build-local.sh`. The provisioner uses port 11439 only during setup. Do not run it while using the app.

The original design and previous status documents describe additional capabilities, including online integrations, that are excluded from this offline build. See [the M2 plan](LOCAL_M2_PLAN.md) for the current milestones.

## Screen Guide (macOS 14+)

Open **Screen Guide.command** or, after restarting ComrAde, type `/screen` or say “Comrade, open screen guide.” The panel lists visible windows. Choose one and click **Share window**. If macOS asks, grant Screen Recording only to the intended app. The standalone launcher may have a different permission identity.

- Enter a question and choose **Ask locally**. Text mode uses Vision OCR and sends up to 5,500 characters to local Qwen. The image options send just the specified crop instead of OCR text.
- Enter a visible label and choose **Highlight text**. Matching lines are outlined for four seconds. The overlay ignores clicks. No desktop input is generated.
- **Stop sharing**, close the panel, or minimize the source to stop. Moving or changing the window invalidates highlights at the next sample. Closing the main app stops its integrated guide. Close standalone guides separately.
- Use non-sensitive windows. ScreenCaptureKit samples one selected window approximately once per second. A window can contain sensitive text or change documents without changing its identity. No automatic redaction is provided. No screenshots are saved by the guide.

The live helper test runs with a generated local form and PDF. With ComrAde running, use:
```bash
COMRADE_OLLAMA_HOST=http://127.0.0.1:11438 sandbox-exec -f scripts/offline.sb .local/bin/ScreenGuide "$PWD/backend/.venv/bin/python" --fixture
```

## Phase 5 · Memory and saved workflows

In desktop chat, type `/memory` to review stored facts, IDs, trust, source and expiry. Commands are processed locally before model inference. Replace the example ID with one shown in your list.

| Command | Effect |
|---|---|
| `/memory add I prefer short meeting summaries` | Preview and save a preference |
| `/memory find meeting` | Filter the review list |
| `/memory edit 3 I prefer bullet points` | Confirm a correction and clear prior model context |
| `/memory expire 3 30` | Set expiry in days from now |
| `/memory approve 3` | Approve a reviewed fact |
| `/memory forget 3` | Confirm permanent removal from the active store |

The local backend imports the configured JSONL file into a sibling SQLite file ending in `.sqlite3` on first use. Invalid records abort import. The unchanged original remains available for rollback until a correction, approval, expiry change, deletion or clear invalidates it. These operations remove that original copy to prevent deleted data returning. If the original changed externally, the operation stops for review. Before modifying migrated records, rollback is possible by quitting ComrAde, moving the SQLite file aside and using the old version with its original JSONL. Changes since import are absent from that snapshot. Do not run old and new versions concurrently.

Search uses a temporary SQLite full-text index of recallable facts. Expired entries are removed on next access. Forgetting a preference does not erase visible chat, independent exports, system backups or unrelated paraphrases. Storage is local and unencrypted. The existing automatic extractor still runs for ordinary conversations. The dedicated Screen Guide and TextEdit modes do not feed it.

After a successful local file-tool workflow, type `/skill save note` immediately. Inspect the generated parameter names before approving. Replay a one-step file write with `/skill run note {"1_path":"note.txt","1_content":"Example"}`. Replay validates step names and input types, previews the workflow, and still requires individual action approvals. Screen and window actions cannot be recorded by this shortcut. Steps that finished before a later failure are not rolled back.

The scheduler remains opt-in. Use `comrade schedule history` in the activated backend environment to see job IDs, timestamps, states and checkpoints. If a run was interrupted, stop its worker and inspect the output first. Use `comrade schedule resolve JOB TIMESTAMP` to acknowledge it. This releases future daily runs without replaying the interrupted occurrence. To retry a one-time job, schedule it separately after verifying the prior outcome.

### Mail, Contacts and WhatsApp on macOS

Open ComrAde settings (⌘,) and choose Communications. Add an account in Apple Mail, connect Mail and allow Automation when prompted. Enable Contacts for name lookup. Open WhatsApp Desktop and link your phone if prompted. Local numbers with ten digits use +91. Include + and the country code for international contacts.

Try “Read my unread emails”, “Read email one”, “Draft a reply saying Friday at noon works” or “WhatsApp Alex saying I’ll be there at six”. Say “send the draft” within five minutes to review a saved draft, or “discard draft”. Check the address and full text before choosing **Send once**. WhatsApp requires **Open draft** and a separate manual Send in WhatsApp.

Summaries and replies use the local model. Mail and WhatsApp use their own network connections for syncing and delivery. If Mail times out, check Sent and Outbox before retrying.

### Dictation and button presses

Use Settings → Permissions and startup voice. Setup returns after a macOS restart request until you finish by choosing hands-free or manual mode. Check Accessibility using the sample window. Mail checks account access. WhatsApp installation alone does not verify phone linking.

With the target app focused, say “Comrade, type Hello there” or “Write Hello there in this text box”. Check the app, window and wording in the prompt. Insertion never presses Return. To press a labeled button, point at it and say “Click this button” or use its exact accessible name, such as “Click the New Chat button”. Approval is per action. Password fields, ambiguous matches and unsupported controls are excluded. Review and send messages separately.

For WhatsApp, try “Send a WhatsApp message to Alex”. When prompted, say “Say see you at six”. The pending contact expires after a minute or an unrelated request. Review the number and text before opening the chat.
