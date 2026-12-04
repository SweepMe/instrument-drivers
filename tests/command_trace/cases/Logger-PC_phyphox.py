"""Command trace of Logger-PC_phyphox: acceleration; the phone measures, the buffer accZ is missing."""

from case import Case

_DATA = (
    '{"status": {"measuring": true, "timedRun": false, "countDown": 0}, "buffer": {'
    '"acc_time": {"buffer": [0.5, 1.25]}, "accX": {"buffer": [0.1, 0.2]}, "accY": {"buffer": [-9.8, -9.81]}, '
    '"acc": {"buffer": [9.81, 9.82]}}}'
)

CASE = Case(
    port="phone.example:8080",
    parameters={"Measurement": "Acceleration"},
    values=[None, None],
    answers=[
        (r"/control\?cmd=(start|stop)", '{"result": true}'),
        (r"/get\?", _DATA),
    ],
)
