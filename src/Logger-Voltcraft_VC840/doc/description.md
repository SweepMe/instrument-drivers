# Logger Voltcraft VC840

**Module**: Logger

Reads the display of a Voltcraft VC840 digital multimeter over its serial (RS-232) interface cable. The multimeter
sends its display continuously with the FS9721-LPx protocol of its display chip, so other multimeters using this
protocol can be read out as well.

## Requirements

- The RS-232 interface cable of the multimeter, or a USB-to-serial adapter with it. The cable receives the data
  optically and draws its power from the DTR line, which the driver switches on (RTS off).
- The RS-232 transmission switched on at the multimeter (the "RS232" symbol is shown on its display).

## Usage

1. Connect the cable, switch the multimeter on and enable its RS-232 transmission.
2. Add the Logger module, select this driver and the COM port of the cable.
3. Select the measurement function and range at the multimeter itself; the driver only reads the display.

The serial settings (2400 baud, timeout 3 s) are set by the driver.

## Parameters

The driver has no parameters besides the Port of the Logger module.

## Measurement Output

- **Value**: the displayed number, scaled by the prefix of the display (n, µ, m, k, M) to the base unit, e.g. 12.3 mV
  is returned as 0.0123. The sign is taken into account. The value is NaN if no reading is available, see Unit.
- **Unit**: the unit symbol of the display: `V`, `A`, `Ohm`, `F`, `Hz`, `°C`, `%`, or an empty string if none is
  shown. Instead of a unit it is
  - `overload` if the display shows an overload (`0.L`),
  - `error` if the digits of the display cannot be read as a number, e.g. while the multimeter changes its function,
  - `no value` if no complete display frame arrived within 2 s.

  If the multimeter sends nothing at all for the port timeout of 3 s (switched off, RS-232 transmission disabled),
  the run stops with a timeout error of the port.

## Communication commands

- `get_reading()`: read the next complete display frame and return the value and the unit as described above.

## Known limitations

- Changing the function or range of the multimeter during a measurement is not recommended and can lead to
  wrong values.
- The driver throws away frames that arrived before a reading. If fewer than one frame is waiting, the reading can
  start in the middle of a frame, and the segments of that partial frame are combined with the next complete frame,
  which can give a wrong value or `error`.
- Symbols such as AC/DC, Hold, Delta, Diode or the battery warning are not returned.
- A blank digit is not decoded: a display with a digit switched off is returned as `error`.
