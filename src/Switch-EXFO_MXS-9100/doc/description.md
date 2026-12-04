# Switch EXFO MXS-9100

This driver sets the optical paths of an EXFO MXS-9100 optical switch rackmount. The sweep value is a list of
input/output channel pairs; for each measurement point the driver connects every listed input channel to its output
channel.

---

### Requirements:

- The MXS-9100 is controlled over Ethernet. Its built-in Perle IOLAN device server passes the network connection to
  the RS-232 interface of the switch module. Configure the IP address of the device server as described in the user
  manual of the MXS-9100.
- Select the instrument as a **TCPIP** resource. The device server listens on TCP port 10001, e.g.
  `TCPIP0::192.168.1.10::10001::SOCKET`.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Select **SweepMode** `Channels` and enter the configurations as sweep values.
- One configuration connects an input channel to an output channel; input and output are separated by a space, e.g.
  `1 11`.
- Several configurations of one sweep value are separated by semicolons, e.g. `1 11;5 8`, and are set one after
  another. A colon works as a separator as well.
- With the SweepBox, the sweep values themselves are separated by commas, e.g. `1 11;5 8,2 3;4 7` sets `1 11;5 8` at
  the first point and `2 3;4 7` at the second.
- At the start of the run all input channels are parked (`*RST`): they are set to output channel 0, which has no
  optical continuity.
- After setting a sweep value, the driver writes the output channel of every input channel to the debug log, as the
  MXS-9100 has no display.
- A configuration that is not two numbers separated by a space stops the run with a message naming it.

---

### Parameters:

- **SweepMode**: `Channels`, the only mode.

---

### Measurement Output:

- **Channels**: the sweep value as it was set, e.g. `1 11;5 8`. It is plotted but not saved to the data file.

---

### Communication commands:

- `get_identification()`: the identification string (`*IDN?`).
- `get_operation_complete()`: waits for pending operations and returns `1` (`*OPC?`).
- `reset()`: parks all input channels (`*RST`).
- `connect_channels(input_channel, output_channel)`: sets an input channel to an output channel; output channel 0 is
  the park position.
- `close_channel(input_channel)`: parks an input channel.
- `open_channel(input_channel)`: restores a parked input channel to the output channel it had before.
- `get_state_channels()`: the output channel of every input channel, as a list of texts; 0 means parked.
- `check_input_channel(input_channel)`: the output channel of an input channel.
- `check_output_channel(output_channel)`: the input channel connected to an output channel.
- `get_switch_size()`: the dimensions of the rackmount, e.g. `(4, 1, 4)` for four 1x4 switches or `(16, 16)` for a
  3D matrix switch.

In earlier versions of the driver, the parameter of `close_channel` and `open_channel` was called `channel`.

---

### Known limitations:

- The driver sends and expects line feed (`\n`) as termination. The user manual of the MXS-9100 names carriage
  return; if the switch does not answer, check the termination settings of the device server.
- The driver does not check the channel numbers against the size of the rackmount. The switch refuses a channel it
  does not have.
- The step commands `ROUT<i>:SCAN:NEXT` and `ROUT<i>:SCAN:PREV`, the saved states (`*SAV`, `*RCL`) and the open state
  query `ROUT<i>:OPEN:STAT?` are not wrapped.
