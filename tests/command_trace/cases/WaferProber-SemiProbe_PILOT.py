"""Command trace of WaferProber-SemiProbe_PILOT over its own TCP socket: contact on, one find feature retry.

WaferProber cases run without sweep values, so this covers connect, configure, unconfigure and disconnect. call()
without a die applied fails in both versions, with a different exception (old AttributeError, new ValueError).
"""

from case import Case

CASE = Case(
    port="localhost",
    parameters={"Contact wafer": True, "Retries": "1"},
    values=[],
    store=False,
    terminator=" \r\n",  # the driver cuts the last three characters off every answer
    answers=[
        (r"^24$", "0 100.0 200.0"),
        (r"^25$", "0 10.0 0.5"),
        (r"^331$", "331 Executed!"),
        (r"^343 Type= G$", "0 Score= 87"),
        (r"^4007", "0 DieState= 1"),
        (r".", lambda command: f"{command.split()[0]} Executed!"),
    ],
)
