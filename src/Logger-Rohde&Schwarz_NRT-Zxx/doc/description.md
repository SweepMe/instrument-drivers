# Logger (Rohde & Schwarz NRT-Z14/44)

**Module**: Logger

## Description

Measures forward and reverse power with a Rohde & Schwarz NRT-Z14 or NRT-Z44 directional power sensor that is
controlled directly, without an NRT base unit.

## Requirements

- The sensor is connected to a COM port of the computer, e.g. via the NRT-Z3 adapter or the NRT-Z5 USB interface
  adapter. The driver uses 38400 baud, the default baud rate of the sensor.
- For the NRT base unit, use the driver `Logger-Rohde&Schwarz_NRT` instead.

## Usage

- On connect, the driver waits up to 30 s until the sensor has booted and finished its self test.
- At the start of the run the sensor is reset to its default settings. The forward direction is assigned
  automatically: the greater of the two measured powers is taken as forward power.
- With **Zero offset correction**, the sensor is zeroed at every configuration of the run, which takes 10 s. Switch
  off the RF power before, as an active test signal makes the zeroing fail.

## Parameters

- **Forward mode** — the forward measurement: average power in W or dBm, complementary cumulative distribution
  function, crest factor or measured burst average.
- **Reverse mode** — the reverse measurement: reverse power in W or dBm, reflection coefficient, return loss or
  standing wave ratio. Except for the crest factor and the complementary cumulative distribution function, the
  reverse power corresponds to the selected forward measurement; with those two, the reverse power is the forward
  average power.
- **Carrier frequency in Hz** — the carrier frequency of the test signal, used by the average power measurement to
  correct the frequency response of the sensor (2 MHz to 1 GHz for the NRT-Z14, 200 MHz to 4 GHz for the NRT-Z44).
  0 keeps the setting of the sensor. Needed for the specified accuracy of the average power.
- **Video bandwidth** — used by the complementary cumulative distribution function, crest factor and measured burst
  average. 600 kHz is available only on the NRT-Z14, 4 MHz only on the NRT-Z44.
- **Averaging** — the averaging count, 1 to 256.
- **Integration time in s** — the integration time of the A/D converters, 0.005 s to 0.1111 s; 0 keeps the default
  of the sensor.
- **Zero offset correction** — zero the sensor before the measurement.

## Outputs

- **Forward** — the forward result: W, dBm (converted from W, NaN for 0 W or less) or dB for the crest factor.
- **Reverse** — the reverse result: W, dBm (converted from W, NaN for 0 W or less), or without unit for the
  reflection coefficient, return loss and standing wave ratio.

## Limitations

The calculated burst average and the peak envelope power are not offered, as they need settings the driver does not
make (burst width and period, PEP hold time).

## Commands

In Instrument Control the driver offers `get_identification`, `enable_measurement_mode`, `reset`, `clear_buffer`,
`perform_zeroing`, `set_carrier_frequency`, `set_video_bandwidth`, `set_integration`, `set_averaging`,
`set_direction`, `set_forward_mode`, `set_reverse_mode`, `trigger_remote_controlled_measurement` and
`start_continuous_measurement`.
