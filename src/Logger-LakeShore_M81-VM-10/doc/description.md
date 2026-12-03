# Logger driver for the VM-10 module of the LakeShore M81-SSM

- Logs DC and AC voltages using the VM-10 voltage measure module of the LakeShore M81 Synchronous Source Measure System.
- Three physical measure channels (M1, M2, M3) are available on the M81. Connect your VM-10 module to one of them and select the corresponding channel in SweepMe!.
- For phase-sensitive detection at a reference frequency, use the LockIn driver "LockIn-LakeShore_M81-VM-10" instead.

## Modes and returned variables

- **DC mode**: returns **Voltage DC** in V, averaged over the configured averaging time, and **Resistance** in Ohm (see "Calculated resistance" below).
- **AC mode**: returns **Voltage RMS** (total RMS including AC and DC components within the observation window) and **Voltage DC**, both in V. With "Include peak values" enabled, it additionally returns **Voltage Positive Peak**, **Voltage Negative Peak**, and **Voltage Peak-Peak**. All values of one measurement point stem from a single, time-synchronized acquisition.

Special values: **+inf** indicates a range overload, **NaN** indicates that the value is invalid or still settling. Choose a larger range (or Auto) on overload.

## Calculated resistance ("Resistance source", DC mode only)

The M81 calculates a DC resistance by pairing this VM-10 with a current-type module: select the module that drives or measures the current through your sample (e.g. a BCS-10 source or a CM-10 measure module) as "Resistance source" (default: S1, matching the instrument default). In DC mode the driver always returns **Resistance** in Ohm, calculated by the instrument from time-synchronized readings. The value is NaN when the pairing is incompatible (e.g. another voltage module), a paired module reports an error, or the source amplitude is 0 — in that case simply ignore the column. AC excitation resistance requires lock-in mode and is available in the LockIn driver.

The driver intentionally does not touch the instrument's resistance excitation type or optimization settings, since these would reconfigure the source module behind the back of the driver controlling it.

## Averaging time

The averaging time is set in number of power line cycles (NPLC, 0.01 to 600). The M81 detects the line frequency automatically. For the best rejection of line-related interference, use an integer number of NPLC. Each measurement point waits for settling plus the averaging time, so large NPLC values slow down the acquisition accordingly.

## Range

- Ranges: 10 V, 1 V, 100 mV, 10 mV, or Auto. The lowest usable range gives the best performance. The VM-10 features seamless range transitions.
- Restriction: the 10 V and 1 V ranges are not available while the analog input filter is enabled with optimization "Lowest noise". The driver raises an error for this combination.

## Input configuration and coupling

- **Input configuration**: "A-B" (differential), "A" (single-ended vs. measure ground), or "Ground" (input internally grounded, e.g. for offset checks).
- **Coupling**: DC or AC. AC coupling engages a 0.16 Hz high pass and blocks DC signals; the driver therefore rejects AC coupling in DC mode. Note that with AC coupling the input bias current causes a small DC offset.

## Analog input filter

The VM-10 contains hardware high pass and low pass filters (corner frequencies 10 Hz to 10 kHz, 6 or 12 dB/oct) in front of the amplifier chain, useful for rejecting large interfering signals:

- **Lowest noise**: gain before the filters; best noise, but large interferers can cause overloads (10 V and 1 V ranges unavailable).
- **Highest reserve**: all gain after the filters; tolerates the largest interference at the cost of higher noise.

The high pass filter is only offered in AC mode, since it would remove the DC component in DC mode.

Note: the datasheet also lists 30 kHz corner frequencies, but the remote interface manual only documents corner frequencies up to 10 kHz, so this driver offers up to 10 kHz.

## Commands

In Instrument Control the driver offers the commands it uses in a run, acting on the measure channel selected in the
field "Channel": `get_identification`, `get_module_model`, `preset`, `set_mode`, `set_input_configuration`,
`set_coupling`, `set_range` (0 V for autorange), `set_nplc`, `set_analog_filter`, `set_filter_optimization`,
`set_lowpass_filter`, `set_highpass_filter`, `set_resistance_source`, `set_dark_mode`, and the readers
`get_dc_voltage`, `get_rms_and_dc_voltage` and `get_resistance`. They take the instrument's own spellings (e.g.
`GROund`, `F1000`, `NOISe`).
