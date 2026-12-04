# LockIn (Stanford Research Systems SR830)

**Module**: LockIn

## Description

Controls the Stanford Research Systems SR830 dual-phase lock-in amplifier and the single-channel SR810 over RS-232 or
GPIB. At every measurement point it reads X, Y, magnitude R, phase and reference frequency in one snapshot, the CH1
and CH2 displays if selected, and the sensitivity and time constant set at that moment.

## Usage

- SweepMode `Frequency in Hz` sets the frequency of the internal reference (use the source `Internal`),
  `Time constant in s` the time constant and `Sensitivity in V` or `Sensitivity in A` the sensitivity. Swept time
  constants and sensitivities are rounded to the nearest value the instrument offers. A sensitivity above the largest
  one sets the largest one (1 V or 1 µA); any other value outside the range stops the run.
- Sensitivity `Auto` runs the auto gain of the instrument before every measurement point; it does nothing with time
  constants above 1 s. `As is` keeps the sensitivity set at the instrument. In a sensitivity sweep, the swept value
  replaces the auto gain.
- The sensitivity must match the input: a sensitivity in V for the inputs `A` and `A-B`, one in A for `I@10^6` and
  `I@10^8`.
- The driver does not set what the CH1 and CH2 displays show. Select the same quantity at the front panel as in the
  fields Channel1 and Channel2; the driver only reads the displays.
- Before every measurement, the driver waits `WaitTimeConstants` times the time constant after the auto gain or the
  last sweep step, so that the outputs have settled.

## Requirements

- RS-232: 9600 baud, carriage return as terminator. The driver switches off the key click and the alarms at the start.
- GPIB: set the GPIB address at the instrument.

## Parameters

- **Source**: internal reference, or external with sine, TTL rising or TTL falling trigger.
- **Input**: A, A-B (voltage) or I@10^6, I@10^8 (current, gain 10^6 or 10^8 V/A).
- **Coupling**, **Ground**: input coupling AC/DC and shield grounding Float/Ground.
- **Reserve**: dynamic reserve Low Noise, Normal or High Reserve.
- **Filter1**: line notch filters; **Filter2**: synchronous filter (active below 200 Hz).
- **Slope**: slope of the low pass output filter, 6 to 24 dB/oct.
- **TimeConstant**: 10 µs to 30 ks.
- **Sensitivity**: `Auto`, `As is`, 2 nV to 1 V or 2 fA to 1 µA. Sensitivities of earlier driver versions in saved
  sequences, e.g. `1 mV or 1 nA` and `1 mV/nA`, are still accepted.
- **Channel1**, **Channel2**: the quantity shown on the CH1 and CH2 display, or `None` to not read it.
- **WaitTimeConstants**: the number of time constants to wait before a measurement (default 4).

## Outputs

- **Magnitude**, **X**, **Y** in V or A by the input, **Phase** in °, **Frequency** in Hz.
- **Ch1-X**, **R**, **X noise**, **AUX IN 1**, **AUX IN 2** (Channel1) and **Ch2-Y**, **Phi**, **Y noise**,
  **AUX IN 3**, **AUX IN 4** (Channel2), if selected. Noise in V/sqrt(Hz) or A/sqrt(Hz), the aux inputs in V.
- **TimeConstant** in s and **Sensitivity** in V or A, as read from the instrument.

## Limitations

- The SR810 has only the CH1 display: Channel2 must be `None`.
- A {...} parameter that changes during a run is only applied for the Sensitivity; the other settings keep the values
  of the start of the run.

## Commands

In Instrument Control the driver offers `get_identification`, `get_snapshot`, `get_channel_value`, `get_sensitivity`,
`set_sensitivity`, `get_timeconstant`, `set_timeconstant`, `set_frequency`, `set_reference_source`,
`set_input_configuration`, `set_input_coupling`, `set_input_grounding`, `set_reserve_mode`, `set_line_filter`,
`set_sync_filter`, `set_filter_slope`, `set_key_click`, `set_alarm`, `auto_gain` and `is_ready`. `set_sensitivity`
takes V or A depending on the input configuration set last; `get_sensitivity` reads the input from the instrument
first. `get_channel_value` reads the identification once if the run has not done so, to tell the SR810 apart.
