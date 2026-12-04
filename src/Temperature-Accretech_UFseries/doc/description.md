# Accretech UF series (Temperature)

Driver for the chuck temperature of Accretech UF series wafer probers, used with the Temperature module. It can run
next to the driver WaferProber-Accretech_UFseries on the same GPIB port.

## Requirements

- Connection via GPIB. The prober signals the end of commands with service requests (SRQ), which the driver waits
  for.
- SweepMe! 1.6.1 or later (Python 3.14, 64 bit); earlier versions use the previous driver release.

## Parameters

- **SweepMode**: `Temperature` sets the chuck temperature to the sweep value, `None` only measures.
- **TemperatureUnit**: only `°C`. The prober accepts temperatures from -55 °C to 200 °C.
- **IdleTemperature**: temperature that is set at the end of the branch. Empty means that the temperature is not
  changed.

## Behaviour

- At the start, the alarm of the prober is reset.
- A temperature is only sent if it differs from the current target temperature of the prober.
- The driver does not wait until the temperature is reached.

## Measurement Output

| Variable | Unit |
|---|---|
| Temperature | °C |

The measured chuck temperature.

## Commands

The driver offers the command `measure_temperature`, e.g. for a CustomFunction script or pysweepme.
