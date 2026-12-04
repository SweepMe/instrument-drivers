# Switch (FTDI FTD2xx)

**Module**: Switch

## Description

Sends byte strings to FTDI boards such as the FT245R through the FTDI D2XX driver and returns the response. Each sweep
value is a command that is sent to the board.

## Requirements

The FTDI D2XX driver must be installed; it can be found at https://ftdichip.com/drivers/. The Python package `ftd2xx`
comes with the driver. The port list shows the serial numbers of the connected FTDI devices.

## Usage

- Choose the SweepMode `Command` and enter the commands to send as sweep values.
- With the encoding `HEX`, a command is written as hex digits, e.g. `0F A0` (spaces are ignored). With `ASCII`, the
  command text is sent as it is (UTF-8).
- Several driver instances with the same serial number share one connection to the board.

## Parameters

- **Encoding** — `HEX` or `ASCII`, used for the start, end and sweep commands. It is also shown as the unit of the
  response.
- **Start command** and **End command** — sent at the start (configure) and at the end (unconfigure) of the run;
  leave empty to send nothing.
- **Readout length** — the number of bytes to read after each command, for responses of a fixed length. 0 reads
  everything in the receive buffer.
- **Timeout in ms** — the read and write timeout.
- **Bit mode** — `Reset` is the standard mode. All eight pins are set as outputs (mask 0xFF).
- **Baud rate** — leave empty to keep the default baud rate of the device. In Asynchronous Bit Bang mode the clock
  is 16 times the baud rate.

## Returns

- **Response** — the bytes read after each command, decoded as text. Bytes that are no valid UTF-8 are returned as
  their Python representation, e.g. `b'\xff'`.

## Commands

In Instrument Control the driver offers `get_identification` (description and serial number of the board),
`set_timeouts`, `set_bit_mode`, `set_baud_rate`, `send_command`, `get_queue_status` and `read_response`.
