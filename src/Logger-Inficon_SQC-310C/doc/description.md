# Inficon SQC-310C

Reads thickness, deposition rate and crystal life of up to four sensors of an Inficon SQC-310C deposition controller.
With a SQC-310, only sensor 1 and 2 can be read. The driver treats the instrument like a rate monitor and does not
support the deposition features.

## Requirements

- Connection via RS-232 (COM) with XON/XOFF flow control. The default baud rate is 19200; make sure the instrument
  uses it, or change it in the port manager of SweepMe!.

## Parameters

- **Reset thickness**: reset the thickness to zero at the start of the run.
- **Sensor1** to **Sensor4**: select the sensors that are read.

## Measurement Output

Per selected sensor `<n>`:

| Variable | Unit | Description |
|---|---|---|
| Thickness`<n>` | nm | thickness |
| Rate`<n>` | A/s | deposition rate in Å/s |
| Xtal`<n>` life | % | crystal life: 100 % = new, 0 % = dead; NaN if not available |

## Notes

- Checksums are not used: the driver sends the checksum characters as zero, which the controller ignores, and does
  not check the checksums of answers.
- The run stops with an error if the controller does not answer or rejects a request for thickness or rate.
- Setting tooling, density and z-factor is available as commands, but not used during a run.
