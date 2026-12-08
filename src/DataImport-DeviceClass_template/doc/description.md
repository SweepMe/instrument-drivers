# DataImport DeviceClass template

A template for DataImport drivers, which load data from files instead of an instrument. Copy the folder, rename it
to `DataImport-<your format>` and fill in the parsing of your file format.

---

### Requirements:

- No instrument and no port. No further libraries are needed.

---

### Usage:

- The DataImport module hands over the path of the file to load as sweep value. `apply()` opens the file, logs every
  line to the debug log and sets the returned values; replace that part with the parsing of your format.
- `call()` returns one value or one list per entry of `self.variables`.

---

### Measurement Output:

- **Variable1** (Unit1), **Variable2** (Unit2): placeholders; the template returns `[1, 2]` and `[3, 4]`.
