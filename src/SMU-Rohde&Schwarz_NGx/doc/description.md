# SMU Rohde & Schwarz NGx

This driver controls one output of a Rohde & Schwarz NGx power supply or source measure unit (NGE, NGL, NGM, NGP,
NGU) as an SMU: it sources a voltage or a current, limits the other quantity, and measures voltage and current at
every point.

---

### Requirements:

- The instrument must be connected via **COM**, **USBTMC**, **GPIB** or **TCPIP** (VXI-11 `...::INSTR` or raw
  socket `...::5025::SOCKET`).
- For USB, the USB protocol must be set to TMC at the front panel: "USB Class" in the "Network Connections" dialog.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- At the start of a run, the driver reads `*IDN?` to know the model and resets the instrument (`*RST`).
- When the module starts, the driver sets the measurement ranges, the limit of the quantity that is not swept, the
  swept quantity to 0 and, on the NGU, the integration time. It then arms the output (`OUTP:SEL 1`) and switches the
  output generation on (`OUTP:GEN 1`).
- At every point, the new sweep value is set and voltage and current are measured at once (`READ?`).
- At the end, the output generation is switched off, the output disarmed, the swept quantity set to 0 and the
  front panel unlocked.
- To use 4-wire sensing, connect the sense terminals of the instrument to your circuit; the instrument then switches
  to 4-wire mode by itself.
- An output delivers only when it is armed (`set_output_on`) and the output generation is on (`set_generation_on`).
  The output generation acts on every armed output at once, so switching it off in one SweepMe! module also stops the
  other channels of the same instrument.

---

### Channels:

The instrument keeps the selected output (`INST:OUT<n>`), and every command acts on the output selected last. Each
command of the driver therefore takes its `channel`, and the driver selects the output only when it differs from the
one selected last. Several modules or scripts on one instrument share that knowledge through the port.

- The default channel is 1. The rear terminal also works with this channel.
- The NGU series has one output: channel 1 is the only channel there, and the driver sends no `INST:OUT` to it.
- A change made at the front panel, or a raw `INST:OUT` sent past the driver, is not noticed: the next command may
  then act on the wrong output. `reset_instrument` makes the driver select again.
- `set_channel(channel)` is kept for existing scripts, but is no longer needed.

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`. The variants `(with wait)` wait 0.5 s after each new value, so the
  value can settle before other channels are changed.
- **Channel**: the output, `1` or `2`.
- **Compliance**: the limit of the quantity that is not swept, in A when sweeping voltage and in V when sweeping
  current. The driver switches the safety limits on and sets the upper limit (`CURR:ALIM` or `VOLT:ALIM`). It must not
  be negative.
- **Range** and **RangeVoltage**: the current and voltage measurement ranges, or `Auto` for the autorange. Each series
  has its own; choose one your instrument has:

  | Series | Voltage ranges | Current ranges |
  |---|---|---|
  | NGU | 20 V, 6 V | 10 A, 3 A, 100 mA, 10 mA, 1 mA, 10 µA |
  | NGL, NGM | 20 V, 5 V | 10 A, 1 A, 100 mA, 10 mA |

  The ranges of the NGE and NGP series are not checked yet. In scripts and Instrument Control, `set_voltage_range`
  and `set_current_range` take any value in V or A, and the instrument decides which range it uses;
  `set_voltage_autorange` and `set_current_autorange` switch the autorange on or off.
- **Speed**: the integration time in power line cycles (NPLC) on the NGU series (0, 5, 10, 50 and 100 from
  `Very fast` to `Very slow`). The other series have no NPLC command, so Speed has no effect there.

---

### Measurement Output:

- **Voltage**: the measured voltage of the output, in V.
- **Current**: the measured current of the output, in A.

---

### Known limitations:

- **RouteOut** offers `Front` only; the rear terminal works with the same channel.
- The ranges of the NGE and NGP series are not known to the driver; a range the instrument does not have is refused by
  the instrument.
