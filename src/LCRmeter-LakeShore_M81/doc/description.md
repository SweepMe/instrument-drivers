# LCRmeter Driver Lakeshore M81: VS-10 + CM-10

## Purpose

This SweepMe! driver turns the **Lakeshore M81 VS-10 (source)** and **CM-10 (current measurement / lock-in)** modules into a **lock-in based impedance measurement frontend** (2-wire).

It is intended to be used together with the **SweepMe! LCRmeter module**, which performs the post-processing (|Z|, phase, R, C, L, etc.).

The driver:
- Applies a **sine excitation voltage** using the VS-10
- Configures and runs the **CM-10 in Lock-In (LIA) mode**
- Measures **in-phase (X)** and **quadrature (Y)** current
- Returns the **complex impedance** to SweepMe!

## Return values to the SweepMe! LCRmeter module

- **R** - Real part of impedance (Ohm)
- **X** - Imaginary part of impedance (Ohm)
- **Frequency** - Lock-in reference frequency (Hz)
- **Voltage bias** - Applied DC offset (V), the set value, not a measurement

## Measurement Principle

The driver implements a classical lock-in impedance measurement:

**Z = V / I = V / (X + jY)**

Where:
- **V** is the applied sine voltage (RMS, the value set by the driver, not measured)
- **X** is the in-phase current component measured by the lock-in
- **Y** is the quadrature current component measured by the lock-in

All equivalent-circuit modeling (series/parallel R, C, L) is intentionally **not done in this driver**,
since the LCRmeter module of SweepMe! provides this functionality.

## Parameters

- **Channel**: the VS-10 source slot and the CM-10 measure slot, e.g. `S1 + M2`. The driver checks the module types
  before the run and resets both modules to their power-on defaults.
- **SweepMode** / **StepMode**: frequency, voltage bias or AC voltage level (RMS). A swept bias or level starts at 0 V
  and is set to the sweep value at each point.
- **Integration**: averaging time of the CM-10 (0.1, 1 or 10 NPLC); **Average**: number of lock-in reference cycles.
- **Range**: current range of the CM-10, or autorange.

Before each reading the driver waits for the settling time the CM-10 reports for its present settings (settling to
0.1 %), so each point takes at least that long.

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the modules selected in the field
"Channel": `get_identification`, `get_source_module_model` and `preset_source` and the excitation commands
`set_waveform_shape`, `set_amplitude` (RMS), `set_offset`, `set_frequency` and `set_output` on the VS-10;
`get_module_model`, `preset`, `set_mode`, `set_reference_source`, `auto_phase`, `set_nplc`, `set_range` (0 A for
autorange) and `set_average` (reference cycles) on the CM-10, and the readers `get_settling_time`, `fetch_xy` (lock-in
X and Y in A) and `fetch_frequency`. They take the instrument's own spellings (e.g. `SINusoid`, `LIA`, `S1`).
