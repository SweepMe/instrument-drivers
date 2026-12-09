"""Command trace of WaferProber-MPI_SENTIO over a TCPIP socket resource: lights set, end position Home.

Two dies on a station without SiPh positioners: SENTIO answers the first siph:move_separation of each positioner with
error 3 CommandHandlerNotFound, so the second die steps without siph commands. The second die has a subsite.
SENTIO answers 'errorcode,cmdid,response'.
"""

import re

from case import Case


def _die_position(command: str) -> str:
    """Return column and row of a die index."""
    index = int(re.search(r"(\d+)$", command).group(1))
    return f"0,0,{2 * index + 1},{index - 3}"


def _step_die(command: str) -> str:
    """Return column, row and subsite index that stepping to a die reaches; subsite 0 if none is given."""
    match = re.search(r"(\d+)(?:,(\d+))?$", command)
    index = int(match.group(1))
    subsite = int(match.group(2) or 0)
    return f"0,0,{2 * index + 1},{index - 3},{subsite}"


CASE = Case(
    port="TCPIP0::sentio.example::35555::SOCKET",
    parameters={"Light at contact": "On", "Light at separation": "Off", "End position": "Home"},
    values=[
        {"Wafer": "", "Die": "3,-2#1", "Subsite": None},
        {"Wafer": "", "Die": "5,-1#2", "Subsite": "1"},
    ],
    store=False,
    answers=[
        (r"^move_chuck_separation$", "0,0,1000.0"),
        (r"^move_chuck_contact$", "0,0,1050.5"),
        (r"^move_chuck_home$", "0,0,0.0,0.0"),
        (r"^move_chuck_center$", "0,0,100.0,200.0"),
        (r"^siph:move_separation \w+$", "3,0,no command handler for siph"),
        (r"^setup:remote:light_(off_at_contact|on_at_separation) [01]$", "0,0,OK"),
        (r"^map:step_die_seq \d+(,\d+)?$", _step_die),
        (r"^map:get_num_dies selected$", "0,0,3"),
        (r"^map:subsite:get_num GP$", "0,0,2"),
        (r"^map:path:get_die \d+$", _die_position),
        (r"^map:die:get_current_index$", "0,0,4,5,-2"),
        (r"^map:die:get_current_subsite$", "0,0,1"),
        (r"^status:get_version$", "0,0,SENTIO 3.7.0"),
    ],
)
