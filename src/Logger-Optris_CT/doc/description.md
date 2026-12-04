# Optris CT

Logger driver for the Optris CT, CTlaser and CTvideo infrared thermometers. It reads the object temperature and the
temperature of the sensor head, and writes emissivity, transmission, averaging and the aiming laser to the instrument.

## Requirements

- Connection via COM: RS-232, USB or the RS-485 interface board of the instrument.
- The driver uses 115200 baud, the factory default of the instrument. Set the instrument to this baud rate if it was
  changed.
- The instrument must expect checksums for set commands, which it does after every power-on.
- Protocol reference: Optris "CT/CTlaser/CTvideo communication interface" (binary protocol).

## Usage

- Select the COM port of the instrument and, for RS-485, its address.
- The settings are written to the instrument when the module is configured; the temperatures are read at every
  measurement point.
- Laser: the aiming laser can be switched on during the run and/or after the run. Take appropriate laser safety
  measures.

## Parameters

- **Address**: the multidrop address of the instrument, only needed for RS-485 where each unit has a unique address.
  With RS-232 or USB, the instrument answers to any address, so the default 1 can be kept. Addresses 1 to 79 can be
  used; higher addresses are refused because the address prefix (0xB0 plus the address) must fit into one byte.
- **Epsilon**: emissivity of the measured object, in the range 0.1 to 1.1.
- **Transmission**: transmission in the range 0.1 to 1.1, used if the signal is weakened by a medium between the sensor
  and the measured object. The default 1.0 means that nothing attenuates the signal.
- **Temperature unit**: °C, K or °F. The instrument always answers in °C; the driver converts the values.
- **Averaging mode**: Smart averaging (default), Normal or Off. Smart averaging stops averaging when the signal
  changes strongly. Off sets the averaging time to 0 s.
- **Averaging time in s**: between 0.1 s and 65 s; 0.0 s switches averaging off. The instrument stores the time in
  steps of 0.1 s; the driver cuts off smaller digits.
- **Laser on during run**: switch the aiming laser on when the module is configured, otherwise off.
- **Laser on afterwards**: leave the aiming laser on when the module is unconfigured, otherwise switch it off.

## Measurement Output

| Variable | Unit |
|---|---|
| Temperature | selected temperature unit |
| Temperature Head | selected temperature unit |

## Known limitations

- The echo the instrument sends after a set command is read but not compared with the value sent.
- Epsilon, transmission and averaging time are cut off, not rounded, to the resolution of the instrument (0.001 and
  0.1 s).
