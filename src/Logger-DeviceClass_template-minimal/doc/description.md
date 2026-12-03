# Logger DeviceClass template (minimal)

The smallest Logger driver: it returns the constant value `1` as **Variable** at every measurement point. Copy the
folder, rename it to `Logger-<Manufacturer>_<Model>` and fill in `measure()` and `call()`.

---

### Requirements:

- No instrument and no port. No further libraries are needed.

---

### Measurement Output:

- **Variable** (unit): the constant `1`.
