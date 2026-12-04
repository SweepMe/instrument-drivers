# Switch (Keithley 707B)

**Module**: Switch

## Description

Controls the relays of a Keithley 707B switching matrix over GPIB or LAN (TSP commands). Each sweep value is a channel
list that is closed; all other channels are opened before. Thanks to GRIP Molecular Technologies for the initial
version of this driver.

## Usage

- Choose the SweepMode `Channels` and enter the channels to close, e.g. `1101; 1201; 1301`. The channel specifiers of
  the matrix cards are described in the 707B user manual (707B-901-01 Rev. B, January 2015, page 152).
- Only certain cards have a bank. For cards without a bank, use 1 as the bank number.
- Open means the relay is open (disconnected), no current flows. Closed means the relay is closed (connected).
- A channel list may contain digits, letters (some cards use them), commas, semicolons, colons and spaces.

## Parameters

- **Switch settling time in ms** — the wait after every switching before the measurement continues (default 20 ms;
  the 3730 latching electromechanical relays switch in 4 ms).

At the start of the run all channels are opened and reset and the error and data queues are cleared; at the end the
queues are cleared and all channels are opened.

## Returns

- **Channels** — the channel list that was set, as text.

## Known issues

When a SweepBox provides the sweep values, use semicolons: the SweepBox splits its values at commas.

## Commands

In Instrument Control the driver offers `get_identification`, `get_operation_complete`, `open_all`,
`exclusiveclose_channel`, `open_channel`, `get_closed_channels`, `check_channels`, `reset_channels`,
`clear_errorqueue`, `clear_dataqueue` and `beep`.
