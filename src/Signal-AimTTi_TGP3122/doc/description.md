# Signal AimTTi TGP3122

This driver controls one channel of the AIM-TTi TGP3122 pulse and function generator: waveform,
period or frequency, amplitude or high level, offset or low level, and phase or delay. One of these
quantities can be swept.

---

### Requirements:

- The instrument must be connected via **USB**, which appears as a **COM** port (9600 baud).
- Install the USB driver of AIM-TTi first: on the product page of the TGP3100 series
  (www.aimtti.com/product-category/function-generators/aim-tgp3100), open the tab "Resources" and
  download the "USB Driver". After the installation the instrument is listed as a COM port in the
  Windows device manager.
- Communication is handled by the SweepMe! port manager.
- The driver uses the communication commands of pysweepme and needs SweepMe! 1.6.1.5 or newer.

---

### Usage:

- Add one instance of the driver for each channel. Both instances can use the same port.
- At the start of the run the beeper is switched off.
- When the module is configured, the waveform, the period or frequency, the amplitude or high level,
  the offset or low level, and the phase are set, and the phases of the two channels are aligned.
- The output is switched on when the channel is used and switched off afterwards.
- With a **SweepMode** other than `None`, each sweep value sets the selected quantity and is returned.

---

### Parameters:

- **SweepMode**: the quantity that is swept: `Frequency in Hz`, `Period in s`, `Amplitude in V`,
  `Offset in V`, `HiLevel in V`, `LoLevel in V`, `Phase in deg`, `Delay in s`, or `None`.
- **Channel**: `1` or `2`.
- **Waveform**: `Sine`, `Square`, `Ramp`, `Pulse`, `Doublepulse`, `Noise`, `Arb` or `Triangle`.
- **PeriodFrequency** and its value: period in s or frequency in Hz.
- **AmplitudeHiLevel** and its value: peak-to-peak amplitude or high level in V.
- **OffsetLoLevel** and its value: offset or low level in V.
- **DelayPhase** and its value: phase in deg, or a delay in s that is converted into a phase with the
  period or frequency set above.

---

### Returned values:

- The swept quantity, named by the first word of the sweep mode, e.g. **Frequency** in Hz. Nothing is
  returned with the sweep mode `None`.

---

### Limitations:

- Pulse width, duty cycle and the settings of the arbitrary waveform are not set by the driver.
- A delay is converted with the period or frequency of the GUI, not with a swept frequency.
