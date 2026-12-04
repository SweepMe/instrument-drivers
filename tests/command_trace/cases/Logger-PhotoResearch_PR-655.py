"""Command trace of Logger-PhotoResearch_PR-655: CIE 1931 xy and color temperature."""

from case import Case

CASE = Case(
    port="COM4",
    parameters={"CIE 1931 xy": True, "Spectrum": False, "Color temperature": True, "Exposure time in ms": "250"},
    answers=[
        (r"^D111$", "0000,PR-655"),
        (r"^D1$", "0000,0,1.234e+02,0.3127,0.3290"),
        (r"^D4$", "0000,0,1.234e+02,6504,0.0032"),
    ],
    default="0000",
)
