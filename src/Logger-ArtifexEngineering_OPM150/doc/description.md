# Logger Artifex Engineering OPM150

This driver reads the Artifex Engineering OPM150 optical power meter via USB. For each measurement point, one
measurement is taken and returned as detector current, optical power, power density or power level, depending on the
selected unit.

The OPM150 is a power monitor for the lab, laser servicing and OEM applications. Sensor heads are available for
250-1000 nm, 800-1550 nm, 400-1600 nm, 800-2000 nm, 1000-2200 nm and 1300-2490 nm. Each head is recognized
automatically and its calibration data are loaded by the instrument.

![OPM150 complete set with case](opm150_complete_set_with_case.jpg)

---

### Requirements:

- Connect the OPM150 to a free USB port of your computer with the supplied USB cable.
- The FTDI D2XX driver must be installed. It usually installs automatically via Windows Update. If not, install it
  manually or with the Artifex application software; it is supplied with the OPM150 on a USB flash drive and can be
  downloaded from www.artifex-engineering.com.
- The Python package `ftd2xx` is included with the driver.
- Connect an OPM150 detector head to the OPM150 base unit.

---

### Usage:

- Select the OPM150 in the **Port** field. Use "Find ports" to list the connected units as
  `<description> - <serial number>`.
- Several driver instances using the same OPM150 share one connection.
- At the start of the run, the driver reads the identification of the OPM150 and the detector head. If the head is an
  integrating sphere, its power multiplier is taken into account.
- At configure, the wavelength is sent to the OPM150, which answers with the correction factor of the head at this
  wavelength, and the gain is set.

---

### Parameters:

- **Unit**: The unit of the returned value:
    - Nanoampere, Microampere, Milliampere, Ampere: the detector current.
    - Nanowatts, Microwatts, Milliwatts, Watts: the optical power, using the correction factor of the head.
    - Watts per square centimeter (nW/cm², µW/cm², mW/cm², W/cm²): the optical power density. The field
      **Aperture in mm** is shown for these units.
    - Decibel-milliwatt (dBm): the optical power level relative to 1 mW.
- **Wavelength in nm**: The wavelength of your laser or LED, a whole number. Use a sensor head covering this
  wavelength.
- **Gain**: A fixed gain from `x1` to `x10000`, or `Auto` to select the gain for each measurement automatically.
- **Filter factor**: The attenuation factor of an optical filter in front of the detector; the measured value is
  divided by it. Optical filters depend on the wavelength, so the factor must match the entered wavelength. Use `1`
  without a filter.
- **Aperture in mm**: The aperture diameter of the detector, used to calculate the power density.

---

### Measurement Output:

- **Power**: The measured value in the selected unit, rounded to six significant digits.

---

### Known limitations:

- With `Auto` gain, the gain is changed step by step until the reading is between 8 % and 90 % of the range, which
  takes one additional measurement per gain step.
- The dBm value of a reading of zero or less is not defined and stops the run.
