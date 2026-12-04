# PREVAC TM13 / TM14

Logger driver for the PREVAC TM13 and TM14 thickness monitors. It reads the frequency of the quartz crystal and
calculates thickness, rate and crystal life from it.

## Requirements

- Connection via the COM port of the monitor (RS-232/RS-485), 57600 baud. The driver uses the default device address
  and logic group of the monitor.

## Parameters

- **TM14 sample rate in Hz**: 10, 4, 2, 1 or 0.5 Hz. Only the TM14 uses it; the TM13 measures at 1 Hz.
- **Material density in g/cm^3**, **Impedance ratio**: material constants for Sauerbrey's equation.
- **Tooling factor**: factor applied to the calculated thickness.
- **Max frequency in MHz**, **Min frequency in MHz**: frequencies of a fresh and a dead crystal, for the crystal life.

## Measurement output

| Variable | Unit |
|---|---|
| Frequency | Hz |
| Thickness | nm |
| Rate | A/s |
| XTAL life | % |

## Procedure

- Initialize: the frequency at the start is taken as initial frequency (thickness 0). The run stops if the initial
  frequency is 0, as the crystal head is then not connected.
- Each measurement reads the frequency once and calculates thickness (Sauerbrey's equation with the Z-match
  correction), rate (thickness change per time) and crystal life.
- The command `reset_thickness` takes the current frequency as new initial frequency.

## Limitations

- The driver reads single frequency values only and might fail if too many requests are sent.
- The device version is not read from the answer yet: the driver treats every monitor as TM13 and uses the 1 Hz
  standard rate. The sample rate setting is therefore not sent.
- Answers are read with a text read that strips trailing whitespace, so a frequency whose last byte is such a
  character can be cut. The checksum of answers is not checked, as some answers have none.
- `set_device_address`, `set_logic_group` and `detect_logic_group` are for setups with several devices on one bus.
  Use them with care: after a change the monitor does not answer to the default addresses anymore.
