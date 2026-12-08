"""Switch-Bronkhorst_Propar is not traced: the propar library owns the serial port and frames the binary protocol."""

from case import Case

CASE = Case(
    not_covered="vendored propar library with its own binary framing; compared with a fake propar module instead",
)
