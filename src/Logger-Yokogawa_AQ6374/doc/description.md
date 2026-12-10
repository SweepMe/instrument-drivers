# Logger Yokogawa AQ6374

This driver records optical spectra with the Yokogawa AQ6374 optical spectrum analyzer. For each measurement
point, a single sweep is started and the selected trace is read out. Optionally, one of the analysis functions
of the instrument is executed and its results are returned as additional variables.

---

### Requirements:

- The instrument must be connected via **GPIB**, **USBTMC**, or **TCPIP**.
- A VISA runtime, e.g. Keysight IO Libraries Suite or NI-VISA, is needed for all three interfaces.
  Communication is handled by the SweepMe! port manager.
- The driver switches the instrument to the AQ637x command set (`CFORM1`) during initialization.

---

### Usage:

- The wavelength range, the resolution, and the sensitivity are applied when the driver is used in the
  sequencer. The number of sampling points is determined automatically by the instrument.
- Each measurement point starts a single sweep and waits until the sweep completion bit of the operation
  event register is set. Stopping the run interrupts the waiting.
- The spectrum is returned as an array and is written to a separate file per measurement point by SweepMe!.

---

### Parameters:

- **Active trace**: Trace that is swept and read out, `TRA` to `TRG`.
- **Start wavelength in nm**: Start of the sweep range.
- **Stop wavelength in nm**: Stop of the sweep range.
- **Resolution in nm**: Resolution bandwidth of the sweep.
- **Sensitivity**: Sensitivity/chop mode. `MID`, `NORMal`, `HIGH1`, `HIGH2`, and `HIGH3` increase the
  sensitivity at the cost of sweep time. `NHLD` is normal/hold and `NAUT` is normal/auto.
- **Analysis**: Analysis function that is executed after each sweep, or `None` to record the spectrum only.
  The selection determines which additional variables the driver returns.
- **SMSR mode**: Only shown if `Analysis` is set to `SMSR`. `SMSR1` and `SMSR2` evaluate one side mode and
  return 6 values. `SMSR3` and `SMSR4` evaluate the side modes on the shorter (L) and on the longer (R)
  wavelength side separately and return 10 values: peak wavelength and peak level once, and the four side-mode
  values (2nd peak wavelength, 2nd peak level, delta wavelength, SMSR) for each side.

---

### Measurement Output:

The driver always returns the spectrum and the position of its maximum:

- **Wavelength**: Wavelength values of the trace in m (array).
- **Intensity**: Level values of the trace in dBm (array).
- **Marker wavelength**: Wavelength of the trace maximum in m, read from the moving marker.
- **Marker level**: Level of the trace maximum in dBm, read from the moving marker.

The marker values are named differently from the analysis values on purpose. Several analysis functions
return their own `Peak wavelength` and `Peak level`, which are determined more accurately than the marker
position, and the variable names have to stay unique.

If an analysis function is selected, its values are appended. The values and their order are defined by the
instrument, see section 6.7 of the remote control manual:

| Analysis | Returned variables |
|---|---|
| Spectrum width (THRESH / ENVELOPE / PEAK RMS) | Center wavelength, Spectrum width, Mode number |
| Spectrum width (RMS) | Center wavelength, Spectrum width |
| Notch width | Center wavelength, Notch width |
| SMSR (SMSR1, SMSR2) | Peak wavelength, Peak level, 2nd peak wavelength, 2nd peak level, Delta wavelength, SMSR |
| SMSR (SMSR3, SMSR4) | the six values above, but with the 2nd peak, delta, and SMSR values once for the shorter (L) and once for the longer (R) wavelength side |
| Power | Total power |
| DFB-LD | Spectrum width, Peak wavelength, Peak level, Mode offset, SMSR |
| FP-LD | Spectrum width, Peak wavelength, Peak level, Center wavelength, Total power, Mode number |
| LED | Spectrum width, Peak wavelength, Peak level, Center wavelength, Total power |
| PMD | Left mode peak, Right mode peak, PMD |
| Filter peak | Peak wavelength, Peak level, Center wavelength, Spectrum width, Left crosstalk, Right crosstalk, Ripple |
| Filter bottom | Bottom wavelength, Bottom level, Center wavelength, Notch width, Left crosstalk, Right crosstalk |
| Color | Dominant wavelength, x, y, z |

`:CALCulate:DATA?` offers no access by key. It returns one flat, comma separated list whose meaning depends
only on the selected analysis category, so the driver assigns the values by their position. The number of
returned values is checked against the expected number, and a mismatch raises an error instead of silently
mislabelling the data.

---

### Known limitations:

- A sweep must complete within 600 s, otherwise the driver raises a timeout error.
- The analysis functions that return one value set per WDM channel — WDM, EDFA-NF, WDM FIL-PK, and
  WDM FIL-BTM — are not available, because the number of returned values depends on the measured spectrum and
  the driver output variables have to be known before the run starts.
- The driver resets the instrument (`*RST`) at the start of a run, so the parameters of the analysis functions,
  e.g. the threshold level of a spectrum width analysis, have their default values. Parameters set at the front
  panel before the run are lost. Only the SMSR mode is set by the driver.

---

### Communication commands:

The driver declares its commands with `@command` (pysweepme 1.6.1.5, SweepMe! 1.6.1.9 or newer), so they are
offered in Instrument Control and to scripts with units and allowed values:

- Sweep setup: `set_active_trace`, `set_start_wavelength`, `set_stop_wavelength`, `set_resolution` (in nm),
  `set_sensitivity`, `set_sampling_points_auto`, `set_sweep_mode_single`.
- Sweep: `start_sweep`, `abort_sweep`, `is_sweep_completed`, `get_trace_x` and `get_trace_y` of a trace.
- Marker: `set_marker_auto`, `set_marker_maximum`, `get_marker_wavelength`, `get_marker_level`, and
  `get_marker_maximum`, which runs the three marker commands in one call.
- Analysis: `set_analysis_category`, `set_smsr_mode`, `calculate`, `get_analysis_values`.
- General: `reset`, `clear_status`, `set_command_format`, `set_ascii_data_format`, `get_identification`,
  `get_error_message`.
