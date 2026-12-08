# SMU (Keithley 236)

**Module**: SMU

## Description

Controls a Keithley 236 source measure unit over GPIB with its device-dependent commands (DDC). The models 237 (high
voltage, 1100 V range) and 238 (high current, 1 A range) share the command set; the driver reads the model at the
start of the run and refuses a range the connected model does not have.

## Usage

- Choose the SweepMode `Voltage in V` or `Current in A` and set the compliance, in A when sourcing a voltage and in V
  when sourcing a current.
- At the start of the run, the driver reads the model (`U0`) and restores the factory defaults of the instrument
  (`J0`). At the end of the run, it switches back to local sensing.
- In DC mode, every sweep value is applied as DC level. In pulse mode (`CheckPulse`), the `PulseOffLevel` is applied
  as bias level and every sweep value as one pulse on top of it.

## Requirements

- A GPIB adapter that is listed in VISA. Every command is terminated with `X` (execute), which the driver appends
  itself.

## Parameters

- **Speed** — integration time: `Fast` 416 us, `Medium` 4 ms, `Slow` 20 ms (one 50 Hz line cycle).
- **Average** — the instrument filter averages 1, 2, 4, 8, 16 or 32 readings. Other numbers up to 45 are rounded to
  the nearest of these on a logarithmic scale (e.g. 10 to 8); larger numbers are refused.
- **4wire** — remote (4-wire) sensing.
- **Compliance** — the current limit when sourcing a voltage, the voltage limit when sourcing a current. With a fixed
  measuring range, the compliance must not be higher than the range.
- **Sourcing Range** / **Measuring Range** — `Auto` or a fixed range. An entry names the current range and, where
  there is one, the voltage range of the same range code: `1 uA | (1100 V 237 only)` is the 1 uA current range on all
  models and the 1100 V voltage range on the 237 only; `1A (238 only)` is a current range of the 238. When sourcing a
  current, the measuring range must be `Auto` or one of the four ranges with a voltage.
- **Range Validity Check** — if enabled, the run stops when the instrument reports the warning "Value Out of Range",
  i.e. it could not apply the sweep value within the sourcing range.
- **Pulse Timing Check** — in pulse mode, if enabled, the run stops when the instrument reports the warning "Pulse
  Times Not Met".
- **CheckPulse** — pulse mode, with one pulse of **PulseOnTime** in s per sweep value, followed by **PulseOffTime**
  in s at the **PulseOffLevel**. The times are sent in whole ms (truncated), from 0 to 65 s. Pulse mode needs fixed
  sourcing and measuring ranges.
- **RouteOut** — only `Rear`.

## Outputs

- **Voltage** in V
- **Current** in A

## Limitations

- Several pulses per sweep value (`PulseCount`) are not supported.

## Commands

In Instrument Control the driver offers the commands it uses in a run: `get_identification` (`U0`), `reset` (`J0`,
factory defaults), `set_source_and_function` (`F`), `set_output_data_format` (`G`), `set_trigger_configuration`
(`T`), `set_compliance` (`L`), `set_integration_time` (`S`), `set_remote_sense` (`O`), `set_filter` (`P`),
`set_trigger_control` (`R`), `set_output` (`N`, operate or standby), `set_bias` (`B`), `set_pulsed_sweep` (`Q3`),
`trigger` (`H0`), `fetch_voltage_and_current` (reads the result of the last trigger) and `get_warning_status`
(`U9`). They take the instrument's numeric codes as given in the instrument manual; `set_compliance`, `set_bias` and
`set_pulsed_sweep` take the level in A or V depending on the source set with `set_source_and_function`.
