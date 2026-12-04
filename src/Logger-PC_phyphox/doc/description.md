# Logger PC phyphox

This driver reads sensor values from a smartphone running the phyphox app, via the app's remote access over WiFi.

---

### Requirements:

- The phyphox app (https://phyphox.org) on a smartphone, with an experiment chosen and **Allow remote access**
  enabled in the menu of the experiment.
- The computer must be in the same network as the smartphone.
- No further libraries are needed.

---

### Usage:

- Enter the address shown by the phyphox app, e.g. `192.168.0.10:8080`, into the **Port** field.
- Choose the measurement that matches the experiment running in phyphox.
- At run start the data acquisition of the experiment is started; it is stopped at the end of the run.
- Each measurement point reads the latest value of each buffer of the measurement.

---

### Parameters:

- **Port**: address of the smartphone as shown by the app; `http://` is added if missing.
- **Measurement**: `Acceleration`, `Magnetic field`, `Gyroscope`, `GPS`, `Pressure` or `Light`.

---

### Measurement Output:

Depending on the measurement, the time of the latest value in s and the values of the sensor, e.g. for
`Acceleration`: **Time**, **Acceleration x**, **Acceleration y**, **Acceleration z**, **Acceleration abs.** in m/s^2.
A value is NaN if phyphox does not measure or the experiment has no such buffer.

---

### Known limitations:

- With `Magnetic field`, the three components are all named **Magnetic field x**, as in earlier versions.
- With `GPS`, **Altitude** and **Accuracy** carry the unit ° instead of m, and **Sattelites** is misspelled, as in
  earlier versions.
- Timed runs of phyphox are not handled.

---

### Links:

- phyphox remote access: https://phyphox.org/wiki/index.php/Remote-interface_communication
