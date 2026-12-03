# Signal (Stanford Research Systems DG535)

**Module**: Signal

## Description

Controls the delay outputs of a Stanford Research Systems DG535 digital delay and pulse generator over GPIB: the delay
of each output relative to another channel, the output level (TTL, NIM, ECL or variable), the termination impedance
and the trigger (internal rate generator, external or single shot).

Keywords: delay generator, pulse generator, Stanford Research Systems.

## Requirements

- GPIB connection; the default GPIB address of the DG535 is 15.

## Usage

- Add one Signal module per delay output (T0, A, B, C, D, AB, CD) to the sequencer.
- A channel like `A -> T0` configures output A with a delay referenced to T0. T0, AB and CD have no delay of their
  own.
- If several Signal modules are in one branch, the lowest one sets the trigger mode and, for the internal trigger, the
  trigger rate.

## Parameters

- **Channel** — the output, for A, B, C and D together with the channel its delay is referenced to.
- **SweepMode** — `None`, or `Delay in s` to sweep the delay of the output (only for A, B, C and D). In the delay
  sweep the trigger mode is set after each new delay, not already in the setup.
- **Waveform** — the output level: TTL, NIM or ECL with normal or inverted polarity, or `Variable` with the amplitude
  and offset given below.
- **Frequency in Hz / Period in s** — the rate of the internal trigger, 0.001 Hz to 1 MHz. It is only set when the
  trigger is `Internal`. The rate generator needs up to 2 s to settle to a new rate.
- **Amplitude in V / Offset in V** — only used with the waveform `Variable`. The amplitude is -4 V to 4 V (at least
  0.1 V in magnitude), and the output level including the offset must stay within -3 V and +4 V.
- **Delay in s** — the delay relative to the reference channel, in steps of 5 ps, below 1000 s. Must be 0 for T0, AB
  and CD.
- **Impedance** — the load the output drives: `50 Ohm` or `High-Z`.
- **Trigger** — `Internal`, `External` or `Single-Shot`. In the single-shot mode, every measurement point sends one
  trigger.

At the start of the run the instrument is reset to its default settings (`CL`); at the end the trigger mode is set to
single shot, so no further pulses are triggered.

## Outputs

- **Delay** in s — the delay read back from the instrument, only with the SweepMode `Delay in s`.

## Limitations

- The burst trigger mode, the external trigger level and slope and the burst settings are not offered in the GUI;
  `set_trigger_mode`, `set_trigger_slope` and `set_trigger_rate` set some of them from a script.
- The DG535 has no identification query, so the driver has no `get_identification`.

## Commands

In Instrument Control and in scripts the driver offers `clear_instrument`, `set_display_string`,
`clear_display_string`, `set_delay`, `get_delay`, `set_impedance`, `get_impedance`, `set_output_mode`,
`get_output_mode`, `set_output_amplitude`, `get_output_amplitude`, `set_output_offset`, `get_output_offset`,
`set_output_polarity`, `get_output_polarity`, `set_trigger_mode`, `get_trigger_mode`, `trigger_single`,
`set_trigger_rate`, `get_trigger_rate`, `set_trigger_slope` and `get_trigger_slope`. Channels are given by name
(`TI` for the trigger input, `T0`, `A`, `B`, `AB`, `C`, `D`, `CD`); modes, impedance, polarity and slope by the
instrument's integer codes as listed in the docstrings. `examples/example.py` shows their use with pysweepme.
