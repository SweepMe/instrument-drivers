# Logger Artifex Engineering TZA500

This driver reads the Artifex Engineering TZA500 transimpedance amplifier via USB. For each measurement point, one
measurement of the input current is taken and returned as current or, with a detector sensitivity, as optical power.

The TZA500 measures currents from pA to mA. Its analog output is a voltage proportional to the input current.

![TZA500](tza500.jpg)

---

### Requirements:

- Connect the TZA500 to a free USB port of your computer with the supplied USB cable.
- The FTDI D2XX driver must be installed. It usually installs automatically via Windows Update. If not, install it
  manually or with the Artifex application software; it is supplied with the TZA500 on a USB flash drive and can be
  downloaded from www.artifex-engineering.com.
- The Python package `ftd2xx` is included with the driver.
- Connect a current source, e.g. a photodiode, to the input of the TZA500.

---

### Usage:

- Select the TZA500 in the **Port** field. Use "Find ports" to list the connected units as
  `<description> - <serial number>`.
- Several driver instances using the same TZA500 share one connection.
- At configure, the driver cancels a previous auto zero, then sets input polarity, gain and bandwidth, and finally
  runs the selected **Initial action**.

---

### Parameters:

- **Unit**: The unit of the returned value:
    - Nanoampere, Microampere, Milliampere, Ampere: the input current.
    - Nanowatts, Microwatts, Milliwatts, Watts: the input current divided by the **Sensitivity**, e.g. the optical
      power at a photodiode. The field **Sensitivity** is shown for these units.
- **Sensitivity**: The sensitivity of the detector in A/W, e.g. the responsivity of a photodiode at the used
  wavelength.
- **Gain**: A fixed gain from `x1` to `x100000`, or `Auto` to select the gain for each measurement automatically.
- **Bandwidth**: The analog bandwidth of the amplifier: `10 kHz`, `1 kHz`, `100 Hz` or `10 Hz`. A lower bandwidth
  reduces the noise and slows down the signal.
- **Initial action**: Run once at configure:
    - `None`: no action.
    - `Auto zero`: sets the current level of each gain stage to zero, making signal changes easier to observe.
    - `Auto zero reset`: cancels the auto zero, so that the signal returns to its original level.
- **Invert input polarity**: Inverts the input current.

---

### Measurement Output:

- **Current**: The input current, for the units Nanoampere, Microampere and Milliampere.
- **Power**: The optical power for the power units. For the unit Ampere, the input current in A is also returned
  under the name **Power**; this is kept so that existing sequences keep working.

---

### Known limitations:

- With `Auto` gain, the gain is changed step by step, at most six times per measurement, until the reading is between
  8 % and 90 % of the range. Each gain step takes one additional measurement.
