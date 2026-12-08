# Scope Rohde & Schwarz HMO3004

This driver reads the waveforms of up to four channels of a Rohde & Schwarz (formerly Hameg) HMO3004 series
oscilloscope. At each measurement point it waits until the averaging is complete and reads the waveform of every
selected channel as it is shown on the screen.

---

### Requirements:

- The instrument must be connected via **USB** (VISA USBTMC resource).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Select the channels to read with **Channel1** to **Channel4**; at least one channel is needed.
- At the start of a run, the driver clears the status (`*CLS`). It sends no reset, so every setting left at `As is`
  keeps the value set at the front panel.
- When the module starts, the driver sets the time base, the trigger, the acquisition and the selected channels, and
  switches the channels that are not selected off.
- At each point, the driver applies the sweep value (if a **SweepMode** is selected), waits up to 10 s for the
  averaging to complete (`ACQ:AVER:COMP?`) and reads the waveform of each selected channel (`CHAN<n>:DATA?`). The time
  axis comes from the header of the first selected channel (`CHAN<n>:DATA:HEAD?`). After 10 s the waveform is read
  even if the averaging is not complete.

---

### Parameters:

- **SweepMode**: `None`, `Time range in s`, `Time scale in s/div` or `Time offset in s`: the sweep value sets the time
  range (`TIM:RANG`), the time scale (`TIM:SCAL`) or the trigger offset (`TIM:POS`).
- **TriggerSource**: `As is`, `Channel 1` to `Channel 4`, `External`, `Line` or `None`. Unless `As is`, the driver
  selects the edge trigger.
- **TriggerCoupling**: `As is`, `AC`, `DC`, `HF` or `Auto level`. For the external trigger input, which knows `AC` and
  `DC` only, `HF` and `Auto level` become `AC`. Only sent when a trigger source is selected.
- **TriggerSlope**: `As is`, `Rising` or `Falling`.
- **TriggerLevel**: a level in V, or `As is`. It is sent only for a channel or the external trigger input as source.
- **TimeRange** with **TimeRangeValue**: the time range across the 12 divisions in s, or the time scale in s/div. An
  empty value or `0` keeps the setting of the instrument.
- **TimeOffsetValue**: the trigger offset in s; empty keeps the setting of the instrument.
- **Average**: the number of averaged waveforms, or `As is`. The driver always switches the acquisition to averaging
  (`ACQ:TYPE AVER`) and the high resolution mode to `AUTO`.
- **SamplingRateType**: `Auto sampling rate` or `Maximum waveform rate` (`ACQ:WRAT AUTO` or `MWAV`).
- **Channel<n>_Name**: the name of the channel's waveform in the results.
- **Channel<n>_Range**: the voltage range across the 8 vertical divisions in V, or `As is`.
- **Channel<n>_Offset**: the vertical position of the channel in divisions (`CHAN<n>:POS`), or `As is`.

---

### Measurement Output:

- **Time**: the time axis of the waveforms, in s, as an array.
- **CH<n> <name>**: the waveform of each selected channel, in V, as an array, named after **Channel<n>_Name**.

The arrays are written to a separate file per measurement point.

---

### Known limitations:

- **Acquisition** (`Continuous` or `Single`) has no effect: the scope keeps acquiring, and the driver reads the
  waveform once the averaging is complete.
- The **SamplingRate** field of the Scope module has no effect.
- The driver reads the points shown on the screen in the data format set at the instrument; it does not set the format.
  It reads both the ASCII list of the default format and lines of `<time>,<voltage>` after two header lines.
- The trigger mode is always set to `AUTO` and the B trigger switched off.
- **Channel<n>_Offset** sets the vertical position in divisions, not an offset voltage.
