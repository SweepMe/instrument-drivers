# Yoctopuce Yocto-Volt

Reads the voltages of the two isolated inputs of a Yoctopuce Yocto-Volt USB module.

## Requirements

- The module is connected via USB. The Yoctopuce Python library is included in the driver.
- The **Port** field lists the connected Yocto-Volt modules by their logical name or serial number.

## Parameters

- **Sensor1**, **Sensor2**: select the inputs that are read.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Voltage1 | V | voltage of input 1, if selected |
| Voltage2 | V | voltage of input 2, if selected |

A selected input that goes offline during the run returns NaN.

## Notes

- The run stops at the start if a selected input is not online.
- Library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
