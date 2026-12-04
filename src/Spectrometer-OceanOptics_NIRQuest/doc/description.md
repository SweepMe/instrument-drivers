# Ocean Optics NIRQuest

Driver for Ocean Optics NIRQuest spectrometers (and other spectrometers supported by seabreeze) in the
Spectrometer module of SweepMe!.

## Requirements

- Windows, SweepMe! with Python 3.14 (64 bit).
- The seabreeze library (version 2.11.0) is included in the driver package; it uses its built-in `cseabreeze`
  backend, so no separate Ocean Optics software is needed. If the spectrometer is not found, install the Ocean
  Optics USB driver (e.g. from OceanView/OmniDriver).

## Usage

- Connect the spectrometer via USB and press "Find ports". The port shows the seabreeze device, e.g.
  `<SeaBreezeDevice NIRQUEST512:NQ1234567>`.
- Optionally select an irradiance calibration file (`.IrradCal`, Ocean Optics format) from the public
  `CalibrationFiles` folder. Only files whose name contains the serial number of the selected spectrometer are offered.

## Parameters

- **Sweep mode**: `None` or `Integration time [s]`. With `Integration time [s]`, the sweep value sets the
  integration time at each point.
- **Integration time**: integration time in s. It is limited to the minimum integration time reported by the
  spectrometer and to a maximum of 10 s (5 s for USB2000PLUS, 30 s for USB2000).
- **Average**: number of spectra that are averaged, at least 1.
- **Calibration**: an `.IrradCal` file; its second column multiplies the spectrum. Without a file the spectrum is not
  scaled.
- **Trigger**: `Internal`, `External Rising`, `External Falling`. The selection is stored but not sent to the
  spectrometer; the spectrometer is always triggered by software.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Wavelength | nm | wavelength of each pixel |
| Intensity | uJ | averaged, nonlinearity corrected spectrum times the calibration (counts without calibration) |
| Integration time | s | integration time used |
| Temperature | K | temperature of the thermoelectric cooler |

## Known limitations

- Automatic integration time, trigger and trigger delay are not supported; the settings are ignored.
- Dark counts are not subtracted.
- The temperature requires a spectrometer with a thermoelectric cooler (NIRQuest); other models fail when the
  temperature is read.
- The unit of Intensity is `uJ` for compatibility with saved sequences, also when no calibration is used.
