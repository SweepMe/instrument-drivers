"""The trace of one run: every event, tagged with the lifecycle step it happens in."""

from __future__ import annotations

MAX_EVENTS = 5000
"""A run that sends more than this is stuck in a loop (e.g. polling for an answer the fake never gives)."""

MAX_TICKS = 200_000
"""Polls (sleep, in_waiting) without anything sent: a loop that waits for something the fake never does."""


class TraceLimitError(BaseException):
    """The driver loops without end. A BaseException, so that a driver's `except Exception` cannot swallow it."""


class Trace:
    """Collects the events of one run, each tagged with the lifecycle step it happens in."""

    def __init__(self) -> None:
        self.step = "load"
        self.events: list[list[str]] = []
        self.paths: dict[str, str] = {}
        self.ticks = 0

    def add(self, kind: str, text: str) -> None:
        """Record an event in the current step; folders of this computer become placeholders such as <TEMP>."""
        for path, placeholder in self.paths.items():
            text = text.replace(path, placeholder).replace(path.replace("\\", "\\\\"), placeholder)
        self.events.append([self.step, kind, text])
        if len(self.events) > MAX_EVENTS and kind != "E":
            msg = f"more than {MAX_EVENTS} events, the driver seems to wait for an answer the fake never gives"
            raise TraceLimitError(msg)

    def tick(self) -> None:
        """Count a poll that sends nothing (a sleep, an in_waiting check) and stop a loop that never ends."""
        self.ticks += 1
        if self.ticks > MAX_TICKS:
            msg = f"more than {MAX_TICKS} polls, the driver seems to wait for something the fake never does"
            raise TraceLimitError(msg)


TRACE = Trace()
