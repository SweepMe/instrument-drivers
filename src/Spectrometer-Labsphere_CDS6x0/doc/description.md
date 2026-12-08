# Spectrometer (Labsphere CDS6x0)

**Module**: Spectrometer

## Description

Measures spectra from 200 nm to 850 nm in 1 nm steps with a Labsphere CDS600 or CDS610 spectrometer through the
Labsphere .NET library.

## Requirements

- `LabsphereLibrary.dll` from Labsphere in the folder `External libraries` of the public SweepMe! folder. Contact
  Labsphere for a copy of the library.
- The .NET runtime support of SweepMe! (pythonnet).

## Usage

- Select the port `CDS6x0`.
- Calibration files have the ending `.mycalib`.
- An integration time outside the limits of the spectrometer is set to the nearest limit.

## Parameters

- **SweepMode**: `None`, or `Integration time [s]` to sweep the integration time.
- **IntegrationTime**: integration time in s.
- **Average**: number of scans that are averaged.

## Returns

- **Wavelength** in nm, **Intensity** in a.u., **Integration time** in s and **Saturation ratio** in %.

## Commands

In Instrument Control the driver offers `get_integration_time_limits`, `set_integration_time`,
`set_scans_to_average`, `request_averaged_scan`, `is_scan_in_progress` and `get_last_scan`.
