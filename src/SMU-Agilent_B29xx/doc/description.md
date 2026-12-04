# SMU (Keysight/Agilent B2900 series)

**Module**: SMU

## Description

Sources voltage or current with one channel of a Keysight (formerly Agilent) B2900 series source measure unit and
returns the measured voltage and current. Besides DC output, it offers pulsed output with a number of pulses per
measurement point.

## Requirements

- The instrument is connected via **USB** or **GPIB**. Communication is handled by the SweepMe! port manager; no further
  libraries are needed.

## Usage

- The sweep value is the source level: a voltage in V for **SweepMode** `Voltage in V`, a current in A for
  `Current in A`.
- At the start of the run the instrument is reset, the beeper is switched off and the line frequency is set to 50 Hz.
- The measured quantity uses auto ranging (auto range mode "resolution"), the low terminal is grounded.
- For a DC measurement point, the source level is set and one `:MEAS?` returns voltage and current. The measurement is
  requested and read in the call phase, so several instances of the driver, e.g. one per channel, can share the
  instrument.
- At the end of the run the output is switched off and the integration time is set back to 1 NPLC; with 4-wire
  sensing, the instrument returns to 2-wire sensing.

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity. Sequences saved with the former labels
  `Voltage [V]` and `Current [A]` still work.
- **Channel**: `CH1` or `CH2`.
- **4wire**: 4-wire (remote) sensing if checked, else 2-wire.
- **Speed**: integration time in power line cycles (NPLC), from `Very fast (0.01)` to `Very slow (100)`.
- **Compliance**: the current limit in A while voltage is sourced, or the voltage limit in V while current is sourced.
- **CheckPulse**: pulsed output instead of DC output.
- **PulseOnTime**: pulse width in s, at least 1 ms, rounded to 1 µs. A measurement at 0.01 NPLC needs at least 200 µs
  at 50 Hz, and the measurement starts late in the pulse to allow for the long ramp-up times of high currents and
  voltages.
- **PulseDelay**: delay in s before the pulse, rounded to 1 µs. The measurement (acquire) delay is 500 µs plus the
  pulse delay.
- **PulseOffLevel**: source level during pulse-off (base level), in V or A like the sweep value.
- **PulseCount**: number of pulses per measurement point.

### Pulsed output

The pulse is set up as a sweep with the same start and stop value, which allows for several pulses: the source level
is armed in the apply phase and triggered in the measure phase. The call phase polls the operation condition register
every 0.5 s until transition and acquisition of the channel are finished, without a timeout (a stop of the run ends
the wait and returns NaN), then reads the first reading of the memory.

## Outputs

- **Voltage** in V and **Current** in A. With several pulses, the values of the first pulse.

## Limitations

- The driver checks the source level and the compliance against the limits of the instrument and stops the run
  beyond them:
  - DC: up to ±210 V and ±3.03 A; above ±6 V the current compliance is limited to ±1.515 A and above ±21 V to
    ±0.105 A; above ±0.105 A the voltage compliance is limited to ±21 V and above ±1.515 A to ±6 V.
  - Pulse: up to ±200 V and ±10.5 A; above ±6 V the current compliance is limited to ±1.515 A, above ±1.515 A the
    voltage compliance to ±6 V.
- The commands for 4-wire sensing (`SENS:REM`) and for the pulse shape, width and delay (`:FUNC`, `:PULS:WIDT`,
  `:PULS:DEL`) are sent without a channel number and therefore act on channel 1.
- The line frequency is always set to 50 Hz.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `set_beeper`, `set_line_frequency`,
`set_source_function`, `set_source_mode`, `set_sense_function`, `set_current_nplc`, `set_voltage_nplc`,
`set_current_compliance`, `set_voltage_compliance`, `set_current_measure_autorange`, `set_voltage_measure_autorange`,
`set_current_source_autorange`, `set_voltage_source_autorange`, `set_current_autorange_mode`, `set_four_wire`,
`set_source_shape`, `set_pulse_width`, `set_pulse_delay`, `set_sweep_points`, `set_continuous_trigger`,
`set_source_wait`, `set_sense_wait`, `set_transient_delay`, `set_acquire_delay`, `set_trigger_count`,
`disable_lan_triggers`, `set_trigger_source`, `set_trigger_timer`, `set_format_elements`,
`set_timer_count_auto_reset`, `set_low_terminal`, `set_output`, `set_output_protection`, `set_voltage`,
`set_current`, `set_voltage_start`, `set_voltage_stop`, `set_current_start`, `set_current_stop`, `initiate`,
`get_operation_condition`, `get_voltage_and_current` and `fetch_voltage_and_current`.
