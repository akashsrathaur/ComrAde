"""Per-turn cancellation shared by nested skills, speech and inference."""
from contextlib import contextmanager
from contextvars import ContextVar
import time
from threading import Event, Lock
from uuid import uuid4


class Cancelled(Exception):
    pass


class Turn:
    def __init__(self):
        self.id = uuid4().hex
        self.stopped = Event()
        self.lock = Lock()
        self.interrupt = None
        self.actions = []
        self.budget = None

    def cancel(self):
        with self.lock:
            self.stopped.set()
            if self.interrupt:
                try:
                    self.interrupt()
                except OSError:
                    pass


current = ContextVar("turn", default=None)


def check():
    turn = current.get()
    if turn and turn.stopped.is_set():
        raise Cancelled()


@contextmanager
def interruptible(callback):
    turn = current.get()
    if turn:
        with turn.lock:
            check()
            turn.interrupt = callback
    try:
        yield
    finally:
        if turn:
            with turn.lock:
                turn.interrupt = None
    check()

def claim_tool():
    turn = current.get()
    if turn is None:
        return
    if turn.budget is None:
        turn.budget = [time.monotonic()+180, 20]
    if time.monotonic() >= turn.budget[0] or turn.budget[1] <= 0:
        raise RuntimeError("Tool step or time limit reached")
    turn.budget[1] -= 1
