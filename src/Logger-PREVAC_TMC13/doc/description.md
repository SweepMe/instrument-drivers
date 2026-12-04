# PREVAC TMC13

Logger driver for the PREVAC TMC13 thickness monitor controller. It returns thickness, rate and crystal life of one
channel and optionally the pressures of the two vacuum gauge inputs.

## Requirements

- Connection via the COM port of the controller, 57600 baud, PREVAC communication protocol V2.x.
- Enable remote control in the settings of the TMC13. The driver registers as host "SweepMe" (listed in the TMC GUI
  under "Remote Control") and takes over the master role during the run.

## Parameters

- **Channel**: the sensor channel 1 to 6, according to your hardware.
- **Reset thickness**: set the thickness to 0 at the start of the measurement. Off by default to avoid an accidental
  reset while recording.
- **Set tooling**, **Tooling in %**: set the tooling factor (0 to 10000 %) from SweepMe!. Otherwise the value set in
  the TMC13 menu is used.
- **Custom material**, **Name**, **Density in g/cm^3**, **Acoustic impedance in 1e5 g/cm²/s**: set the material from
  SweepMe! (density and acoustic impedance 0.1 to 999.99). Otherwise the material set in the TMC13 menu is used. The
  TMC13 does not keep material changes after the measurement.
- **Read pressure 1**, **Read pressure 2**: read the pressure of gauge 1 and/or 2.

## Measurement output

| Variable | Unit |
|---|---|
| Thickness | nm |
| Rate | A/s |
| XTAL life | % |
| Pressure 1 (if selected) | mbar |
| Pressure 2 (if selected) | mbar |

## Notes

- At the start, the driver reports device errors and warnings, a "Sensor Break!" vacuum gauge (shown near ambient
  pressure) and units differing from A, A/s and mbar in the Debug widget. Change the units in the TMC13 menu.
- The crystal life is calculated from the crystal frequency and the frequency range of the crystal read at the start.
- Several SweepMe! modules can use the same controller; the master role is taken once per port.
