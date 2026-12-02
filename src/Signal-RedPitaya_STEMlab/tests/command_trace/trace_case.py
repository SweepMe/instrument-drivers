"""Command trace of Signal-RedPitaya_STEMlab: the default sine on output 1, no sweep.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake instrument and
compares what the driver sends with trace_baseline.trace in this folder.
"""

from case import Case

CASE = Case(port="SOCKET::192.168.0.10::5000")
