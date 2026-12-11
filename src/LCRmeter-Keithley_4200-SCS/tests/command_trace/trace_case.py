"""Command trace of LCRmeter-Keithley_4200-SCS: a DC bias list sweep via KXCI over LAN, with compensation.

The list sweep runs in KXCI system mode and also sends all settings of a single point measurement. The command trace
harness (tests/command_trace in the repository) runs the driver against a fake instrument that answers with the
patterns below, and compares what the driver sends with trace_baseline.trace in this folder. The LPTlib server is a
network client of its own (ProxyClass) and is not covered.
"""

from case import Case


def make_status_answer() -> object:
    """Answer :CVU:TEST:COMPLETE? with 0 (running) at the first poll of every sweep, then with 1 (finished)."""
    polls = {"count": 0}

    def answer_status(_query: str) -> str:
        polls["count"] += 1
        return "0" if polls["count"] % 2 else "1"

    return answer_status


CASE = Case(
    port="TCPIP0::0.0.0.0::1225::SOCKET",
    parameters={
        "SweepMode": "Voltage bias in V",
        "StepMode": "None",
        "SweepValue": "List sweep",
        "ValueRMS": 0.03,
        "ValueBias": 0.0,
        "Frequency": 100000.0,
        "Integration": "Normal",
        "TriggerDelay": "0.1",
        "Range": "Auto",
        "ListSweepType": "Sweep",
        "ListSweepStart": -1.0,
        "ListSweepEnd": 1.0,
        "ListSweepStepPointsType": "Step width:",
        "ListSweepStepPointsValue": 1.0,
        "ListSweepDual": False,
        "ListSweepDelaytime": "0.05",
        # Connection compensation: :CVU:LENGTH and :CVU:CORRECT after the speed
        "Compensation": "Open + Short",
        "Cable length": "3.0 m",
    },
    # Over LAN, KXCI answers every command; commands without data with ACK
    default="ACK",
    store=False,
    answers=[
        (r"^:CVU:TEST:COMPLETE\?$", make_status_answer()),
        (r"^:CVU:DATA:Z\?$", "1.0E+03;-5.0E+04,1.1E+03;-5.1E+04,1.2E+03;-5.2E+04"),
        (r"^:CVU:DATA:FREQ\?$", "1.0E+05,1.0E+05,1.0E+05"),
        (r"^:CVU:DATA:VOLT\?$", "-1.0E+00,0.0E+00,1.0E+00"),
        (r"^:CVU:DATA:TSTAMP\?$", "1.5E-01,3.0E-01,4.5E-01"),
    ],
)
