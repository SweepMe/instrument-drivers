# Spectrometer (Ocean Optics USB4000)

**Module**: Spectrometer

## Description

Measures spectra with Ocean Optics spectrometers of the USB4000 family (also USB2000+ and other models that
python-seabreeze supports) through the python-seabreeze library, which comes with the driver.

## Requirements

- The USB driver of the spectrometer must be installed (it comes with the Ocean Optics software, e.g. OceanView).
- The spectrometer must not be opened by another program at the same time.

## Usage

- Connect the spectrometer, press "Find ports" and select it. The port looks like
  `<SeaBreezeDevice USB4000:USB4F05021>`, model and serial number.
- Several Spectrometer modules can use the same spectrometer; it is opened once.

## Parameters

- **SweepMode** — `None` or `Integration time in s`: the sweep value is used as integration time.
- **IntegrationTime** — the integration time in s (default 0.1 s).
- **Average** — the number of spectra that are averaged per measurement point (at least 1).
- **Calibration** — an Ocean Optics irradiance calibration file (`.IrradCal`) from the public `CalibrationFiles`
  folder whose name contains the serial number of the spectrometer, e.g. `USB4F05021_040309.IrradCal`. The second
  column of the file, after 9 header lines, is multiplied with the intensities. It must have as many rows as the
  spectrometer has pixels.
- **Trigger** — `Internal`, `External Rising` or `External Falling`. The trigger is not sent to the spectrometer; it
  always measures with its internal trigger.
- **IntegrationTimeAutomatic**, **IntegrationTimeMax**, **TriggerDelay** — accepted from the module, but not used for
  the measurement.

The integration time is limited to the range from the shortest integration time of the spectrometer to 10 s
(5 s for the USB2000+); a value outside is replaced by the nearest limit, and the integration time returned is the one
that was set.

## Outputs

- **Wavelength** in nm.
- **Intensity** — the averaged intensities, corrected for the electric dark pixels and the nonlinearity where the
  spectrometer stores the data for it; multiplied with the calibration file if one is selected (unit µJ, without a
  calibration file the counts without unit).
- **Integration time** in s.

## Limitations

- Some spectrometers return the values `inf` and `-inf` when the nonlinearity correction is used. The driver then
  switches the nonlinearity correction off for the rest of the run.

## Commands

In Instrument Control the driver offers `get_identification`, `set_integration_time`, `get_integration_time_limits`
and `get_intensities`. `get_integration_time_limits` answers the limits of the spectrometer;
`set_integration_time` accepts the range the driver allows (see above), which is known after the connection.
