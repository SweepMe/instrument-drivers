"""Command trace of Switch-Arduino_MCP4728: all channels of two boards, internal 4.096 V reference.

The fake firmware acknowledges each command with ACK and the value it received.
"""

from case import Case

CASE = Case(
    port="COM3",
    parameters={
        "Channel": "all",
        "I2C Address": "0,1",
        "SweepMode": "Voltage in V",
        "Voltage reference": "Internal 4.096 V",
    },
    values=["0.5:1:1.5:2:2.5:3:3.5:4", "0:0,25:0:0:1:1:1:1"],
    answers=[
        (r"^AD=", lambda command: "ACK" + command.split("=")[1].strip()),
        (r"^CH\d=", lambda command: "ACK" + command[2:].strip()),
        (r"^(VR|GN)=", lambda command: "ACK" + command.split("=")[1].strip()),
    ],
    default="Ready",
)
