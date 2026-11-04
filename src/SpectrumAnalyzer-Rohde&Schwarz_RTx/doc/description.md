# Rohde&Schwarz RTx FFT

This driver uses the FFT of a **Rohde&Schwarz RTO or RTE oscilloscope** as a spectrum analyzer. It sets up a math
waveform `fftmag(ChnWfm1)` on one input channel, configures frequency range, resolution bandwidth, window, overlap and
the number of FFTs per acquisition, and returns the magnitude spectrum in dBm.

---

### Requirements

- An R&S RTO (e.g. RTO6) or RTE oscilloscope. The RTA and RTB series use a different set of spectrum commands and are
  rejected at the start of the run.
- The parameter box of the SpectrumAnalyzer module, which exists since SweepMe! 1.5.7.1, holds the FFT settings that
  are specific to the oscilloscope.

---

### Usage

1. Add a **SpectrumAnalyzer** module, select this driver and the port of the oscilloscope.
2. Set the frequency range, either as min and max frequency or as center frequency and span.
3. Choose the **Resolution bandwidth**. **Auto** couples it to the span.
4. Choose the **Trace mode**, which defines how the individual FFTs of one acquisition are combined.
5. In the parameter box, select the **Source channel** and set **Overlap in %** and **Max FFTs per acquisition**.

At each measurement point, the driver starts a single acquisition, waits until the oscilloscope has finished it,
and reads the spectrum. There is no timeout: if no trigger arrives, the driver keeps waiting, shows a note in the info
box after 10 s, and can be stopped with the stop button.

The FFT of channel n is calculated in math waveform n. Math waveforms 5 to 8 stay free for own math on the
oscilloscope, and several instances of this driver can analyze different channels of the same oscilloscope.

The driver can be combined with the Scope module and the driver Scope-Rohde&Schwarz_RTx of the same oscilloscope, to
record the time trace and the spectrum of the same acquisition:

- If the Scope module uses the acquisition **Single** in the same branch, it starts the acquisition and this driver
  only reads the spectrum, so that each point takes one acquisition only.
- With any other acquisition setting of the Scope module, this driver starts a single acquisition itself, which ends a
  continuous acquisition of the oscilloscope.
- Tick the source channel in the Scope module as well, because the Scope driver switches off the channels that are
  not used.

---

### Parameters

| Parameter | Description |
|---|---|
| Frequency range | 0 Hz to 5 GHz. The instrument may adjust the range to what the sample rate allows. |
| Resolution bandwidth | **Auto** or a fixed value between 5 mHz and 160 MHz. The instrument rounds the value; the effective resolution bandwidth is written to the logbook. |
| Trace mode | **Average**, **Max hold**, **Min hold**, **RMS** or **Off** (only one FFT frame is used). |
| Source channel | Input channel 1 to 4 that the FFT is calculated from. The driver switches it on and uses the math waveform of the same number, which is switched off again at the end of the run. |
| Window | Window function of the FFT, default Blackman-Harris. |
| Overlap in % | Minimum overlap of neighboring FFT frames, 0 % to 90 %. The instrument may use a higher overlap. |
| Max FFTs per acquisition | Maximum number of FFT frames, 1 to 10000. If it limits the analysis, only part of the waveform is used; the share is written to the logbook. |

---

### Returns

- **Frequency** (Hz)
- **Power** (dBm)

---

### Notes

- The dBm values are only correct with 50 Ohm input termination. With 1 MOhm the values are relative.
- The vertical range of the source channel sets the input range of the FFT. Choose it so that the signal is not
  clipped, but fills the range as far as possible.
- The dynamic range of an oscilloscope FFT is limited by the resolution of its ADC and is lower than that of a
  dedicated spectrum analyzer.
- A small resolution bandwidth needs a long acquisition time. The instrument can extend the record length to reach it,
  which also changes the time base of the oscilloscope.
- The window type **Flat top** requires firmware 3.35 or higher.
