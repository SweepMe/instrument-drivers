"""Command trace of Logger-Inficon_XTM2: film 2 selected, density and tooling set, thickness reset."""

from case import Case

CASE = Case(
    port="COM1",
    parameters={
        "Reset thickness": True,
        "Channel": "2",
        "Set density": True,
        "Density in g/cm³": "2.7",
        "Set tooling": True,
        "Tooling in %": "95.5",
    },
    answers=[
        (r"^H$", "XTM/2"),
        (r"^Q 6$", "2"),
        (r"^S2$", "0.1234"),
        (r"^S1$", "1.5"),
        (r"^S5$", "12"),
        (r"^Q 0 \d$", "95.5"),
        (r"^Q 3 \d$", "2.7"),
    ],
    default="0",
)
