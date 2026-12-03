# LockIn (Stanford Research Systems SR86x)

**Module**: LockIn

## Description

Controls the Stanford Research Systems SR860 and SR865 lock-in amplifiers over USB, RS-232, GPIB or LAN. At each
point the driver returns magnitude, phase and reference frequency from one snapshot of the instrument, together with
the sensitivity and the time constant in use.

## Usage

- Select the port of the instrument. The serial port runs at 9600 baud with carriage return as terminator.
- SweepMode `Frequency in Hz` sets the internal oscillator frequency: 1 mHz to 500 kHz on the SR860, 1 mHz to 4 MHz on
  the SR865 (and SR865A). The model is read from the identification at the start of the run.
- SweepMode `Time constant in s` sets the time constant to the nearest available value of the 1-3 sequence (1 µs to
  30 ks); a value outside this range stops the run.
- With sensitivity `Auto` the driver runs the auto scale (ASCL) at every point and waits for it to complete. After
  that it waits `WaitTimeConstants` times the time constant before reading, so that the outputs have settled.

## Parameters

- **Source**: internal reference, or an external reference (sine, positive TTL or negative TTL) at an input
  impedance of 50 Ohm or 1 MOhm. The Dual and Chop reference modes are not offered.
- **Input**: voltage input A or A-B with its range (1 V to 10 mV), or the current input with a range of 1 µA or 10 nA.
- **Filter1**: advanced filter on or off. **Filter2**: synchronous filter on or off.
- **Channel1**: X or R on the CH1 output. **Channel2**: Y or Phase on the CH2 output.
- **TimeConstant**: the time constant in s (`1µ` to `30k`).
- **Sensitivity**: `Auto` (auto scale at every point), `As is` (unchanged) or a fixed sensitivity. A fixed sensitivity
  must match the input: a voltage for the voltage inputs, a current for the current input.
- **Slope**: filter slope of 6, 12, 18 or 24 dB/oct.
- **Coupling**: AC or DC. **Ground**: input shield floating or grounded.
- **WaitTimeConstants**: the number of time constants to wait before each reading (default 4, finite and not
  negative).

## Outputs

- **Magnitude** in V (A with the current input)
- **Phase** in °
- **Frequency** in Hz: the internal reference frequency with the internal source, the external reference frequency
  otherwise
- **X** and **Y** in V (A with the current input), calculated from magnitude and phase
- **Sensitivity** in V (A with the current input), read from the instrument at every point
- **Time constant** in s

## Limitations

- The notch filters and the dynamic reserve of older Stanford lock-ins have no counterpart on the SR86x and are not
  offered.
- The output expansion (x10, x100) is not offered in the GUI; it can be set with `set_output_expansion`.

## Commands

In Instrument Control the driver offers `get_identification`, `operation_complete`, `set_output_channel`,
`set_output_expansion`, `set_frequency`, `get_frequency`, `set_ref_source`, `set_external_ref_input_imp`,
`set_external_ref_trigger`, `set_input`, `set_current_input_range`, `set_voltage_input_range`,
`set_voltage_input_mode`, `set_coupling`, `set_slope_filter`, `set_input_shield`, `set_advanced_filter`,
`set_sync_filter`, `set_sensitivity`, `get_sensitivity`, `set_auto_scale`, `set_time_constant` and
`get_magnitude_phase_and_frequency`. They take the instrument's own spellings or indices (e.g. `OCH1`, `RTHETA`,
`POSTTL`, sensitivity id 0 to 27, time constant id 0 to 21). `set_frequency` checks the limit of the model after the
identification was read at the start of a run; before that it accepts up to 4 MHz. `set_time_constant` also sets
the time constant the driver waits for and returns.
