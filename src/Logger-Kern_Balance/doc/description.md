# Logger Kern Balance

This driver reads the weight of balances, scales and terminals from KERN & SOHN, whether it is stable and whether the
balance is overloaded, and can calculate a flow rate from the change of the weight.

It supports devices with the KERN communication protocol (KCP) and, as a fallback, older devices with the protocol of
the commands t, w and s (tws). The driver finds out the protocol when it connects.

**Models with KCP:** KIB-TM, KFB-TM, KFN, PCB

**Models with tws protocol:** 572, 573, KB, DS, FKB, FKT, IKT, PKT

---

### Requirements:

- Supported interfaces:
  - RS-232 (**COM** port)
  - USB via a USB-RS232 adapter (virtual COM port)
  - Ethernet with a serial-to-Ethernet adapter (**SOCKET** port)
- COM port settings: baud rate 9600 (factory default of most models), 8 data bits, 1 stop bit, parity none. The
  terminator is CR/LF.
- Ethernet settings: factory default IP address 192.168.178.150, subnet mask 255.255.255.0, fixed TCP port 23. The IP
  address can be changed on the device. Example port string in the Logger module: `192.168.178.150:23`.
- Some models must be switched to KCP in the instrument menu, e.g. "P9 Prt" -> "oPt" -> "ModE" -> "KCP".
- Switch off any automatic sending of data (as used with a printer); it interferes with the communication.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- On connect, the driver queries the software identification (`I5`). A balance that answers uses KCP, all others are
  driven with the tws protocol. The short port timeout of 0.1 s keeps this check quick.
- With KCP, the identification is queried again and the selected weight unit is sent (`U g` or `U kg`) at the start
  of a run.
- During a run, the actions "tare" and "zero" can be triggered, e.g. from a control widget or the Condition module.
- The weight is requested in the phase "measure" and read in "read_result". With "Read stabilized", the driver
  already waits for a stable weight in the phase "adapt", so that the time between request and reading stays short
  and the time stamp of the Time module matches better. If the weight changes again, the driver waits in
  "read_result" until it is stable.

---

### Parameters:

- **Weight unit**: g or kg, the unit of the returned weight. With KCP, it is also sent to the balance.
- **Read stabilized**: wait until the balance reports a stable weight. The time stamp of the Time module may then lie
  before the actual reading, as the balance needs time to stabilize.
- **Initial tare**: tare the balance (with load) at the start of a run.
- **Initial zero**: set a new zero (without load) at the start of a run. The tws protocol has no zero command; the
  driver then subtracts the weight at the start of the run itself.
- **Flow calculation**: also return a flow rate, calculated from the difference of the last two readings.
- **Time unit**: s, min or h, the time base of the flow rate; shown only with "Flow calculation".

---

### Measurement Output:

- **Weight** in the selected weight unit.
- **Stable**: whether the balance reported the weight as stable, also if the weight was read without waiting.
- **Overload**: whether the balance is overloaded (tws protocol only); None for KCP.
- **Flow** in the selected weight unit per time unit, e.g. g/s or kg/min; only with "Flow calculation". The first
  flow uses the weight read at the start of the run.

---

### Known limitations:

- With the tws protocol, "Initial zero" and the action "zero" stop the run with a TypeError: the software zero stores
  the whole reading instead of the weight.
- With the tws protocol, the driver reads two lines after the first weight request (one after each repeated request
  while waiting for a stable weight), and a weight sent in kg is taken as g.
- The overload state is not evaluated for KCP.
- "Read stabilized" waits as long as the balance reports an unstable weight; only a stop of the run ends the wait.
- The answer of the identification query is not checked, so any answer to `I5` selects KCP.
