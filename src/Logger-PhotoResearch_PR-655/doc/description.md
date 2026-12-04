# Photo Research PR-655

Logger driver for the Photo Research PR-655 and PR-670 SpectraScan spectroradiometers. It returns luminance, CIE
color coordinates, tristimulus values, color temperature and the spectrum.

## Requirements

- Connection via COM with 115200 baud.
- The PR-655 must not be in PR-650 legacy mode.

## Parameters

- **Exposure time in ms**: limited to at least 6 ms, and at most 30000 ms on the PR-670.
- **Average**: number of cycles for averaging, limited to 1 to 99.
- **CIE observer in °**: 2 or 10.
- Under **Measurement**, select the results that are fetched after each measurement:

| Option | Variables |
|---|---|
| **CIE 1931 xy** | Luminance (cd/m²), CIE 1931 x, CIE 1931 y |
| **CIE 1931 Tristimulus** | Tristim 1, Tristim 2, Tristim 3 |
| **CIE 1976 uv** | Luminance (cd/m²), CIE 1976 u, CIE 1976 v |
| **Color temperature** | Luminance (cd/m²), Color temperature (K), Color deviation CIE 1976 |
| **Spectrum** | Peak wavelength (nm), Integrated power (W), Integrated photons, Wavelength (nm), Intensity (cd) |
| **CIE 1960 xy** | Luminance (cd/m²), CIE 1960 x, CIE 1960 y |

If several options return "Luminance", it is returned only once. Wavelength and Intensity are lists of 101 values.

## Procedure

- At connect, the instrument is set into remote mode and SI units are selected. At the end of the run, the remote mode
  is ended.
- At each point, one measurement is triggered (`M0`) and the selected results are fetched from it.

## Acknowledgement

Parts of the code are based on the file `pr.py` of the [PsychoPy](https://github.com/psychopy/psychopy) package.
