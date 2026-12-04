# Picard Industries USB-Filterwheel

Driver for the USB controlled filter wheel of Picard Industries with six positions, used with the Switch module.

## Requirements

- Windows. The driver uses the PiUsb DLL of Picard Industries, which comes with the driver in its `libs` folder
  (`PiUsb64.dll` for 64-bit Python, `PiUsb32.dll` for 32-bit Python).
- There is no port to select: enter the serial number of the filter wheel in the field **Port** in the format
  `SNxxx` (x = digit), e.g. `SN123`.

## Parameters

- **SweepMode**:
  - `Position` moves to the sweep value, 1 to 6.
  - `None` moves to **Filter position** once, as a convenience when there is no sweep (the same as a sweep with one
    value).
- **Port**: the serial number, see above.
- **Filter position**: position used with **SweepMode** `None`, 1 to 6.
- **Settle delay in ms**: waiting time after each move.
- **Home position**: position to move to at the end of the run; `None` stays at the last position.

## Measurement Output

| Variable | Unit |
|---|---|
| Position | # |

The position read back from the filter wheel after each move. It is plotted but not saved.

## Known issues

- The repeatability of the filter wheel position is not perfect. This comes from the hardware or the interface
  library and cannot be improved within this driver.
- The return code of a move is not checked; the position read back afterwards shows where the wheel is.

## Commands

The driver offers the commands `goto` and `get_filter_position`, e.g. for a CustomFunction script or pysweepme.
