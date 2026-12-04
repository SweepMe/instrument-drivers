"""Command trace of Signal-Keysight_81150A: sine, frequency sweep with two points.

The origin/main driver fails in configure (its waveform dict exists only as a comment), so old and new differ there.
"""

from case import Case

CASE = Case(
    port="GPIB0::10::INSTR",
    values=[1000.0, 2000.0],
    answers=[(r"APPL\?", '"SIN +1.000000000000000E+03,+1.000000000000000E+00,+0.000000000000000E+00"')],
    idn="Agilent Technologies,81150A,MY1234,2.0",
)
