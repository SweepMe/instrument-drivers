# LCRmeter Keithley 4200-SCS

This driver measures impedance with a capacitance-voltage unit (CVU) of the Keithley 4200-SCS parameter analyzer. It
supports the CVU card models 4210-CVU and 4215-CVU and talks to the instrument through the LPTlib server application
running on the 4200-SCS. Each measurement point returns resistance and reactance, together with the frequency and the
DC bias the CVU sourced during that measurement.

---

### Requirements:

- The LPTlib server application must run on the 4200-SCS. The server and its manual can be found in the dashboard of
  sweep-me.net (https://sweep-me.net/dashboard, SweepMe! account required).
- Remote use: connect the PC to the 4200-SCS via Ethernet and select the port `LPTlib via <IP address>`, optionally
  with the server port, e.g. `LPTlib via 192.168.0.10:8888`. The default server port is `8888`.
- SweepMe! running on the 4200-SCS itself: the server is needed as well; select `LPTlib via localhost` and set
  `IP = localhost` in `4200-Server.ini`. The driver offers this port when it finds `C:\s4200\sys\bin\lptlib.dll`.
- KXCI communication via GPIB is not supported yet.
- No further libraries are needed; the client of the LPTlib server comes with the driver.

---

### Usage:

- At run start the driver selects test station 1 and resets all instruments of the 4200-SCS to their default states
  (`devint`). This happens once per port, also when several 4200-SCS drivers share it.
- In configure the driver sets frequency, delay, DC bias, AC level and the measure range.
- For each measurement point the sweep value and the step value are set, then the impedance is measured.
- When leaving the branch the CVU is reset; at run end the instruments are reset and the test station is deselected.

---

### Parameters:

- **SweepMode**: `None`, `Frequency in Hz` or `Voltage bias in V`. The quantity set by the sweep value.
- **StepMode**: `None`, `Frequency in Hz` or `Voltage bias in V`. The quantity set by the step value. It must differ
  from the sweep mode.
- **ValueRMS**: RMS level of the AC voltage in V, default `0.02`.
- **ValueBias**: DC bias in V, default `0.0`.
- **Frequency**: AC frequency in Hz, at least 1 kHz. Values that round to 1000 Hz are sent as 1000 Hz.
- **Integration**: measurement speed `Fast`, `Normal` or `Quiet`.
- **Trigger**: `Internal` only.
- **TriggerDelay**: delay in s before each measurement, default `0.1`.
- **Range**: `Auto` only.

---

### Measurement Output:

- **R**: resistance in Ohm.
- **X**: reactance in Ohm.
- **Frequency**: frequency in Hz sourced during the measurement.
- **Voltage bias**: DC bias in V sourced during the measurement.

---

### Known limitations:

- Only the RjX measurement model (resistance and reactance) is used.
- Only one CVU card (`CVU1`) can be used, as the LCRmeter module has no channel selection yet.
- The measure range is always auto range.
- KXCI (GPIB) communication is not supported.
