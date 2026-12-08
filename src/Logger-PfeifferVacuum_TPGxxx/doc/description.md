# Pfeiffer Vacuum TPGxxx

Logger driver for the Pfeiffer Vacuum MultiGauge controllers. It reads pressure and gauge status of up to six channels.

Supported models: TPG 251 A, TPG 252 A, TPG 256 A, TPG 361, TPG 362, TPG 366.

## Requirements

- Connection via COM (RS-232), 9600 baud.
- Manual of the TPG 256 A:
  [MultiGauge operating instructions](https://www.idealvac.com/files/ManualsII/Pfeiffer_MultiGauge256A_OpInstructions.pdf)

## Parameters

- **Use Channel 1** to **Use Channel 6**: read this channel. By default, only channel 1 is read. Select further
  channels according to the channels your controller provides.
- **Channel 1** to **Channel 6**: name of the channel, used as prefix of its variables.

## Measurement output

For each used channel:

| Variable | Unit |
|---|---|
| `<name>` pressure | mbar |
| `<name>` status | |

The status is one of `OK`, `Underrange`, `Overrange`, `Sensor error`, `Sensor off`, `No sensor` or
`Identification error`. The pressure is returned in the unit of the controller, which is mbar by default.
