"""Command trace of WaferProber-Cascade_Nucleus over GPIB: one point without apply.

WaferProber cases run without sweep values, so this covers connect, initialize, configure and disconnect. call()
without a die applied no longer raises (old AttributeError).
"""

from case import Case

_chuck = {"contacted": True}


def _move(command: str) -> str:
    """Move to contact or separation; the prober answers COMPLETE when it is there."""
    _chuck["contacted"] = command.startswith(":mov:cont")
    return "COMPLETE"


CASE = Case(
    port="GPIB0::28::INSTR",
    values=[],
    store=False,
    idn="Cascade Microtech,Nucleus,0,3.2",
    answers=[
        (r"^:prob:load\? 2$", "wafer.spp"),
        (r"^:prob:ntes\? 2$", "3"),
        (r"^:prob:die:loc\? 1$", "0 0"),
        (r"^:prob:die:loc\? 2$", "1 0"),
        (r"^:prob:die:loc\? 3$", "1 1"),
        (r"^:prob:subs:tot\?$", "3"),
        (r"^:prob:set:subs:lab:act\? 1$", "OFF"),
        (r"^:prob:set:subs:lab:act\? \d+$", "ON"),
        (r"^:prob:subs:lab\? 0$", "A"),
        (r"^:prob:subs:lab\? 1$", "B"),
        (r"^:prob:subs:lab\? 2$", "C"),
        (r"^:move?:cont\? 2$", lambda _command: "TRUE" if _chuck["contacted"] else "FALSE"),
        (r"^:mov:(sep|cont) 2$", _move),
        (r"^:mov:prob:abs:loc \S+ \S+ \S+$", "COMPLETE"),
        (r"^:mov:prob:abs:die\?$", "1 0"),
        (r"^:mov:prob:abs:ind(ex)?\?$", "2"),
        (r"^:mov:prob:abs:subs\?$", "0"),
        (r"^:mov:abs\? 2$", "1012.5 -2000 15.0"),
    ],
)
