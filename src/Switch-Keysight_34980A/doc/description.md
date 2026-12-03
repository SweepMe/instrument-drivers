# Switch (Keysight 34980A)

**Module**: Switch

## Description

Closes channels of the cards in a Keysight (Agilent) 34980A multifunction switch/measure unit over GPIB, USB or LAN.
Each sweep value is a channel list. Thanks to GRIP Molecular Technologies for the initial version of this driver.

## Usage

- Enter comma-separated channels as the sweep value, e.g. `1101, 1201, 1301`.
- With the closing function `route:close:exclusive`, the listed channels are closed and every other channel of the
  system is opened. With `route:close`, only the listed channels are closed and the others stay as they are.
- For typical matrix cards the channel format is `srcc`: slot, row, column (two digits). To connect row 3 to column 2
  on a card in slot 4, close channel `4302`. See the reference manual of your card.
- The analog backplane relay format is slot, 9, bank, backplane relay. To connect analog backplane 2 to a card in slot
  4, close channel `4912`. Cards without a bank use 1 as bank number.
- Open means the relay is open (disconnected), no current flows. Closed means the relay is closed (connected).

## Parameters

- **Switch settling time in ms**: the wait after switching, in addition to the response time of the device under
  test (default 4 ms: the 34931 card has latching electromechanical relays that switch in 4 ms).
- **Closed backplane relays**: comma-separated backplane relays that are closed together with every sweep value,
  e.g. `1911`.
- **Closing function**: `route:close:exclusive` or `route:close`, see above.

All channels are opened at the start and at the end of the run. A channel list may contain digits, letters (some
cards use them), commas, semicolons, colons and spaces; every channel must have four characters.

## Returns

- **Channels**: the channel list that was set, as text.

## Known issues

When a SweepBox provides the sweep values, use semicolons: the SweepBox splits its values at commas.

## Commands

In Instrument Control the driver offers `get_identification`, `open_all` and `close_channels`.
