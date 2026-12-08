# Signal (Keysight 81150A)

**Module**: Signal

## Description

Controls one channel of a Keysight 81150A or 81160A pulse function arbitrary noise generator over USB, GPIB or LAN
(SCPI). The driver sets up a sine, square, ramp, pulse, noise or DC waveform and sweeps one of its parameters.

## Usage

- Select the channel (`Ch1` or `Ch2`) in the field "Channel". A second channel is used with a second Signal module on
  the same port.
- Each pair of fields sets one property of the waveform, given either way: frequency or period, amplitude or high
  level, offset or low level, phase or delay, duty cycle or pulse width.
- The SweepMode selects the swept quantity. A swept value replaces the value of its pair, e.g. a swept period also
  replaces a frequency given in the fields.

## Requirements

- A Keysight 81150A or 81160A reachable through VISA (USB, GPIB or TCPIP).

## Parameters

- **Waveform** — Sine, Square, Ramp, Pulse, Noise or DC.
- **Impedance** — the load impedance the instrument expects: `High-Z` or `50 Ohm`.
- **Duty cycle / pulse width** — the duty cycle applies to the square and the pulse waveform, the pulse width only to
  the pulse waveform.
- **Phase / delay** — a delay is converted into a phase with the frequency; not sent for the DC waveform.

At the start of each use in the sequencer the driver sets the load impedance, switches the voltage autorange on and
applies the waveform with frequency, amplitude and offset (`APPL`), which also switches the output on. The output is
switched on again in poweron and off at the end.

## Outputs

One variable, the swept quantity; none for the SweepMode `None`. Frequency, period, amplitude, high level, offset and
low level are read back from the instrument (`APPL?`); duty cycle, pulse width, delay and phase return the set value.
For compatibility with saved sequences and data, the variable keeps the name it always had (e.g. `Frequency in`), and
all modes except frequency (Hz) and period (s) report the unit `V`.

## Limitations

- The voltage range, the trigger and arbitrary waveforms are not supported.
- A sweep of the duty cycle has an effect on the square and the pulse waveform only, a sweep of the pulse width on the
  pulse waveform only.

## Commands

In Instrument Control the driver offers `get_identification`, `get_options`, `reset_instrument`, `set_display_on`,
`set_display_off`, `set_display`, `set_text`, `clear_text`, `set_local_on`, `set_output_on`, `set_output_off`,
`set_output`, `apply_waveform`, `inquiry_waveform`, `set_frequency`, `set_amplitude`, `set_offset`,
`set_pulse_width`, `set_pulse_duty_cycle`, `set_square_duty_cycle`, `set_phase`, `set_source_impedance` and
`set_autorange_on`. They take the channel number (1 or 2) and the instrument's own spellings (e.g. `SIN`, `PULS`,
`MAX`).
