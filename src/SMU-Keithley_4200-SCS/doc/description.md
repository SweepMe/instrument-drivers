# SMU Keithley 4200-SCS

This driver sources and measures with the SMU cards of the Keithley 4200-SCS parameter analyzer, and applies single
pulses with the channels of a pulse measure unit (PMU). It talks to the instrument either through KXCI (GPIB or LAN)
or through the LPTlib server application running on the 4200-SCS; the selected port decides which.

---

### Requirements:

The driver can be used in three ways:

- **KXCI**: start KXCI on the 4200-SCS and connect via GPIB or LAN. Communication is handled by the SweepMe! port
  manager.
- **LPTlib server**: run the LPTlib server application on the 4200-SCS, connect the PC via Ethernet and select the
  port `LPTlib via <IP address>`, optionally with the server port, e.g. `LPTlib via 192.168.0.10:8888` (default
  `8888`). The server and its manual can be found in the dashboard of sweep-me.net (https://sweep-me.net/dashboard,
  SweepMe! account required).
- **SweepMe! on the 4200-SCS**: the LPTlib server is needed as well; select `LPTlib via localhost` and set
  `IP = localhost` in `4200-Server.ini`. The driver offers this port when it finds `C:\s4200\sys\bin\lptlib.dll`.

No further libraries are needed; the client of the LPTlib server comes with the driver.

Pulse mode and the speed `Very fast` need the LPTlib server; custom speed needs KXCI. List sweeps work with both,
with the differences listed under "List mode via KXCI".

---

### Usage:

- At run start the driver resets the instrument once per port: with LPTlib it selects test station 1 and resets all
  instruments (`devint`); with KXCI it clears the buffer, selects the 4200A command set and user mode, enables the data
  ready service request and sets the resolution to 7 digits.
- Each point sources the sweep value and measures voltage and current. With KXCI, only the first reading after
  sourcing returns a fresh value of the measured quantity, so a point whose sweep value did not change sources it
  again before the hold time, not right before the reading, to keep the hold time effective.
- When the output is switched off, the channel forces 0 V (LPTlib) or is switched off (KXCI).

#### Compliance warning

In KXCI mode, the driver writes a warning to the Debug widget at every measurement point at which the SMU channel is
in compliance. A list sweep does not report compliance. To turn the warning off, set `WARN_ON_COMPLIANCE = False` at
the top of `main.py`.

#### Pulse mode

- Select a PMU channel (`PMU1 - CH1` or `PMU1 - CH2`) and activate pulse mode; it needs the LPTlib server.
- Each point applies one pulse with the sweep value as amplitude and returns the averages of the measured voltage and
  current within the measurement window.
- Several PMU channels can pulse together; the first channel starts the pulses of all.

#### List mode

- Set the sweep value to **List sweep** and choose a linearly or logarithmically spaced list, or a custom list.
- For fast measurements, use a fixed current range.
- Several SMU channels can be synchronized in list mode. Only one channel can run a list, while the others source a
  single voltage or current.
- If one channel runs a list, all other channels in the same branch return lists as well. Only the channel running the
  list returns the time stamps.
- The delay is either a single value (the delay in s between each sourcing step and the measurement) or a list of the
  same length as the list sweep, with an individual delay for each step.

#### List mode via KXCI

List sweeps also work via KXCI (GPIB or LAN). The driver then runs them in the KXCI system mode (commands `VL`/`IL`)
and switches back to user mode for the next branch. The differences to the LPTlib server:

- At most 4096 points per list.
- The delay is one value for all points, from 0 to 6.553 s. A list of delays is not supported.
- The hold time of SweepMe! does not settle the list values, as they are sourced only when the list sweep starts. Use
  the delay as the settling time of every point, including the first.
- All installed SMUs take part in a KXCI test: SMUs that are not used in the branch of the list sweep are switched off.
- At most 6 quantities are measured. With up to 3 channels, voltage and current of every channel are measured. With 4
  channels, the measured quantity of every channel (the current of a voltage source, the voltage of a current source)
  is measured, and the sourced quantity of some channels is returned as its set value.
- A current source with a `Fixed` range sources on that range, otherwise with auto range.
- If KXCI returns no time stamps for the list sweep, the time stamp variables are NaN and a warning is shown in the
  Debug widget.

---

### Parameters:

- **SweepMode**: `Voltage in V` or `Current in A`, the sourced quantity.
- **Channel**: `SMU1` to `SMU4`, `PMU1 - CH1` or `PMU1 - CH2`. A PMU channel needs pulse mode.
- **Speed**: the integration time, `Very fast` (0.01 PLC, LPTlib only), `Fast` (0.1 PLC), `Medium` (1 PLC), `Slow`
  (10 PLC) or `Custom` (KXCI only). Custom speed shows **Delay factor** (0 to 100), **Filter factor** (0 to 100) and
  **A/D aperture time** (0.01 to 10 PLC); see the manual of the instrument.
- **Compliance**: the current compliance in A when sourcing a voltage, the voltage compliance in V when sourcing a
  current.
- **Range**: the current measure range. `Auto`; `Fixed` with a range from 100 mA to 1 pA; or `Limited`, which sets the
  lowest current range the auto range uses, to save time. The voltage source range is always auto. With KXCI, a
  current source with a `Fixed` range also sources on that range, so that it does not drop to its lowest range at 0 A;
  a fixed range below 100 nA falls back to auto range.
- **Average**: must be 1, averaging is not supported. Repeat a point with a Loop module instead.
- Pulse mode: number of pulses, start and duration of the measurement window in % of the pulse, pulse width,
  period, delay (at least 20 ns), rise and fall time, and the load impedance.
- List mode: list type, start, end, step width or number of points, custom values, dual sweep and delay.

---

### Measurement Output:

- **Voltage**: voltage in V.
- **Current**: current in A.
- **Time stamp**: time stamps in s of the list values, only for the channel running a list sweep.
- **Time stamp zeroed**: the time stamps in s starting at 0, only for the channel running a list sweep.

In list mode all values are lists.

---

### Known limitations:

- KXCI: pulse mode and the speed `Very fast` are not supported. The status letter of a reading other than compliance
  (overflow, oscillation) is not reported.
- LPTlib: custom speed is not supported.
- Averaging is not supported.
- The commands offered in Instrument Control and to scripts are the KXCI commands; with the LPTlib server they raise an
  error.
- In pulse mode the source range, measure ranges and limits are fixed (10 V source range, 200 mA current range, 5 V and
  1 A limits).
