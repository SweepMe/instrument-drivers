# TDK-Lambda Genesys

Driver for the TDK-Lambda Genesys series of programmable DC power supplies, used with the SMU module.

## Requirements

- Connection via the RS-232 or RS-485 interface of the power supply, i.e. a COM port of an RS-232 or RS-485
  adapter. The port uses 9600 baud (factory default) and `CR` as termination.

## Parameters

- **SweepMode**:
  - `Voltage in V` sweeps the voltage, `Current in A` sweeps the current.
  - `Manual control` only measures: the power supply stays in local mode, and the driver neither sets values nor
    switches the output.
- **Channel**: the address of the power supply on the bus, 1 to 30. The default address of the power supply is 6.
  Several power supplies can be used on the same COM port with different addresses; the driver sends `ADR` only
  when another address was used last.
- **RouteOut**: only `Rear`.
- **Compliance**: current limit in A when sweeping voltage, voltage limit in V when sweeping current.

## Behaviour

- At the start, identification and serial number are read and the power supply is set to remote mode.
- During configuration, the compliance is set as limit and the sweep value is set to 0.
- At every point, the output is switched on again if it is off. This is needed if the power supply is operated with
  an interlock: after the interlock is closed again, the output would otherwise stay off.
- Voltage and current are sent with four decimal places.
- At the end, the power supply stays in remote mode.

## Measurement Output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |

Both values are the measured output values.

## Commands

The driver offers the commands `set_voltage`, `get_measured_voltage`, `set_current`, `get_measured_current`,
`set_output`, `get_output`, `set_output_on`, `set_output_off`, `set_remote_mode`, `get_remote_mode`, `get_status`,
`get_identification` and `get_serial_number`, e.g. for a CustomFunction script or pysweepme. `get_status` returns
measured and programmed voltage and current with one query.
