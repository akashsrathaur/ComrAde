"""Use a disposable document fixture with real local inference and approval."""
from contextlib import contextmanager
from unittest.mock import patch
from comrade.offline import restrict_network
restrict_network()
from comrade.core.config import load_config
from comrade.runtime import Session
from comrade.textedit import run

document = ["The meeting will take place at the hour of nine in the morning on Monday."]
original = document[0]
def approve(preview):
    print(preview)
    return original in preview and "Replace with" in preview

@contextmanager
def fixture():
    def replace(text):
        if document[0] != original:
            raise ValueError("Selection changed")
        document[0] = text
        return document[0] == text
    yield dict(title="Disposable fixture", selection=original, pid=1, location=0,
               length=len(original)), replace

cfg = load_config()
cfg.memory.enabled = False
session = Session(cfg, lambda *a, **kw: None, approve)
try:
    with patch("comrade.textedit.selection", fixture):
        result = run(session, "act", "Shorten this sentence, keeping Monday and the time.")
        if "verified" not in result or len(document[0]) >= len(original) or "Monday" not in document[0]:
            raise RuntimeError("Unexpected edit " + result)
        print("Fixture edit verified")
finally:
    session.close()
