# SMU (iseg SHR)

**Module**: SMU

## Description

Controls one channel of an iseg SHR high-voltage source with integrated current measurement. The driver sources a
voltage or a current with a compliance, switches the polarity automatically or keeps it fixed, sets the ramp rate of
the channel and measures voltage and current at every point.

## Usage

- Connect the instrument via USB (COM port) or Ethernet (SOCKET port, SweepMe! 1.5.7.3 or newer). With Ethernet, the
  instrument's IP address must be in the same network as the SweepMe! PC.
- Choose the channel of the instrument under **Channel** (0 to 3). Every channel is one driver instance on the same
  port.
- At the start of the run the instrument is reset (`*RST`, which also resets the ramp rates of all channels) and the
  front panel is locked; it is released at the end of the run.
- The set value of each point is ramped with the configured ramp rate; the driver waits until the instrument reports
  that the ramp is finished (at most 30 s) before it measures.

## Requirements

- USB: the COM port of the instrument; the driver reads the echo the instrument sends back for every command.
- Ethernet: the raw socket of the instrument, e.g. `192.168.0.10:10001`.

## Parameters

- **SweepMode**: `Voltage in V` or `Current in A`.
- **Compliance**: the current limit in A in voltage mode, the voltage limit in V in current mode (default 0.004 A for
  the 2kV/4mA mode).
- **Mode**: the output mode, e.g. `2kV/4mA`, `4kV/3mA` or `6kV/2mA`. When a port is selected, the GUI asks the
  instrument for the modes the channel supports.
- **Polarity**: `Auto` sets the polarity by the sign of each set value; `Positive` or `Negative` keep the polarity
  fixed and refuse set values of the other sign. Changing the polarity switches the output off and on again and sets
  the voltage setpoint to 0 V; in current mode the compliance is set again afterwards.
- **Ramp rate**: the ramp speed of the channel, up and down, as a number with the unit `V/s` (voltage ramp) or `A/s`
  (current ramp), e.g. `50 V/s`.

## Outputs

- **Voltage** in V: the measured voltage.
- **Current** in A: the measured current.

## Limitations

- In current mode, currents below 20 µA are refused, because setting lower currents changes the voltage ramp rate.
- The firmware does not take negative currents; the sign of a current set value only selects the polarity.
- Averaging is not offered: the instrument sets the averaging of the digital filter for all channels at once, and
  changing it changes the voltage measurement mode.
- Ramp rates in %/s are not supported, as they set the ramp speed of all channels.

## Commands

The commands act on the channel selected in the GUI field **Channel**. In Instrument Control the driver offers
`get_identification`, `clear_event_status`, `reset`, `local_lockout`, `goto_local`, `set_local_lockout`,
`wait_for_operation_complete`, `voltage_on`, `voltage_off`, `set_output`, `voltage_is_on`, `set_voltage`,
`get_voltage_set`, `get_voltage`, `get_voltage_nominal`, `set_current`, `get_current_set`, `get_current`,
`set_output_polarity`, `get_output_polarity`, `set_polarity`, `set_output_mode`, `get_output_mode`,
`get_supported_output_modes`, `get_supported_voltage_modes`, `get_supported_current_modes`, `set_voltage_range`,
`set_voltage_ramp_up_speed`, `get_voltage_ramp_up_speed`, `set_voltage_ramp_down_speed`,
`get_voltage_ramp_down_speed`, `set_current_ramp_up_speed`, `get_current_ramp_up_speed`,
`set_current_ramp_down_speed`, `get_current_ramp_down_speed`, `get_channel_status_register` and
`get_channel_status`. The further commands of the iseg command set in `libraries/libs_common/shr.py` stay callable
from scripts.
