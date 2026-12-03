# HP 3457A Digital Multimeter

Reads one value per measurement point from an HP 3457A 6.5 digit multimeter in the selected mode. Over GPIB, a 7th
digit is available.

## Requirements

- Connection via GPIB. A VISA runtime with GPIB support must be installed.
- The driver sets `END 2` at the start of a run so that the 3457A terminates each reading with EOI, like a SCPI
  instrument.

## Parameters

- **RouteOut**: input terminals, `Front` or `Rear`.
- **Mode**: measurement function: DC/AC/AC+DC voltage and current, 2-wire and 4-wire resistance, frequency or
  period.
- **Resolution**: number of digits, 3 to 7. The 7th digit is read from the HIRES register of the instrument and added
  to the 6-digit reading; it needs an **NPLC** of 10 or 100, otherwise the run stops with an error. Note that the
  defaults (7 digits, fastest NPLC) do not fit together.
- **Range**: only `Auto`. Manual ranges are not supported, as the 3457A expects a numeric, function dependent range.
- **NPLC**: integration time in power line cycles, 0.0005 to 100.
- **Auto-Zero**: `On` or `Off`.
- **Display**: `Off` switches the display off during the run; it is switched on again at the end of the run.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| the selected **Mode**, e.g. Voltage DC | V, A, Ohm, Hz or s | the reading |

## Notes

- The NPLC setting has priority over the resolution: a short NPLC reduces the number of digits regardless of
  **Resolution**.
- The port timeout is 10 s, which is needed for 100 NPLC with auto-zero.
