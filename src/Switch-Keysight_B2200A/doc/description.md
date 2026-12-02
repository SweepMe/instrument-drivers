# Switch Keysight B2200A

This driver closes relays of a Keysight B2200A switching matrix. The sweep value is a list of channels; for each
measurement point the driver closes these channels and waits for the relays to settle.

---

### Requirements:

- The instrument must be connected via **GPIB** (factory address 22).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Select **SweepMode** `Channels` and enter the channels to close as sweep values.
- A channel has five digits: the card number (0 in the Auto Configuration mode), two digits for the input port
  (01 to 14) and two digits for the output port, e.g. `10101` or `01203`. In the Auto Configuration mode leading zeros
  may be left out (`101` is `00101`). See the section "Switch Control" of the B2200 User's Guide.
- Several channels of one sweep value are separated by semicolons, e.g. `11011; 12011; 13011`. A colon or a comma
  works as a separator as well; spaces are ignored. The driver sends them as one comma-separated channel list.
- At the start of the run the driver reads the identification into the debug log and resets the instrument (`*RST`),
  which opens all relays and selects the Auto Configuration mode with the Free connection rule.
- Channels closed at one point stay closed at the next: the driver only closes, it does not open the channels of the
  previous sweep value.
- At the end of the run (and whenever the module is left) all relays of all cards are opened.
- A sweep value with other characters than digits and separators stops the run with a message naming it.

---

### Parameters:

- **SweepMode**: `Channels`, the only mode.
- **Switch settling time in ms**: the time the driver waits after closing the channels, default 20 ms.

---

### Measurement Output:

- **Channels**: the sweep value as it was set, e.g. `11011; 12011`.

---

### Communication commands:

- `get_identification()`: the identification string (`*IDN?`).
- `reset_channels()`: resets the instrument (`*RST`), which opens all relays.
- `open_all()`: opens all relays of all cards (`:OPEN:CARD ALL`).
- `close_channel(channel_list)`, `open_channel(channel_list)`: close or open the channels of a comma-separated channel
  list such as `10101,10202`; a colon inside the list is a range, as the instrument defines it.
- `get_closed_channels()`: the closed channels in the Auto Configuration mode (card 0), e.g. `@10101,10202`.
- `check_channels(channel_list)`: `1` for each closed and `0` for each open channel of the list, e.g. `1,0`.

In earlier versions of the driver, the parameter of `close_channel` and `open_channel` was called `channels_to_close`
and `channels_to_open`, and the one of `check_channels` was called `channels`.

---

### Known limitations:

- With the SweepBox, the comma splits the sweep values, so it cannot separate the channels within one sweep value;
  use semicolons there.
- Ranges of channels (`10101:10103` on the instrument) cannot be given as a sweep value, because the driver reads the
  colon as a separator.
- The Normal Configuration mode, the connection rules, and the bias and ground modes are not set by the driver;
  `*RST` at the start of the run selects the Auto Configuration mode.
