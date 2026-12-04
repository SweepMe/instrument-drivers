# RS PRO RSPD3303C

Driver for the RS PRO RSPD3303C programmable two channel DC power supply, used with the SMU module.

## Requirements

- Connection via USB (USBTMC/VISA). A VISA runtime, e.g. NI-VISA, must be installed.

## Parameters

- **SweepMode**: `Voltage in V` sweeps the voltage of the channel, `Current in A` sweeps the current.
- **Channel**: `CH1` or `CH2`.
- **RouteOut**: only `Front`.
- **Compliance**: current limit in A when sweeping voltage, voltage limit in V when sweeping current.

## Behaviour

- At the start, the identification is read and the output mode is set to independent channels. The series and
  parallel modes are not used with the SMU module.
- During configuration, the sweep value is set to 0 and the compliance is set as limit. At the end, the sweep value
  is set back to 0.
- Voltage and current are sent with three decimal places.
- The power supply needs a short pause between commands; the driver waits 20 ms before each write and before each
  read.

## Measurement Output

| Variable | Unit |
|---|---|
| Voltage | V |
| Current | A |

Both values are the measured output values of the selected channel.

## Commands

The driver offers the commands `set_channel`, `get_channel`, `set_voltage`, `get_voltage`, `set_current`,
`get_current`, `set_output_on`, `set_output_off`, `set_output_mode`, `save_state`, `load_state`, `get_error`,
`get_version`, `get_status` and `get_identification`, e.g. for a CustomFunction script or pysweepme.
