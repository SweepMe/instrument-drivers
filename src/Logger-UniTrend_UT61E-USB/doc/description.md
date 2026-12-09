# Logger (UNI-T UT61E, USB)

**Module**: Logger

## Description

Reads the display of a UNI-T UT61E digital multimeter through its USB cable (HID). The driver uses `he2325u.dll`
by H. Haftmann, which is shipped in the `libs` folder of the driver.

**Needs the 32-bit SweepMe! 1.5.** `he2325u.dll` is a 32-bit library, and no 64-bit build of it is available, so the
driver cannot run in the 64-bit SweepMe! 1.6; there it stops at the start of a run with a message saying so.

## Usage

- Connect the multimeter with its USB cable and switch on its data output (RS232) on the multimeter.
- The driver opens the first cable that it finds; no port has to be selected.
- At every point the driver reads the next data packet of the multimeter and returns the displayed value with the
  range of the switch position applied.

## Returns

- **Value**: the displayed value in the unit of the switch position, e.g. V or Ohm.
- **Unit**: the unit of the switch position.
- **Display text**: the value with an SI prefix and the unit, e.g. `12.3450 mV`.
- **Coupling**: `AC`, `DC` or `-`.

## Limitations

- The switch positions Diode, °C, Beep, ADP and the second A position are not supported: the run stops with a
  message naming the switch position.
- If no complete data packet arrives within 1 s, the run stops with a message.
- Windows only, 32-bit SweepMe! 1.5 only.

## Commands

In Instrument Control the driver offers `list_devices`, `open_device`, `close_device`, `read_packet` and
`get_measurement`.
