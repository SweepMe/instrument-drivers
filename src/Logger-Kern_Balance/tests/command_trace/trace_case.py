"""Command trace of Logger-Kern_Balance with the KCP protocol over COM: tare, zero, flow in g/min, stable readings."""

from case import Case

CASE = Case(
    port="COM3",
    parameters={
        "Weight unit": "g",
        "Read stabilized": True,
        "Initial tare": True,
        "Initial zero": True,
        "Flow calculation": True,
        "Time unit": "min",
    },
    values=[None, None],
    answers=[
        (r"^I5$", 'I5 A "KERN-1.0"'),
        (r"^U (g|kg)$", "U A"),
        (r"^T$", "T S      0.00 g"),
        (r"^Z$", "Z A"),
        (r"^SI$", "S S     12.50 g"),
    ],
)
