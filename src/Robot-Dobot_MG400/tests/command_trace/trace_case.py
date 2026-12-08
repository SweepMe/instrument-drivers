"""Robot-Dobot_MG400 is not traced: it opens its own TCP sockets (ports 29999 and 30003), not a pysweepme port."""

from case import Case

CASE = Case(not_covered="own TCP sockets to the dashboard and move ports, no pysweepme port; Robot sweepvalues")
