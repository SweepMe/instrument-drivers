# SMU Agilent B1500

This driver controls the source measure unit channels of the Agilent B1500A semiconductor parameter analyzer. Each
channel sources a voltage or a current and measures voltage and current, either as single measurements or as a
staircase list sweep that runs on several channels synchronously.

---

### Requirements:

- Keysight IO Suite on the PC running SweepMe!. Keysight IO Suite 2025 is incompatible; the driver has been tested
  with Keysight IO Suite 2023 Update 1.
- The helper application `Start EasyExpert` must be running on the instrument. Minimize IO Control and close any
  active EasyExpert GUI instances to avoid resource conflicts.
- Connection by GPIB or USB.

---

### Usage:

- Add one SMU module per channel. All modules with the same port share the instrument: the first one resets it
  (`*RST`) and sends the common settings once (buffer clear, auto-zero off, output format).
- Each channel is switched on (`CN`) at the start of its branch and set to 0 V or 0 A with the compliance and range,
  and switched off (`DZ`, `CL`) when the branch is left.
- Single measurement: each new sweep value is forced (`DV` or `DI`), then current and voltage are measured with spot
  measurements (`TI`, `TV`).
- List sweep: select "List sweep" as sweep value. The first channel of the branch with a list sweep becomes the list
  master: it sets up a staircase sweep (`WV`), the timing (`WT`), time stamps (`TSC`) and the automatic abort (`WM`),
  starts the sweep (`XE`) and reads the data of all channels.
  - Further channels in the same branch follow the list master. A channel with its own list sweep adds a synchronous
    sweep source (`WSV`) with its start and end values; a channel with a single sweep value keeps that value for all
    points of the list (start = end = value).
  - All channels of a list sweep need the same number of points, hold time and delay time.
  - The returned source values are the programmed list values, not measured ones.
  - Time stamps are given relative to the first time stamp of the list master.
- The port timeout is 30 s. For longer list sweeps, create a custom driver version with a larger timeout in
  `self.port_properties`.

---

### Parameters:

- **Sweep mode**: Voltage in V or Current in A, the sourced quantity.
- **Channel**: CH1 to CH6, the channel number of the instrument.
- **Route out**: Rear (no other choice).
- **Speed/Integration**: the A/D converter and its integration time:
  - Fast: high-speed ADC, 0.1 PLC.
  - Medium: high-resolution ADC, 1 PLC.
  - Slow: high-resolution ADC, 10 PLC.
- **Current range**: Auto or a limited auto range from 1 pA to 1 A; it is the current output range when sourcing
  current and the current compliance range when sourcing voltage. The voltage range is always auto.
- **Compliance in A or V**: the current compliance in A when sourcing voltage, the voltage compliance in V when sourcing
  current.
- **Average**: number of averaging samples of the A/D converter, 1 to 1023, or -1 to -100 for the number of power line
  cycles.
- **List sweep** (sweep value "List sweep"):
  - **Type**: Sweep (no other choice).
  - **Start value**, **End value**: the start and end value of the list in V or A.
  - **Points (lin.)** or **Points (log.)**: the number of points, 1 to 1001, linear or logarithmic.
  - **dual sweep**: sweep back from the end to the start value.
  - **Hold time in s**: time between forcing a point and starting its measurement, 0 to 655.35 s.
  - **Delay time in s**: time between starting a measurement and forcing the next point, 0 to 655.35 s.

---

### Measurement Output:

- Voltage in V
- Current in A
- Time Stamp in s (only with a list sweep)

With a list sweep, each value is a list with one entry per point.

---

### Known limitations:

- List sweeps support only the sweep mode Voltage in V: with Current in A, a list master stops with an error and a
  list follower sends an invalid synchronous source command.
- In a branch with a dual list sweep, a channel with a single sweep value returns as many source values as the list
  has points, not twice as many.
- The list sweep data assigns the values to the channels by the slot letters A to J; subchannels (letters a to j) are
  not supported.
- Errors of the instrument (`ERR?`) are only written to the debug log, they do not stop the measurement.
