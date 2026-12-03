# Inficon SQM-160

Reads thickness, deposition rate and crystal life of up to six quartz crystal sensors of an Inficon SQM-160
rate/thickness monitor.

The initial version of this driver was contributed by Shayan Miri A. S.

## Requirements

- Connection via RS-232 (COM) at 115200 baud with XON/XOFF flow control.

## Parameters

- **Reset thickness**: reset the thickness to zero at the start of the run.
- **Sensor1** to **Sensor6**: select the sensors that are read.

## Measurement Output

Per selected sensor `<n>`:

| Variable | Unit | Description |
|---|---|---|
| Thickness`<n>` | nm | thickness |
| Rate`<n>` | A/s | deposition rate in Å/s |
| Xtal`<n>` life | % | used life of the crystal; NaN if the monitor rejects the request |

## Notes

- The driver uses the framed protocol of the monitor (sync character, length character and CRC). The CRC of answers
  is not checked.
- The run stops with an error if the monitor does not answer or rejects a request for thickness or rate.
