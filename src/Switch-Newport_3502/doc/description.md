# Switch Newport 3502

This driver sets the chopping frequency of a Newport (New Focus) Model 3502 Optical Chopper and measures its
frequencies.

---

### Requirements:

- A Newport Model 3502 Optical Chopper connected via **USB**.
- The Newport Model 3502 chopper software with its USB driver, from the instrument's flash drive or the Newport
  website. The vendor .NET library `NpChopperLibWrap.dll` in the `libs` folder of the driver uses the libraries that
  this software installs.
- pythonnet, which SweepMe! ships.
- If Windows blocks the DLL files in the `libs` folder of the driver, open the properties of each `.dll` file and
  check "Unblock" on the "General" tab.
- The DLL files are kindly provided by MKS Instruments, Inc.

---

### Usage:

- Use "Find ports" to list the connected choppers and select one as Port.
- The sweep value is the frequency of the internal synthesizer in Hz. It is rounded to whole Hz. In INT sync this is
  the chopping frequency.
- When the frequency is set, the driver waits up to 5 s until the frequency at SYNC IN (Fsync) is within 1 % of the
  set value.
- The frequency range depends on the installed wheel; see the manual. For the 60-slot wheel, the driver accepts
  120 Hz to 6.4 kHz only. For the other wheels it checks nothing and writes a reminder to the debug log.

---

### Parameters:

- **Wheel**: the installed chopping wheel by its slot count: 60, 42/30, 7/5, 2 or 100.
- **Sync**: the source of the sync frequency: INT (internal synthesizer), EXT- or EXT+ (falling or rising edge at
  SYNC IN), or V ext (motor speed set by a voltage).
- **Mode**: Normal, +/- (sum and difference) or H/S (harmonic and subharmonic).
- **Phase in °**: the phase delay from -180.0 to 179.0, with one decimal (see Known limitations).
- **Harmonic multiplier H** and **Subharmonic divide ratio S**: 1 to 15, used in H/S mode.

---

### Measurement Output:

- **SYNC IN**, **F outer**, **OUT 1** and **OUT 2** in Hz: the frequencies the chopper measures at SYNC IN, at the
  outer slots of the wheel, and at the outputs OUT 1 and OUT 2.

---

### Communication commands:

`get_identification`, `set_wheel`, `get_wheel`, `set_sync_source`, `set_operation_mode`, `set_harmonic_multiplier`,
`set_subharmonic_divide_ratio`, `set_phase`, `set_frequency` and `get_frequency` (SYNC IN, F outer, OUT 1 or OUT 2).

---

### Known limitations:

- The phase is sent as typed, only without its decimal point. The manual describes this number in 0.1° (`PHS-1234`
  sets -123.4°), so type the phase with one decimal: `45.0` sends `PHS450` for 45°, while `45` sends `PHS45` and
  `12.25` sends `PHS1225`. `set_phase` takes the same text.
- For the 60-slot wheel, the driver refuses frequencies above 6.4 kHz, although the manual gives 10.65 kHz as the
  highest frequency of this wheel.
- The frequencies are read from the answers after their first two characters. The manual shows answers such as
  `FR36150.0` for 6150 Hz at OUT 1; if the chopper answers like this, the index digit stays in the value and the
  wait for the frequency at SYNC IN ends after 5 s without reaching it.
- "Find ports" sends an identification query to every chopper without using the answer, and releases the vendor
  library twice.
- The native DLLs `NpChopperLib.dll` and `NpHIDLib.dll` in the `libs` folder are 32-bit builds. The vendor .NET
  library looks for its native libraries in the Windows system folder, where the Newport software installs them.
- The vendor library reports only success or failure; a failed command stops the run with a message naming it.
