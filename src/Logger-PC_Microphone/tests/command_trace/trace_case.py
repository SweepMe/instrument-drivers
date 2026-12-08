"""Logger-PC_Microphone is not traced: it records audio through sounddevice (PortAudio)."""

from case import Case

CASE = Case(not_covered="sounddevice audio input; no fake")
