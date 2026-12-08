"""Command trace of Logger-LUMILOOP_LSPM over the LSPM TCP server: meter 11 in mode 1, channels 1 and 2."""

from case import Case

CASE = Case(
    port="TCPIP0::lspm.example::10001::SOCKET",
    parameters={
        "Serial number": "11",
        "Channel 1": True,
        "Channel 2": True,
        "Channel 3": False,
        "Compensation frequency in Hz": "1e9",
        "Mode": "1",
        "Crossover frequency in Hz (Mode 1)": "1e9",
    },
    values=[None, None],
    idn="LUMILOOP GmbH,LSPM TCP Server,0,20240718",
    answers=[
        (r"^\*STB\?$", "0"),
        (r"^\*OPC\?$", "1"),
        (r"^:SYST:COU\?$", "1"),
        (r"^:SYST:RDY\? 11$", "1"),
        (r"^:MEAS:RDY\? 11$", "1"),
        (r"^SYST:CHAN\? 11$", "3"),
        (r"^:SYST:ERR\?$", '0,"No error"'),
        (r"^:SYST:ERR:COUN\?$", "0"),
        (r"^:SYST:MOD\? 11$", "1"),
        (r"^:SYST:FREQ:MAX\? 11$", "6e9"),
        (r"^:SYST:FREQ:MIN\? 11$", "1e7"),
        (r"^:SYST:FREQ\? 11$", "1000000000.0"),
        (r"^:SYST:LHF\? 11$", "1000000000.0"),
        (r"^:MEAS:ALL\? 11$", "-10.5,-20.25,-30.125"),
        (r"^:MEAS:SER\? 11$", "11"),
        (r"^:SYST:MAK\? 11$", "LUMILOOP"),
        (r"^:SYST:DEV\? 11$", "LSPM"),
        (r"^:SYST:VERS\? 11$", "2.0"),
        (r"^:SYST:FVERS\? 11$", "1.0"),
        (r"^:MEAS:MOD\? 11$", "0"),
    ],
)
