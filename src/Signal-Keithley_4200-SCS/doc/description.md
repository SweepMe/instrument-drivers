# Signal Keithley 4200-SCS

This driver uses a channel of a pulse measure unit (PMU) of the Keithley 4200-SCS parameter analyzer as pulse
generator. It creates pulses in continuous mode and talks to the instrument through the LPTlib server application
running on the 4200-SCS.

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

- At run start the driver stops running pulses, selects test station 1, resets all instruments of the 4200-SCS
  (`devint`) and sets the PMU card to standard pulses with software trigger. This happens once per port.
- In configure the driver connects the channel to the pulse path of an RPM, if installed, sets load, voltage range,
  delay, period, width, rise and fall time and the levels, and starts the pulses in continuous mode.
- The output is switched on when the module powers on and off when it powers off.
- At run end all instruments are reset and the test station is deselected.

---

### Parameters:

- **Channel**: `PMU1 - CH1` or `PMU1 - CH2`.
- **Waveform**: `Pulse` only.
- **Period in s**: pulse period.
- **High level in V** and **Low level in V**: the pulse levels.
- **Delay in s**: delay of the pulse within the period.
- **Pulse width in s**: the pulse width.
- **RiseTime** and **FallTime**: rise and fall time in s.
- **Impedance**: the load in Ohm the levels refer to, `50` or `1e6`. The driver chooses the 5 V range if both levels
  stay within 5 V (into 50 Ohm) or 10 V (into 1 MOhm), and the 20 V range otherwise.

---

### Measurement Output:

The driver returns no values.

---

### Known limitations:

- Only continuous pulses; burst and triggered burst modes are not supported yet.
- No sweep mode: the pulse parameters cannot be swept.
- Frequency, amplitude/offset, phase and duty cycle cannot be selected instead of period, levels, delay and pulse
  width.
- KXCI (GPIB) communication is not supported.
