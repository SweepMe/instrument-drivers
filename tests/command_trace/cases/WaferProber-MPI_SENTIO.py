"""Command trace of WaferProber-MPI_SENTIO over a TCPIP socket resource: lights set, end position Home.

WaferProber cases run without sweep values, so this covers connect, configure, unconfigure and disconnect.
SENTIO answers 'errorcode,cmdid,response'. The terminations are port properties now instead of being set on the pyvisa
resource in connect (same bytes); call() without a die applied no longer raises.
"""

import re

from case import Case


def _die_position(command: str) -> str:
    """Return column and row of a die index."""
    index = int(re.search(r"(\d+)$", command).group(1))
    return f"0,0,{2 * index + 1},{index - 3}"


CASE = Case(
    port="TCPIP0::sentio.example::35555::SOCKET",
    parameters={"Light at contact": "On", "Light at separation": "Off", "End position": "Home"},
    values=[],
    store=False,
    answers=[
        (r"^move_chuck_separation$", "0,0,1000.0"),
        (r"^move_chuck_contact$", "0,0,1050.5"),
        (r"^move_chuck_home$", "0,0,0.0,0.0"),
        (r"^move_chuck_center$", "0,0,100.0,200.0"),
        (r"^siph:move_separation \w+$", "0,0,OK"),
        (r"^setup:remote:light_(off_at_contact|on_at_separation) [01]$", "0,0,OK"),
        (r"^map:get_num_dies selected$", "0,0,3"),
        (r"^map:subsite:get_num GP$", "0,0,2"),
        (r"^map:path:get_die \d+$", _die_position),
        (r"^map:die:get_current_index$", "0,0,4,5,-2"),
        (r"^map:die:get_current_subsite$", "0,0,1"),
        (r"^status:get_version$", "0,0,SENTIO 3.7.0"),
    ],
)
