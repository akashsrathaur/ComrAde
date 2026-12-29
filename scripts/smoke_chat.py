"""Test a real desktop backend conversation, isolated from user memory."""
import json
import os
import subprocess
import sys
import tempfile
import threading

with tempfile.TemporaryDirectory() as home:
    # EOF cancels pending turns. Keep stdin open until the assistant replies.
    with subprocess.Popen(
        [sys.executable, "-u", "-m", "comrade", "serve"],
        env={**os.environ, "COMRADE_HOME": home, "COMRADE_WORKSPACE": home,
             "COMRADE_VOICE_ENABLED": "false"},
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
    ) as proc:
        deadline = threading.Timer(180, proc.kill)
        deadline.start()
        try:
            request = {"type": "message", "content": "What is 17 plus 25? Reply only with the number. No tools."}
            print(json.dumps(request), file=proc.stdin, flush=True)
            for line in proc.stdout:
                event = json.loads(line)
                if event["type"] in ("error", "confirmation"):
                    raise RuntimeError(event)
                if event["type"] == "new_message":
                    print(event)
                    if event["content"].strip().rstrip(".") != "42":
                        raise RuntimeError("Incorrect response")
                    break
            else:
                raise RuntimeError("Backend exited before replying")
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise
            finally:
                deadline.cancel()
        if proc.returncode:
            raise RuntimeError(f"Backend exited with code {proc.returncode}")
