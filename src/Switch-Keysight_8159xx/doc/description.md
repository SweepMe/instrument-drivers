# Switch Keysight 8159xx

This driver sets the routes of the Keysight 8159xx optical switch modules. The modules are installed in
a Keysight (Agilent) 816x Lightwave Measurement System mainframe, which is the instrument the driver
talks to. The discontinued 81591A/S, 81592A/S, 81594A/S and 81595A/S modules are supported as well.

---

### Requirements:

- The mainframe must be connected via **GPIB**, **COM** or **TCPIP** (LAN).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- The driver uses the communication commands of pysweepme and needs SweepMe! 1.6.1.5 or newer.

---

### Usage:

- A route connects a left port with a right port and is written as `LeftPort:RightPort`, e.g. `A:1`
  for left port A and right port 1. Several routes are separated by a semicolon, e.g. `A:1;B:2`.
- To set a route once before the measurement starts, enter it in **Route**. It is set when the module
  is configured. Leave it empty to keep the current route.
- With **SweepMode** `Route`, each sweep value is a route string that is set for each measurement
  point.
- At the start of the run the driver reads the available left and right ports of the module and
  refuses routes with other ports. A route that is already set is not sent again. After each route the
  driver waits until the instrument reports that the operation is complete.

---

### Parameters:

- **Slot**: slot of the mainframe in which the switch module is installed, e.g. `1`.
- **Channel**: switch of the module, `1`, or `2` for the second switch of a dual module.
- **SweepMode**: `Route` to set the route given by the sweep value, or `None`.
- **Route**: route that is set before the measurement starts, e.g. `A:1`. Empty to set no route.

---

### Returned values:

- **Route**: the current route as reported by the instrument, e.g. `A,1`.

---

### Limitations:

- A left port must be a single letter and a right port a single digit.
- Not tested with every module of the series.
