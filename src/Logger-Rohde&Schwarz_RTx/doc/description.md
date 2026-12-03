# Logger (Rohde & Schwarz RT-Series measurement places)

**Module**: Logger

## Description

Reads out the measurement places (automatic measurements) of Rohde & Schwarz RT-Series oscilloscopes (RTA, RTB, ...)
over GPIB, LAN or USB. Measurement places are measurements such as maximum peak, period, rise time and many more.
Each place is defined in SweepMe! by its source channel (CH1 to CH4), its measurement mode and the statistic value
to return. The driver has been tested with the RTB2004 and should also work with other RT-Series models.

## Requirements

- Enable remote control on the oscilloscope.

## Usage

- The driver does not reset the oscilloscope: acquisition, trigger and channel settings stay as set on the instrument
  or by a Scope driver. At the start of the run the status registers are cleared (`*CLS`).
- Each place that has a channel and a mode other than "None" is set up on the instrument (source, measurement type,
  place switched on) and returns one value.

## Parameters

- **Number of places** — the number of measurement places shown in the GUI (1 to 6; the RTB2004 has 6 places).
- **Waveform count** — number of waveforms used for the statistics. With 1, no statistical evaluation is switched on
  and the current values are read. With more than 1, the statistics are switched on and reset at every measurement
  point, and the driver waits until every place has evaluated this many waveforms. Must be a whole number of at least
  1.
- **Place n channel** — the source channel of place n, or "None" to leave the place unused.
- **Place n mode** — the measurement type of place n, e.g. "Frequency in Hz", "Rise time in s".
- **Place n statistics** — the value returned for place n: "Current" (the current result), "Minimum", "Maximum" or
  "Average" of the statistical evaluation. "None" returns the current result too. Minimum, Maximum and Average need
  the statistics switched on, i.e. a waveform count above 1.

## Outputs

One variable per used place, named after the channel and the mode, e.g. `CH1 Frequency` in Hz. A result the
oscilloscope cannot determine (answer 9.91E+37) is returned as NaN.

## Limitations

- Using the measurement places as defined on the instrument ("preset") is not offered, because SweepMe! cannot change
  the number of returned variables during a run.
- Modes without a unit in their label (e.g. "Positive pulse count", "STDDev") use the whole label as unit.

## Commands

In Instrument Control the driver offers `get_identification`, `clear_status`, `set_source`, `get_source`,
`set_measurement_mode`, `get_measurement_mode`, `set_measurement_enabled`, `set_statistics_enabled`,
`reset_statistical_measurement`, `get_waveform_count`, `get_measurement`, `get_averaged_measurement`,
`get_measurement_minimum` and `get_measurement_maximum`. A `place` argument selects the measurement place (1 to 6 on
the RTB2004); measurement modes take the instrument's own spelling (e.g. `FREQ`, `RTIM`).
