# Logger (Ericsson F5521gw GPS)

**Module**: Logger

## Description

Reads the position from the GPS receiver of an Ericsson F5521gw mobile broadband module, e.g. built into a laptop,
via the NMEA output of its COM port.

## Usage

- Select the COM port of the module's GPS/NMEA interface.
- At the start of the run the driver switches the GPS receiver on and starts its NMEA output.
- At every point the driver reads the NMEA output until it finds a `$GPGGA` sentence with a position. If none comes
  within 51 lines, for example before the receiver has a fix, all values are NaN.

## Returns

- **Latitude** and **Longitude** in deg.
- **Altitude** in m.
- **Satellites**: number of satellites in use.
- **Horz Dilution**: horizontal dilution of precision.

## Limitations

- The hemisphere (N/S, E/W) is not evaluated: latitude and longitude are always positive.
- The minutes of latitude and longitude are expected with 6 decimal places, as the module sends them.

## Commands

In Instrument Control the driver offers `start_nmea_output` and `get_position`.
