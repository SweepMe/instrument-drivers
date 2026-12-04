"""Command trace of Switch-mbTechnologies_HVM on COM: cover lock, resistance box, channels and discharge."""

from case import Case

# COV:LOCK is written without reading an answer, so the fake cannot see it: the cover is closed at the first query
# after the identification and locked at all later ones
COVER = {"queries": 0}


def cover_state(_command: str) -> str:
    """Return 1 (closed) at the first query, then 2 (locked)."""
    COVER["queries"] += 1
    return "1" if COVER["queries"] == 1 else "2"


def identification(_command: str) -> str:
    """Return the identification of a matrix with 4 inputs and 12 outputs; the cover is closed again."""
    COVER["queries"] = 0
    return "mb-Technologies,HVM0412,1234,1.0,2.0"


CASE = Case(
    port="COM5",
    parameters={"Discharge": True, "Discharge time in s": "0.01", "Use resistance box": True},
    values=["A1: B2", "0", "10101, 10203"],
    answers=[(r"^\*IDN\?", identification), (r"^COVER\?", cover_state), (r"^\*OPC\?", "1")],
    default="OK",
)
