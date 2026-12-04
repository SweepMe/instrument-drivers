"""Logger-OpsensSolutions_CoreSens is not traced: it talks to the CoreSens over its own UDP sockets, not a port."""

from case import Case

CASE = Case(not_covered="own UDP sockets (commands 50910, data 50911 multicast) in libs/CoreSensComm.py, no port")
