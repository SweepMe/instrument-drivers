# Keithley 3706A switch matrix

This driver controls the switch matrix of the Keithley 3706A system switch. The sweep value is the channel or channel
list to close. To use the multimeter of the 3706A, use the driver Logger-Keithley_3706A.

## Requirements

- Connection via GPIB, USB or TCPIP. The instrument is programmed with TSP commands.

## Parameters

- **SweepMode**: `Channels`; the sweep value is a channel or a comma-separated channel list, e.g. `1101, 1201, 1301`.
- **Switch settling time in ms**: the time to wait after switching. Choose it after the relays of your card, plus any
  response time of your device under test. For example, the 3730 card has latching electromechanical relays with a
  switching time of 4 ms, the 3731 card high-speed reed relays with 1 ms.
- **Closed backplane relays**: a comma-separated list of analog backplane relays that are closed together with each
  sweep value, e.g. `1911`.
- **Closing function**:
  - `exclusiveclose` sends `channel.exclusiveclose(channel_list)`: closes the listed channels and opens every other
    channel of the system.
  - `exclusiveslotclose` sends `channel.exclusiveslotclose(channel_list)`: closes the listed channels and opens only
    the other channels of the slots used in the channel list (a slot is one card in the system).

## Channel format

- Matrix cards: slot, row, two-digit column. To connect row 3 to column 2 of a card in slot 4, close channel `4302`.
  See the reference manual of your card for details.
- Analog backplane relays: slot, `9`, bank, backplane relay. To connect analog backplane 2 to a card in slot 4, close
  channel `4912`. For cards without a bank, use `1` as bank number.
- Every channel has four characters; channels can be separated by `,`, `;` or `:`. Other characters than digits,
  letters, these separators and spaces are refused.
- Open means the relay is open, no current flows. Closed means the relay is closed and current flows.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Channels | # | the closed channels, as given by the sweep value |

## Lifecycle

- At the start and the end of the run, all channels are opened.
- For each sweep value, the channels are closed with the selected closing function, then the driver waits the switch
  settling time.

## Known limitations

- With a SweepBox as sweep value, comma-separated channel lists cannot be used, because the SweepBox splits its values
  at the comma.

## Contribution

We like to thank GRIP Molecular Technologies, Inc/John Myers-Bangsund, Ph.D. for providing the initial version of this
driver.
