"""Stop a live model during generation and reject late output."""
import json
import os
import subprocess
import sys
import tempfile
import time

with tempfile.TemporaryDirectory() as home:
    proc = subprocess.Popen([sys.executable, "-u", "-m", "comrade", "serve"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        env={**os.environ, "COMRADE_HOME": home, "COMRADE_WORKSPACE": home})
    def send(kind, **data):
        print(json.dumps(dict(type=kind, **data)), file=proc.stdin, flush=True)
    def expect(kind):
        event = json.loads(proc.stdout.readline())
        if event["type"] != kind:
            raise RuntimeError(event)
        return event
    try:
        expect("ready")
        send("message", content="List all integers from one to a thousand in English.")
        expect("state_changed")
        time.sleep(0.6)
        start = time.monotonic()
        send("cancel")
        expect("cancelled")
        expect("state_changed")
        elapsed = time.monotonic() - start
        print(f"Live cancellation acknowledged after {elapsed:.3f}s")
        if elapsed > 2:
            raise RuntimeError("Cancellation stalled")
        send("clear_chat")
        expect("chat_cleared")
        expect("state_changed")
        send("shutdown")
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait()
