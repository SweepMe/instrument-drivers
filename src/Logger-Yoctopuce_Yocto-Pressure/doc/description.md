# Yoctopuce Yocto-Pressure

Reads temperature and barometric pressure of a Yoctopuce Yocto-Pressure USB module.

## Requirements

- The module is connected via USB. The Yoctopuce Python library is included in the driver.
- The **Port** field lists the connected Yocto-Pressure modules by their logical name or serial number.

## Parameters

The driver has no parameters besides the port.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Temperature | °C | temperature of the module |
| Pressure | mbar | barometric pressure |

A sensor that goes offline during the run returns NaN.

## Notes

- The run stops at the start if one of the sensors is not online.
- Library reference: https://www.yoctopuce.com/EN/doc/reference/yoctolib-python-EN.html
