# SMU Keithley 6430

This driver uses the Keithley 6430 Sub-Femtoamp Remote SourceMeter as a voltage or current source that measures
voltage and current at every point of a sweep. Each reading is stored in the instrument's buffer and read back only
once it has been stored, so that a reading always belongs to the source level of its own point. Alternatively, the
instrument runs a whole sweep or list of levels by itself.

---

### Requirements:

- The driver offers the port types **COM** (RS-232), **GPIB** and **TCPIP**. No further libraries are needed;
  communication is handled by the SweepMe! port manager.
- Enable remote control at the instrument.
- RS-232: set MENU → COMMUNICATION → RS-232 → TERMINATOR to `<CR>`. The driver reads until `<CR>`; with `<LF>` every
  read runs into the port timeout instead, which silently slows the measurement down. The terminator cannot be read
  or set over SCPI. The baud rate of the instrument must match the one of the port in SweepMe! (default 9600).
- The current ranges from 1 pA to 100 nA need the Remote PreAmp. Without it, the lowest current range is 1 µA.

---

### Usage:

- Choose the source with **SweepMode**: `Voltage in V` sources voltage and measures current, `Current in A` sources
  current and measures voltage, `None` only measures. Voltage and current are measured in every case.
- At the start of the run, the instrument is reset (`*RST`), its error queue is cleared, the output is switched off
  and the beeper is switched off.
- On entering the branch, the driver sets the source function, the compliance, the measurement range, the source
  delay, the integration time, the filters and a buffer for one reading, and switches the output on.
- At every point, the driver sets the new level, waits until the instrument has applied it, starts one
  source-delay-measure cycle that stores its reading in the buffer, waits until the reading is stored and reads it.
  The wait scales with the source delay and the integration time (at least 60 s), because autoranging repeats the
  whole cycle once per range it steps through.
- **List sweep**: select `List sweep` as the sweep value. The instrument then runs the whole sweep or list by itself
  at one point of the sequencer, and the driver returns the readings as arrays together with their time stamps.
- When the branch is left, the output is switched off (`:SOURce1:CLEar:IMMediate`).
- Overflow readings (±9.91e37) are returned as `nan`. Over range, compliance, range compliance and over voltage
  protection are printed to the Debug widget (F2).

---

### Parameters:

- **SweepMode**: `None`, `Voltage in V` or `Current in A`.
- **Compliance**: the current limit in A while sourcing voltage, or the voltage limit in V while sourcing current.
- **Range**: only shown for `Voltage in V`. The current measurement range:
  - `Auto` autoranges across all ranges from 1 pA to 100 mA.
  - `Auto - Limited <range>` autoranges, but never switches below `<range>`.
  - A plain range from `100 mA` to `1 pA` fixes the measurement range.
- **RangeVoltage**: only shown for `Current in A`. The voltage measurement range: `Auto`, `200 V`, `20 V`, `2 V` or
  `200 mV`.
- **Speed**: the integration time, `Fast` = 0.01, `Medium` = 0.1, `Slow` = 1 and `Very Slow` = 10 power line cycles.
  The instrument uses one integration time for all functions.
- **Average**: 1 to 100 conversions that the repeat filter averages into one reading; 1 switches the filter off.
- **Source delay in s**: the time the instrument waits after applying a new source level before it measures, `Auto`
  or 0 to 999.9999 s. `Auto` lets the instrument choose the delay from the active current range.
- List sweep fields of the SMU module: the type (`Sweep` with start, end and step width or number of points, or
  `Custom` with up to 100 comma-separated levels), the hold time (trigger delay before each point) and the delay time
  (source delay of each point).

---

### Measurement Output:

| Variable | Unit | Description |
|---|---|---|
| Voltage | V | measured voltage |
| Current | A | measured current |
| Timestamp | s | only with `List sweep`: time stamp of each reading of the instrument |

With `List sweep`, all variables are arrays with one value per sweep point, which SweepMe! writes to a separate file
per measurement point.

---

### Note on filters:

The driver switches off the auto, median and moving filters of the instrument and averages with the repeat filter
only (**Average**). After `*RST`, the auto filter is on and runs a median filter on the pA ranges. In fixed source mode
a new source level does not reset the filter stacks, so the median returned the reading of the previous point: the
first point after a range change was measured twice and the following points lagged one step behind until the next
range change. The repeat filter averages only conversions of the present reading, which is what a sweep needs.

Compared to the auto filter, readings on the pA ranges are averaged less. Use **Average**, a slower **Speed** or a
longer **Source delay in s** where the noise matters.

---

### Known limitations:

- In Source V the current measurement range also limits the current the source can deliver, to 105 % of the range
  (range compliance), and autoranging moves one range per reading. With capacitive samples or currents that rise
  steeply between points, the source can then not reach its level within the source delay: the measured voltage
  differs from the set one, and the Debug widget may report "In range compliance". Use `Auto - Limited <range>` or a
  fixed range that covers the largest current, and a fixed source delay. A point whose measured voltage differs from
  the set one is not valid.
- `Auto` source delay can be too short on the pA ranges for capacitive samples. A fixed delay of 1 s to 5 s gives
  settled readings there.
- On the pA ranges, every range change costs a full source-delay-measure cycle, so a point can take several times
  the source delay.
- With `List sweep`, a hold time of 0 sends `:TRIGger:DELay AUTO`, which the manual does not list; use a hold time
  above 0.
- A custom list holds at most 100 levels.

---

### Communication commands:

The driver declares its commands for scripts with pysweepme and for Instrument Control, among them
`get_identification`, `set_output`, `set_voltage`, `set_current`, `set_compliance_current`, `set_compliance_voltage`,
`set_current_measure_range`, `set_measurement_speed`, `set_source_delay`, the filter and buffer commands, and
`measure_voltage`, `measure_current` and `measure_resistance`. The `measure_` commands use `:MEASure?`, which
reconfigures the measurement and switches the output on.
