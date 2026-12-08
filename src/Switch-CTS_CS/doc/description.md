# Switch (CTS CS climate chambers)

**Module**: Switch

## Description

Controls a CTS CS climate chamber over its ASCII protocol on TCP/IP: sets temperature, humidity and compressed air,
starts and stops the chamber, and returns the measured channels together with a "reached" state for multi-step
recipes.

## Requirements

- A direct Ethernet connection between the PC and the chamber. Give the PC a static IP address in the network of the
  chamber, e.g. 10.10.1.200.
- The chamber accepts at most 5 TCP/IP connections. The TCP port is always 1080 (fixed in the driver).
- COM port communication is not supported.

## Usage

- Enter the IP address of the chamber in **Port** (the default IP address of the chamber is 10.10.1.5).
- Starting a run also starts the climate chamber; at the end of the module's use the chamber is stopped.
- Temperature, humidity and compressed air are optional. If a value is entered, it is sent to the chamber; an empty
  field or "-" leaves the chamber's setting as it is.
- The temperature ramp rate is calculated from the current and the new temperature set value and the hold time, so
  that the new set value is reached at the end of the hold time. Without a hold time the ramp rate is 999.9, the
  fastest possible.
- The humidity ramp rate is always set to the fastest value, so the chamber goes to the new humidity immediately.
- Use the parameter syntax {...} to change the parameters during a run.
- The variable **reached** allows processes with several steps, e.g. with the module Condition to proceed to the next
  step of a recipe: it is True when the hold time has passed and, if a temperature is set, the reference temperature
  is within 2 °C of the set value and, if **Reach humidity** is checked, the humidity is within 2 %rF of the set
  value. Once reached, the hold time starts again, so a following step with the same hold time waits again.

## Parameters

- **Port**: IP address of the chamber.
- **Temperature in °C**: new temperature set value; empty or "-" to keep the current one.
- **Humidity in %rF**: new humidity set value; empty or "-" to keep the current one.
- **Reach humidity**: "1" or "True" to include the humidity in **reached**; needs a value in **Humidity in %rF**.
- **Compressed air**: "On", "on" or "1" to switch the compressed air on, "Off", "off" or "0" to switch it off, empty
  or "-" to leave it as it is.
- **Hold time in min**: time the step must last before it is reached; empty, "-" or "0" applies the new set values
  immediately.
- **Reference temperature**: sensor that decides whether the temperature is reached, `Temper` (the chamber's
  temperature channel) or `Pt100 movable`.

## Measurement Output

| Variable | Unit | Meaning |
|---|---|---|
| Temperature | °C | chamber temperature (A0) |
| Humidity | %rF | relative humidity (A1) |
| Pt100 movable | °C | movable Pt100 sensor (A2) |
| TempSupplyAir | °C | supply air temperature (A3) |
| TempExhAir | °C | exhaust air temperature (A4) |
| HumidSupplAir | %rF | supply air humidity (A5) |
| HumidExhAir | %rF | exhaust air humidity (A6) |
| Water storage | l | water storage (A7) |
| Dew point | °C | dew point (A8) |
| Compressed air | | state of the compressed air |
| Remaining hold time | min | time until the hold time has passed; negative once passed |
| reached | | True when hold time, temperature and (optionally) humidity are reached |

Limits of the reference chamber: temperature channels -48 °C to 185 °C, humidity 0 %rF to 98 %rF (supply and exhaust
air 5 %rF to 98 %rF), dew point -50 °C to 150 °C.

## Communication commands

- `get_identification()`, `get_software_version()`, `get_instrument_time()`, `get_status()`
- `get_program_number()`, `set_program_number(program_number)`: 0 switches off any running program.
- `get_analog_channel(channel)` for a channel name of the table above, `get_analog_channels()` (command `Aa`, needs a
  firmware that supports it), `set_analog_channel(channel, analog_set_value)` by number (0 temperature, 1 humidity).
- `set_temperature(temperature)`, `get_temperature_set()`, `set_humidity(humidity)`, `get_humidity_set()`
- `set_temperature_ramp_rate(temperature_ramp_rate)` and the separate heating and cooling setters, in K/min,
  0.1 to 999.9; `get_temperature_ramp_rates()`, `get_temperature_ramp_parameters()`. The same for humidity in %rF/min.
- `start_chamber()`, `stop_chamber()`, `set_compressed_air(compressed_air)`,
  `set_digital_channel(digital_channel, digital_state)` with the channel command, e.g. `s7`; `get_digital_channels()`
- `read_error_number()`, `read_error_messages()`

## Known limitations

- Each CS climate chamber comes with its own configuration of registers, so the driver will hardly work with another
  chamber by plug and play. Create a copy of the driver and adapt the channel tables at the top of `main.py` to the
  register addresses of the programming manual that came with your chamber.
- The configuration file template `Switch-CTS_CS.ini` lists channel addresses but is not read by the driver.
