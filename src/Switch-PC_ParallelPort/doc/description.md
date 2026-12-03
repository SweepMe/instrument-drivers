# Switch PC ParallelPort

This driver sets the 8 data pins D0 to D7 of the parallel port LPT1 of the PC, e.g. to switch relays or to send
trigger signals.

---

### Requirements:

- A parallel port on the mainboard or a PCI card mapped to the standard address 0x378 (LPT1). USB parallel port
  adapters are not supported by InpOut.
- The InpOut driver by Highrez (http://www.highrez.co.uk/Downloads/InpOut32). SweepMe! 1.6 and newer run 64 bit and
  need `inpoutx64.dll` from that package in the `libs` folder of this driver; the shipped `inpout32.dll` only works
  with 32-bit SweepMe!. Installing the InpOut kernel driver needs administrator rights once.

---

### Usage:

- Select `Configuration` as SweepMode and sweep a value from 0 to 255.
- At run start and end all pins are set low.
- Each point sets the pins: pin Di is high if bit i of the value is set, e.g. 5 sets D0 and D2.

---

### Parameters:

- **SweepMode**: `Configuration`.

---

### Measurement Output:

- **Configuration**: the byte that was set.

---

### Known limitations:

- Only LPT1 at 0x378 is supported; the status and control pins are not used.
- Sweep values are cut to an integer; values outside 0 to 255 stop the run.
