# Logger (Rohde & Schwarz NRT)

**Module**: Logger

## Description

Measures forward and reverse power with a Rohde & Schwarz NRT power reflection meter and one of its sensors.

## Requirements

- A VISA runtime (e.g. R&S VISA or NI-VISA) for GPIB, USB or Ethernet.
- Set up remote operation on the instrument.

## Parameters

- **Forward mode**: the measurement function of the forward channel, e.g. average power, peak envelope power,
  absorbed power, burst average, CCDF or crest factor (the last two are relative).
- **Reverse mode**: reflected power, standing wave ratio, return loss, reflection coefficient, reflection ratio, or
  disabled.
- **Channel**: the sensor 0 to 3.
- **Zero offset correction**: zeroes the sensor at the start of the run; the driver waits until the zeroing is done.
- **Power unit**: dBm or W.

At the start of the run the instrument is reset. In every measurement point the driver triggers a measurement and
reads both results.

## Returns

- **Forward** and **Reverse** in the selected power unit; a result the instrument reports as NAN is returned as nan.

## Known issues

- The NRT does not answer the command `CAT?` (list of sensors), although the manual lists it.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear_status`, `wait_to_continue`,
`start_zeroing`, `get_error`, `perform_zeroing`, `set_measurement_mode`, `set_power_unit`, `trigger`,
`get_measurement`, `get_sensors`, `get_active_modes`, `set_resolution`, `set_video_bandwidth`,
`set_status_register_format` and `get_help_headers`.
