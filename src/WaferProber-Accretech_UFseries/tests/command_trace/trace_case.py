"""WaferProber-Accretech_UFseries is not traced: it waits on VISA service requests with a status byte per command."""

from case import Case

CASE = Case(
    not_covered=(
        "waits on VISA service requests (enable_event/wait_on_event) and expects a different status byte per command; "
        "compared with a fake pyvisa prober instead"
    ),
)
