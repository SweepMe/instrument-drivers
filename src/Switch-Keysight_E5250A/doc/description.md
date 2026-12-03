# Switch (Keysight E5250A)

**Module**: Switch

## Description

Closes channels of a Keysight (Agilent) E5250A low-leakage switch mainframe over GPIB. Each sweep value is a channel
list; all relays are opened before it is closed.

## Usage

- Enter colon- or comma-separated channels as the sweep value, e.g. `11011: 00211: 20311`.
- A channel has the format `niioo`: card number n, input port ii and output port oo, all decimal (Keysight E5250A
  User's Guide, Edition 12, page 106).
- Open means the relay is open (disconnected), no current flows. Closed means the relay is closed (connected).

## Parameters

- **Switch settling time in ms**: the wait after switching, in addition to the response time of the device under
  test (default 20 ms).

At the start of the run the instrument is reset and all relays are opened; at the end all relays are opened. A
channel list may contain digits, letters, commas, semicolons, colons and spaces; every channel must have five
characters. Semicolons are sent as commas.

## Returns

- **Channels**: the channel list that was set, as text.

## Known issues

When a SweepBox provides the sweep values, use colons or semicolons: the SweepBox splits its values at commas.

## Commands

In Instrument Control the driver offers `get_identification`, `get_operation_complete`, `reset`, `open_all`,
`close_channel`, `open_channel`, `get_closed_channels` and `check_channels`.
