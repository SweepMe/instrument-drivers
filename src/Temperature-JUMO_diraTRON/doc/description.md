# Temperature (JUMO diraTRON)

**Module**: Temperature

## Description

This driver supports **JUMO diraTRON 104/108/116/132** temperature controllers via **Modbus RTU** over a serial COM
interface. It reads the actual temperature, the setpoint, the control deviation and the output level, and it sets the
controller setpoint or the manual output level from SweepMe!.

## Usage

- **SweepMode `None`**: the driver only reads and logs the process values.
- **SweepMode `Temperature in °C`**: each sweep value is written as setpoint (setpoint value 1) of the controller.
- **SweepMode `Output in %`**: the controller is switched to manual mode at the start of the run, each sweep value is
  written as manual output level, and the controller returns to automatic mode at the end of the run.

## Requirements

- Interface: **COM (Modbus RTU)**, 38400 baud, 8 data bits, no parity, 1 stop bit, timeout 1 s. Set the same values in
  the interface settings of the controller.

## Parameters

- **Channel**: the Modbus device address of the controller (1 to 254), as set on the controller. Several controllers
  on one RS485 bus are addressed by their device address.

## Outputs

- **Temperature** (`°C`): the controller actual value
- **Setpoint** (`°C`): the controller setpoint value
- **Deviation** (`K`): the control deviation
- **Output Level** (`%`): the output level display

## Limitations

- Float values are exchanged in the word-swapped byte order of the diraTRON.
- The CRC of the replies is not checked. A Modbus error reply of the controller (e.g. a write-protected value) stops
  the run with the error code.

## Commands

In Instrument Control the driver offers `get_process_values`, `set_setpoint`, `set_output_percent` and
`set_manual_mode`. Each takes the Modbus device address of the controller as `channel`.
