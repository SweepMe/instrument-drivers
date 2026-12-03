# NetworkAnalyzer (Rohde & Schwarz ZNL / ZNLE)

**Module**: NetworkAnalyzer

## Description

Measures S-parameters with a Rohde & Schwarz ZNL or ZNLE vector network analyzer over GPIB or LAN (VISA TCPIP). Only
the network analyzer (VNA) mode is supported. Each measurement point is one frequency sweep; the driver returns the
applied frequencies and the complex data of each selected S-parameter.

## Usage

- Choose the terminals (test ports) in the field `Terminals`, e.g. `1,2`. Without entries in `S-parameters`, all
  S-parameters of these terminals are measured (S11, S12, S21, S22 for `1,2`).
- Or enter the S-parameters directly, e.g. `S11, S21`. Entries are separated by spaces, commas, colons or semicolons.
- With `Correction` set to `On`, select a calibration file of the instrument in the field `Calibration`. The button
  "Find Calibrations" lists the `.cal` files in the default calibration directory of the instrument,
  `C:\Users\Public\Documents\Rohde-Schwarz\ZNL\Calibration\Data`. A calibration can be created on the instrument or
  with the script `examples/example_calibration.py`.

At the start of the run the instrument is reset and all traces are deleted. The driver creates one trace per
S-parameter in channel 1, named `TrC1_<S-parameter>`, and shows them in diagram window 1, named "SweepMe!". At the end
of the run the instrument returns to continuous measurements with the internal trigger and the display updates again.

## Requirements

- The ZNL in VNA mode; with the spectrum analyzer option B1, switch to the VNA mode first.
- A VISA runtime, e.g. NI-VISA or R&S VISA.

## Parameters

- **Terminals** — the test ports whose S-parameters are measured when `S-parameters` is empty.
- **S-parameters** — the S-parameters to measure, e.g. `S11, S21`.
- **Average** — the number of sweeps averaged per measurement point; 1 switches the averaging off.
- **Source power in dBm** — the source power on all terminals, or `Min` / `Max`.
- **IF bandwidth** — the bandwidth of the intermediate frequency filter in Hz.
- **Correction** — `On` loads the selected calibration file and switches the system error correction on.
- **Trigger** — `Internal` (immediate) or `External`.
- **TriggerDelay** — the delay between the trigger event and the sweep in s.
- **Start / end frequency in Hz** and **FrequencyStepPointsType** — a linear sweep given by its number of points or
  its step in Hz. Sequences saved with the former option `Logarithmic (points)` still run as logarithmic sweeps.
- **Display** — updates the instrument display during the sweep. Without it, the display is updated once after each
  measurement point.

## Outputs

- **Frequency** in Hz — the frequencies applied during the sweep.
- **S11**, **S21**, ... — the complex S-parameters, one value per frequency.

## Limitations

- The source attenuation of the module is not applied by this driver.
- The IF bandwidth 1.5 Hz shows as `1` in the list, like 1 Hz, and cannot be selected.
- Only one channel and sweeps with one segment are supported.
- The measured data is transferred as binary 32-bit floats.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear_status`, `clear_all_errors`,
`clear_remote_errors`, `get_error`, `get_error_list`, `check_operation_complete`, `set_vna_mode`,
`set_data_transfer_format`, `get_data_transfer_format`, `make_param_trace`, `set_active_trace`, `del_specific_trace`,
`delete_all_traces`, `get_trace_number`, `get_trace_data`, `get_applied_frequency_data`, `set_power_level`,
`set_IF_bandwidth`, `set_IF_selectivity`, `set_output_enabled`, `set_output_on`, `set_output_off`, `set_sweep_type`,
`set_sweep_frequency_limits`, `set_sweep_frequency_start`, `set_sweep_frequency_end`, `get_sweep_frequency_limits`,
`set_sweep_num_points`, `set_sweep_duration`, `get_sweep_duration`, `set_sweep_dwell_time`, `set_averaging`,
`clear_averages`, `set_trigger_source`, `get_trigger_source`, `set_trigger_delay`, `set_trigger_continuous`,
`set_continuous_meas`, `start_sweep`, `get_calibration_state`, `set_calibration_state`, `apply_calibration`,
`load_calibration_from_file`, `save_calibration`, `list_available_calibrations`, `set_display_update`,
`update_display_once`, `set_display_window_enabled`, `display_traces`, `display_all_data_traces`,
`get_displayed_traces`, `set_default_data_directory`, `get_znl_working_dir` and `set_znl_working_dir`.

`set_trigger_source` also sends `*TRG`, which triggers a measurement.
