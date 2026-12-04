# Switch (G2V Sunbrick)

**Module**: Switch

## Description

Controls the G2V Sunbrick, a programmable LED-based sun simulator, over its serial (COM) port. The driver sweeps the
intensity or the spectrum and returns the average temperature of the Sunbrick at every point.

## Usage

- **SweepMode `Intensity`**: the sweep value is an intensity in % (0 to 100). With `Channels` = `0` it sets the
  intensity factor of all nodes, which scales the spectrum loaded from the `Spectrum` file. With a list of channels it
  sets these channels on the nodes selected in `Nodes` to the sweep value.
- **SweepMode `Spectrum`**: the sweep value is the path of a spectrum file, which is loaded at every point. The
  intensity factor is set once to `Intensity in %`.
- **SweepMode `None`**: the spectrum file and the intensity factor are set once at the start.

A spectrum file is a json file with a list of channel values in %:

```json
[{"Channel": 1, "Value": 50.0}, {"Channel": 2, "Value": 75.5}]
```

## Requirements

- The Sunbrick connected by USB, showing up as a COM port.
- The G2V `g2vsunbrick` library is shipped with the driver in its `libs` folder.

## Parameters

- **Stabilization time in s**: the wait after setting a new spectrum or intensity before the measurement continues,
  so the LEDs can settle. The recommended time can differ between devices and should be tested. A stop of the run
  ends the wait within 1 s.
- **Spectrum**: path of the spectrum file loaded in the SweepModes `Intensity` and `None`.
- **Nodes**: the nodes to control, as a comma-separated list (e.g. `1,2,3`) or `0` for all nodes. Used only in the
  SweepMode `Intensity` together with a channel list.
- **Channels**: the LED channels to control within the selected nodes, as a comma-separated list (e.g. `1,2,3`) or
  `0` for all channels. Used only in the SweepMode `Intensity`.
- **Intensity in %**: the intensity factor (0 to 100) set in the SweepModes `Spectrum` and `None`.

At the end of the run all channels of all nodes are set to 0.

## Outputs

- **Temperature** in °C: the average temperature of all nodes, NaN if the Sunbrick sends no valid answer.

## Limitations

- Nodes and channels can only be chosen in the SweepMode `Intensity`.
- The driver does not read back intensities or spectra.

## Commands

In Instrument Control the driver offers `get_identification`, `get_temperature`, `set_intensity_factor`,
`set_channel_intensity`, `set_intensity`, `set_spectrum` and `turn_off`.
