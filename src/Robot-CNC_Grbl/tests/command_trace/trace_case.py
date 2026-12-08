"""Command trace of Robot-CNC_Grbl: homing, one position query and the move home at the end (no sweep values)."""

from case import Case

PENDING: list[str] = []


def grbl(command: str) -> str:
    """Answer one line per read: the first line of the answer to a command, then the rest of it."""
    if command:
        lines = ["<Idle|MPos:1.000,2.000,3.000|FS:0,0>", "ok", "ok"] if command == "$?" else ["ok", "ok"]
        PENDING[:] = lines[1:]
        return lines[0]
    return PENDING.pop(0) if PENDING else ""


CASE = Case(
    port="COM8",
    parameters={"Reach position": False, "GoHomeEnd": True},
    answers=[(r".*", grbl)],
)
