"""Command trace of Camera-PC_Webcam: camera 0 with OpenCV faked, two pictures.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake OpenCV whose camera
delivers a black frame, and compares what the driver calls with trace_baseline.trace in this folder.
"""

from case import Case
from library_fakes import opencv

CASE = Case(port="0", values=[1, 2], libraries=opencv)
