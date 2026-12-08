# Signal NI VirtualBench

This driver controls the function generator of a National Instruments VirtualBench. It outputs a sine, square,
triangle or DC waveform, or an arbitrary waveform from a file, and sweeps frequency, period, amplitude, offset, high
level or low level.

---

### Requirements:

- The VirtualBench must be connected via **USB**.
- The NI VirtualBench driver software must be installed. It provides the library `nilcicapi.dll`, which the driver
  loads when the run starts. Without it, the run stops with a message naming the library.
- The Python wrapper `pyvirtualbench` (MIT license) is included in the driver folder.
- The **Port** is the device name `<model>-<serial number>`, e.g. `VB8012-30A1C2D`. Click **Find ports** to list the
  VirtualBench devices connected via USB.

---

### Usage:

- At the start of the run the function generator is opened without a reset.
- When the module is entered, the driver writes the waveform and starts the generation.
- For each new sweep value the waveform is written again with the swept quantity changed.
- When the module is left, amplitude and offset are set to 0 V. At the end of the run the function generator and the
  library are released; the output keeps its last state.

---

### Parameters:

- **SweepMode**: `Frequency in Hz`, `Period in s`, `Amplitude in V`, `Offset in V`, `HiLevel in V`, `LoLevel in V`
  or `None`.
- **Waveform**: `Sine`, `Square`, `Triangle`, `DC` or `Arbitrary`.
- **PeriodFrequency**: `Period in s` or `Frequency in Hz`, with its value. The period must be greater than 0 s.
- **AmplitudeHiLevel**: `Amplitude in V` (peak to peak) or `HiLevel in V`, with its value.
- **OffsetLoLevel**: `Offset in V` or `LoLevel in V`, with its value. Amplitude and offset sent to the instrument are
  calculated from the two selections: high level and low level give an amplitude of high minus low level and an
  offset of their mean.
- **DutyCyclePulseWidth**: `Duty cycle in %`, with its value; the pulse width cannot be set.
- **ArbitraryWaveformFile**: a text file with one value in V per line, used for the `Arbitrary` waveform. Each value
  is output for one period of the selected frequency.

---

### Measurement Output:

| SweepMode | Variable | Unit |
|---|---|---|
| `Frequency in Hz` | **Frequency** | Hz |
| `Period in s` | **Period** | s |
| `Amplitude in V` | **Amplitude** | V |
| `Offset in V` | **Offset** | V |
| `HiLevel in V` | **HiLevel** | V |
| `LoLevel in V` | **LoLevel** | V |
| `None` | none | |

The variable is the applied sweep value.

---

### Communication commands:

- `get_identification()`: the device name and the version of the VirtualBench library.
- `set_standard_waveform(waveform, amplitude, dc_offset, frequency, duty_cycle)`: waveform `Sine`, `Square`,
  `Triangle` or `DC`, amplitude and offset in V, frequency in Hz, duty cycle in %.
- `set_arbitrary_waveform(arbitrary_waveform, sample_period)`: a list of values in V, each output for the sample
  period in s.
- `start_generation()`: starts the generation of the configured waveform.

---

### Known limitations:

- Phase and delay cannot be set; the module's **DelayPhase** field is not used.
- The pulse width, the output filter and the gain and offset of an arbitrary waveform are not set.
- The driver controls only the function generator of the VirtualBench. The oscilloscope, the power supply and the
  multimeter have their own drivers (Scope-, SMU- and Logger-NI_VirtualBench).
