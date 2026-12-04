# Accurion ep4

Logger driver for the Accurion ep4 imaging ellipsometer. It triggers a measurement in the ep4 control software, waits
until it is finished, saves the result and returns the path of the result file, so that further scripts can process
the data.

## Requirements

- The ep4 control software with its remote interface. The driver connects over TCP/IP; the library `ipconnection.py`
  in the `libs` folder was provided by Accurion GmbH.

## Parameters

- **Port**: `<address>:<port>` of the ep4 software, default `127.0.0.1:55200` (localhost: SweepMe! runs on the computer
  of the ep4 software).
- **File suffix**: text added to the name of each result file. With the parameter syntax `{...}` the suffix can change
  for each variation of the sequencer.

## Measurement output

| Variable | Unit |
|---|---|
| File path | path of the renamed `.ds.dat` result file |

## Procedure

- Each measurement switches off the sample dialog prompt, starts a measurement and checks every second whether it is
  finished. If the run is stopped meanwhile, the driver stops waiting and returns an empty path.
- The result is saved, and its files `.ds.dat`, `.dsinfo.xml` and `.ds.png` are renamed with the file suffix.
