# Switch (Keithley 707A)

**Module**: Switch

## Description

Controls the crosspoint relays of a Keithley 707A switching matrix over GPIB. Each sweep value is a set of
crosspoints that are closed; all other crosspoints are opened before.

## Usage

- Choose the SweepMode `Channels` and enter comma or semicolon separated crosspoints to close, e.g. `A1,A4,C12` or
  `C3;D4`.
- Open means the relay is open (disconnected), no current flows. Closed means the relay is closed (connected).
- All crosspoints are opened before a new value is set, at the start of the branch and at its end.
- The 707A takes at most 25 crosspoints per command; longer lists are sent in bundles of 25.

## Returns

- **Channels** — the crosspoints that were set, as text.

## Known issues

When a SweepBox provides the sweep values, use semicolons: the SweepBox splits its values at commas.

## Commands

In Instrument Control the driver offers `set_trigger_on_x`, `open_all_crosspoints`, `close_crosspoints_by_string`,
`open_crosspoint`, `close_crosspoint` (row letter and column number), `set_settling_time` (in ms) and
`get_current_state`, which returns the raw matrix state (U2,0X) after the data format was set with the G command.
