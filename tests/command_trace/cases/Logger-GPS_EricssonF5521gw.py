"""Command trace of Logger-GPS_EricssonF5521gw: a $GPGGA sentence with a position after another NMEA sentence."""

from case import Case

FIX = "$GPGGA,123519,4807.038000,N,01131.000000,E,1,08,0.9,545.4,M,46.9,M,,*47"

CASE = Case(
    port="COM7",
    # The module streams NMEA lines after "cat": the first read gets another sentence, every further read the fix
    answers=[
        (r"^cat$", "$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A"),
        (r"^$", FIX),
    ],
)
