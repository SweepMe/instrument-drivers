# LCRmeter Keithley 4200-SCS

This driver measures impedance with a capacitance-voltage unit (CVU) of the Keithley 4200-SCS parameter analyzer. It
supports the CVU card models 4210-CVU and 4215-CVU and talks to the instrument either through KXCI (GPIB or LAN) or
through the LPTlib server application running on the 4200-SCS; the selected port decides which. Each measurement point
returns resistance and reactance, together with the frequency and the DC bias of that measurement.

---

### Requirements:

The driver can be used in three ways:

- **KXCI**: start KXCI on the 4200-SCS and connect via GPIB or LAN. Select the GPIB resource, or for LAN a socket
  resource such as `TCPIP0::192.168.0.10::1225::SOCKET` with the port set in KCon. Communication is handled by the
  SweepMe! port manager.
- **LPTlib server**: run the LPTlib server application on the 4200-SCS, connect the PC via Ethernet and select the
  port `LPTlib via <IP address>`, optionally with the server port, e.g. `LPTlib via 192.168.0.10:8888` (default
  `8888`). The server and its manual can be found in the dashboard of sweep-me.net (https://sweep-me.net/dashboard,
  SweepMe! account required).
- **SweepMe! on the 4200-SCS**: the LPTlib server is needed as well; select `LPTlib via localhost` and set
  `IP = localhost` in `4200-Server.ini`. The driver offers this port when it finds `C:\s4200\sys\bin\lptlib.dll`.

No further libraries are needed; the client of the LPTlib server comes with the driver.

All parameters work with both ways. Only the returned frequency and DC bias differ, see "Measurement Output". List
sweeps and connection compensation need KXCI.

---

### Usage:

- At run start, with LPTlib the driver selects test station 1 and resets all instruments of the 4200-SCS to their
  default states (`devint`), once per port, also when several 4200-SCS drivers share it. With KXCI it selects the CVU
  card, switches it to KXCI user mode (`:CVU:MODE 0`) and resets only the CVU card (`:CVU:RESET`).
- In configure the driver sets frequency, DC bias, AC level and the measure range; with KXCI also the measurement model
  and the speed, which LPTlib passes with each measurement.
- For each measurement point the sweep value and the step value are set, then the impedance is measured, with KXCI by
  `:CVU:MEASZ?`.
- When leaving the branch the CVU is reset. At run end, with LPTlib the instruments are reset and the test station is
  deselected; with KXCI the CVU card is reset.
- The KXCI session of the SMU cards is set up by the driver SMU-Keithley_4200-SCS; both drivers can share a GPIB port.

#### List mode via KXCI

- Set **SweepMode** to `Voltage bias in V` and the sweep value to **List sweep**, then choose a linearly or
  logarithmically spaced list, or a custom list of DC bias values in V, optionally as dual sweep.
- The CVU card runs the whole list in KXCI system mode (`:CVU:SWEEP:LISTDCV`, `:CVU:TEST:RUN`) and the driver reads
  all points afterwards. Each measurement point of SweepMe! returns lists: resistance, reactance, and the frequency and
  DC bias of every point as reported by the card, plus the time stamps.
- At most 4096 points, DC bias from -30 V to 30 V.
- The delay is one value for all points, from 0 to 999 s (`:CVU:DELAY:SWEEP`). A list of delays is not supported.
- The list values are sourced only when the list sweep starts, so the hold time of SweepMe! does not settle them; use
  the delay as the settling time of every point.
- The DC bias is switched off at the end of every list sweep.
- A step mode `Frequency in Hz` sets the frequency of the next list sweep, e.g. for C-V curves at several frequencies.
- The frequency cannot be swept as a list: KXCI sweeps it only from a start to a stop value.
- If the card returns no frequencies, DC bias values or time stamps, the set values or NaN are returned instead and a
  warning is shown in the Debug widget.

#### Connection compensation via KXCI

Open, short and load compensation remove the offset and gain errors of cables, matrix and needles, e.g. parasitic
capacitances. It has two parts:

1. **Record the compensation data** on the 4200-SCS, in KITE or Clarius under Tools > CVU Connection Compensation:
   open with the needles lifted, short with the needles shorted, load with a reference resistor. Record it again
   whenever the connection setup changes, e.g. other needles or another needle distance. The data stays on the
   instrument and is used by every test.
2. **Switch the correction on** in this driver: choose **Compensation** and the same **Cable length** as when
   recording. The driver sends `:CVU:LENGTH` and `:CVU:CORRECT` in configure, after the measurement speed.

With Compensation `None` nothing is sent; the reset of the CVU at run start and when leaving the branch switches the
corrections off.

---

### Parameters:

- **SweepMode**: `None`, `Frequency in Hz` or `Voltage bias in V`. The quantity set by the sweep value.
- **StepMode**: `None`, `Frequency in Hz` or `Voltage bias in V`. The quantity set by the step value. It must differ
  from the sweep mode.
- **ValueRMS**: RMS level of the AC voltage in V, default `0.02`; 0.01 V to 0.1 V for the 4210-CVU, 0.01 V to 1 V for
  the 4215-CVU.
- **ValueBias**: DC bias in V, default `0.0`.
- **Frequency**: AC frequency in Hz, at least 1 kHz. Values that round to 1000 Hz are sent as 1000 Hz. A 4210-CVU uses
  the nearest of its discrete frequencies.
- **Integration**: measurement speed `Fast`, `Normal` or `Quiet`.
- **Trigger**: `Internal` only.
- **TriggerDelay**: pause in s in configure, after the frequency is set and before the DC bias is set, default `0.1`.
  With LPTlib it is the `rdelay` function; with KXCI the driver waits itself.
- **Range**: `Auto` only.
- **List sweep** (KXCI only, with the sweep value **List sweep**): type `Sweep` (start value, end value, and step width,
  linear or logarithmic points) or `Custom` (comma-separated values), **dual sweep**, and **Delay time in s**.
- **Compensation** (KXCI only): `None`, `Open`, `Short`, `Open + Short` or `Open + Short + Load`. The corrections
  switched on; the data must be recorded before, see "Connection compensation via KXCI".
- **Cable length** (shown with a compensation): `1.5 m`, `3.0 m` or `0 m`, the same as when the compensation data was
  recorded. `3.0 m` is also the setting for a switching matrix.

---

### Measurement Output:

- **R**: resistance in Ohm.
- **X**: reactance in Ohm.
- **Frequency**: frequency in Hz. With LPTlib the frequency sourced during the measurement; with KXCI the set
  frequency, as KXCI user mode cannot read it back.
- **Voltage bias**: DC bias in V. With LPTlib the DC bias sourced during the measurement; with KXCI the set DC bias.
- **Time stamp**: time stamp in s of every point, only in a list sweep.

In a list sweep, all outputs are lists with one value per point, and frequency and DC bias are those reported by the
card.

---

### Known limitations:

- Only the RjX measurement model (resistance and reactance) is used.
- Only one CVU card (`CVU1`) can be used, as the LCRmeter module has no channel selection yet.
- The measure range is always auto range.
- Via KXCI, a 4210-CVU coerces a frequency between its discrete frequencies to the nearest one, while the returned
  frequency of a single point measurement is the set value.
- List sweeps sweep the DC bias only and need KXCI.
- Connection compensation needs KXCI; the LPTlib server does not support it yet. The custom cable length and the CVIV
  cable settings of the 4200A-SCS are not offered.
