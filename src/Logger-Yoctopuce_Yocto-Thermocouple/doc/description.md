# Yoctopuce Yocto-Thermocouple

Reads the temperatures of the two thermocouple inputs of a Yoctopuce Yocto-Thermocouple USB module.

## Requirements

- The module is connected via USB. The Yoctopuce Python library is included in the driver.
- The **Port** field lists the connected Yocto-Thermocouple modules by their logical name or serial number.

## Parameters

- **Sensor type**: thermocouple type, `Type K`, `E`, `J`, `N`, `R`, `S` or `T`. It is set for all selected inputs at
  the start of the run.
- **Temperature unit**: `°C`, `K` or `°F`; the module returns the temperatures in this unit.
- **Sensor1**, **Sensor2**: select the inputs that are read.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Temperature1 | the **Temperature unit** | temperature of input 1, if selected |
| Temperature2 | the **Temperature unit** | temperature of input 2, if selected |

A selected input that goes offline during the run returns NaN.

## Notes

- The run stops at the start if a selected input is not online.
- Unit and thermocouple type stay set in the module after the run until it is powered off; the driver does not
  save them to the flash memory of the module.
- Library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
