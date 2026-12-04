"""Command trace of Camera-PC_Webcam (OpenCV faked)."""

from case import Case
from library_fakes import opencv

CASE = Case(port="0", values=[1, 2], libraries=opencv)
