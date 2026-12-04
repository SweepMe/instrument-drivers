# Spectrometer (Ocean Optics OceanDirect)

**Module**: Spectrometer

## Description

Measures spectra with Ocean Optics USB spectrometers through the OceanDirect SDK of Ocean Insight.

## Requirements

- The OceanDirect SDK installed. Its installer sets the environment variable `OCEANDIRECT_HOME`; the driver loads
  the Python API from the folder `Python` of the installation.
- Close Ocean View before using the driver.

## Usage

- Use "Find ports" and select the spectrometer, shown as `<model> - <serial number>`.
- The electrically dark pixels are removed from wavelengths and intensities.
- Integration time and trigger delay outside the limits of the spectrometer are set to the nearest limit, with a
  debug message.

## Parameters

- **SweepMode**: `None`, or `Integration time in s` to sweep the integration time.
- **IntegrationTime**: integration time in s.
- **Average**: number of scans that are averaged.
- **Trigger**: Normal, External Software Trigger, External Synchronization Trigger, Hardware Trigger or Single-Shot
  Trigger.
- **TriggerDelay**: acquisition delay in s.

## Returns

- **Wavelength** in nm, **Intensity** and the **Integration time** in s that is set on the spectrometer.

## Limitations

- Calibration files are not supported yet.

## Commands

In Instrument Control the driver offers `get_identification`, `get_electric_dark_pixel_indices`,
`get_integration_time_limits`, `get_acquisition_delay_limits`, `get_wavelengths`, `get_intensities`,
`get_integration_time`, `set_integration_time`, `set_scans_to_average`, `set_trigger_mode` and
`set_acquisition_delay`.
