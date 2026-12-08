"""Command trace of Scope-NI_VirtualBench: channel 1 with pyvirtualbench faked, one acquisition.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake pyvirtualbench whose
oscilloscope returns a ramp on channel 1, and compares what the driver calls with trace_baseline.trace in this folder.
"""

from case import Case
from library_fakes import virtualbench

CASE = Case(port="VB8012-30A1C2D", libraries=virtualbench)
