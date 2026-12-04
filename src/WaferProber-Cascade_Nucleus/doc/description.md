# WaferProber Cascade Nucleus

This driver steps a wafer prober controlled by the Cascade Microtech Nucleus software through the dies and subsites
of the loaded probe plan. At each position it separates the contacts, moves to the die and subsite, contacts again
and returns the die index, the die coordinates, the subsite index and the chuck position.

---

### Requirements:

- The prober must be connected via **GPIB**. The driver addresses the chuck with device ID 2, as used by the Elite
  Series, Summit 12000-Series, S300 and Alessi 6100.
- No further libraries are needed. Communication is handled by the SweepMe! port manager.
- A probe plan with dies marked for testing and active subsites must be loaded in Nucleus.

---

### Usage:

- Press **Update** in the WaferProber module to read the dies marked for testing (as `x,y`) and the active
  subsites (as `<index>#<label>`, or `<index>` for a subsite without label) of the loaded probe plan. Wafers are not
  supported; the wafer table stays empty.
- Select the dies and subsites to measure, or use `Current die` and `Current subsite` for the position the prober
  is at. A die can also come from a parameter of another module, in the form `x,y`.
- On connecting, the driver selects the SUMMIT command set (`$:set:mode summit`) and lets Nucleus answer `COMPLETE`
  after each operation (`$:set:resp ON`).
- When the module is configured, the contacts are separated if they are in contact, and the file name of the loaded
  probe plan is written to the logbook.
- For each position, the driver separates the contacts if needed, moves to the die and subsite
  (`:mov:prob:abs:loc <x> <y> <subsite index>`), raises the chuck to contact height, checks that the contacts are
  made, and reads die coordinates, die index and chuck position.
- At the end of the module, the contacts are separated if they are still in contact.
- The run stops if Nucleus answers anything other than `COMPLETE` to an operation, or if separating or contacting
  did not succeed.

---

### Parameters:

The WaferProber module provides all fields; the driver has no parameters of its own.

---

### Measurement Output:

- **Die**: the index of the current die.
- **Die x**, **Die y**: the x and y index of the current die.
- **Subsite**: the index of the current subsite.
- **x**, **y**, **z** in mm: the absolute chuck position.

---

### Known limitations:

- Each position needs a die and a subsite: select at least one subsite, or use `Current subsite`.
- The driver does not separate the contacts in signout. If a module above the WaferProber module changes a value
  (e.g. a temperature) while the prober stays at one position, the contacts are separated only right before the
  next move.
- The module's buttons to load and unload wafers, step to a die or subsite, contact and separate are not supported.
- `*rst` is not sent, as it is unclear which settings it resets, in the worst case the whole probe plan.
