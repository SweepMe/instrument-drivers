"""Command trace of Signal-NI_VirtualBench: the default sine with pyvirtualbench faked, one point.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake pyvirtualbench and
compares what the driver calls with trace_baseline.trace in this folder.
"""

from case import Case
from library_fakes import virtualbench

CASE = Case(port="VB8012-30A1C2D", libraries=virtualbench)
