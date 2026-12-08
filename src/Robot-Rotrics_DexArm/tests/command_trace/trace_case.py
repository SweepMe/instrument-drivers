"""Robot-Rotrics_DexArm is not traced: Robot drivers read self.sweepvalues, and the tracer sets only self.value."""

from case import Case

CASE = Case(not_covered="Robot module: sweep values come in self.sweepvalues, which the tracer does not set")
