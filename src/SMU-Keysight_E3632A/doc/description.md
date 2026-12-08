# HP/Agilent/Keysight E3632A

Sweeps the output voltage of an HP/Agilent/Keysight E3632A single output DC power supply and measures voltage and
current at each point.

## Requirements

- Connection via GPIB or RS-232 (COM). The COM port has not been tested.

## Parameters

- **SweepMode**: only `Voltage in V`.
- **RouteOut**: only `Front`.
- **Compliance**: current limit in A, at most 7.21 A in the 15 V range and 4.12 A in the 30 V range.
- **RangeVoltage**: output range, `15 V / 7 A` or `30 V / 4 A`.
- **Average**: number of voltage and current readings averaged per point, at least 1.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Voltage | V | measured output voltage |
| Current | A | measured output current |

## Notes

- At the start of a run the instrument is reset (`*RST`) and its display is switched off; the display is switched on
  again at the end of the run.
- The overvoltage protection is set to 32 V and the overcurrent protection to 7.5 A, the defaults of the instrument.
- A voltage above 15.45 V with a current limit above 4.12 A stops the run with an error.
- The voltage is set to its minimum at the start and at the end of the run.
- Calibration commands are not implemented.
