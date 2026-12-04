"""Command trace of Logger-Keithley_617: current in range R5, voltage source 1.234 V, baseline suppression on."""

from case import Case

CASE = Case(
    port="GPIB0::27::INSTR",
    parameters={
        "Mode": "Amps",
        "Range": "R5",
        "Voltage source in V": "1.234",
        "Auto zero": "On",
        "Zero correct": "Disabled",
        "Baseline suppression": "Enabled",
        "Display mode": "Voltage source",
        "Trigger": "Internal",
    },
    default="NDCA+1.23456E-09",
)
