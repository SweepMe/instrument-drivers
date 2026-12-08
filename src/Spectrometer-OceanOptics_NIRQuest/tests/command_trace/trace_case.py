"""Spectrometer-OceanOptics_NIRQuest is not traced: it reads spectra through seabreeze over USB, not through a port."""

from case import Case

CASE = Case(not_covered="seabreeze USB backend; compared with a fake seabreeze instead")
