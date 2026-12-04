# HP 3456A Digital Voltmeter

Reads one value per measurement point from an HP 3456A 6.5 digit voltmeter and ohmmeter.

## Requirements

- Connection via GPIB. A VISA runtime with GPIB support must be installed.

## Parameters

- **Mode**: DC, AC or AC+DC voltage, 2-wire or 4-wire resistance, and offset-compensated (O.C.) 2-wire or 4-wire
  resistance.
- **Resolution**: number of digits, 3 to 6.
- **Range**: `Auto` or a fixed range from 100 mV / 0.1 kOhm to 1 GOhm. The ranges 10 MOhm to 1 GOhm are only possible
  in resistance modes.
- **NPLC**: integration time in power line cycles, 0.01 to 100.
- **Auto-Zero**: `On` doubles the measurement time.
- **Filter**: AC ripple filter, only in voltage modes.
- **Trigger Source**: `INT` triggers each reading from SweepMe!; `EXT` waits for an external trigger.
- **Display**: `Off` shows slashes instead of readings during the run; the display is switched on again at the end.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| the selected **Mode**, e.g. Voltage DC | V or Ohm | the reading |

## Notes

- At the start of a run the instrument is reset with the home command `H`.
- At the end of the run the trigger is set back to internal, so that the instrument triggers itself again.
- The port timeout is 10 s, which is needed for 100 NPLC.
