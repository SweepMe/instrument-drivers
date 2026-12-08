# Inficon STM-2XM

Reads thickness, deposition rate and crystal life of one or both sensors of an Inficon STM-2XM rate/thickness
monitor.

## Requirements

- Connection via RS-232 (COM). So far only the Sycon protocol with a baud rate of 9600 is supported. In the system
  settings of the monitor, use SMDP address 16 for RS-232. RS-485 (SMDP addresses 17 to 254) is not supported yet.

## Parameters

Per sensor `<n>` (1 or 2):

- **Sensor`<n>`**: read this sensor.
- **Film`<n>`**: the film to use, 1 to 15, or `As is` to use the currently active film.
- **Reset thickness`<n>`**: reset the thickness at the start of the run (off by default, to avoid accidental resets
  when recording).
- **Set Density`<n>`**, **Density`<n>` in g/cm^3**: set the density of the film, 0.40 to 99.99 g/cm³.
- **Set Tooling`<n>`**, **Tooling`<n>` in %**: set the tooling of the film, 10.0 to 999.9 %.

If both sensors are used, make sure that they use different films; otherwise setting the film properties for one
sensor overwrites them for the other. All settings are applied once at the start of the run.

## Measurement Output

Per selected sensor `<n>`:

| Variable | Unit | Description |
|---|---|---|
| Thickness`<n>` | nm | thickness |
| Rate`<n>` | A/s | deposition rate in Å/s |
| XTAL`<n>` life | % | used life of the crystal: 0 % is fresh, 100 % is dead; NaN on XTAL FAIL |
