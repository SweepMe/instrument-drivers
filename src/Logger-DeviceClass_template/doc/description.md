# Template for a Logger driver

---Modify this description text later to guide your users---

This file, `doc/description.md`, is the documentation of a driver. SweepMe! shows it behind the help icon of the
module. Write it in Markdown: which models are supported, how to connect them, what the parameters do and what the
limits are.

### This example shows

- how to define variables and units
- how to define plottype and savetype
- which functions SweepMe! calls during a measurement, each one printing its name to the debug log
- how to create your own GUI with `update_gui_parameters` and read the user's input with `apply_gui_parameters`
- how to use the port manager or to create your own port objects
- how to use the driver from a Python script with pysweepme (`examples/example.py`)

### Parameters

| Parameter | Widget | Meaning in this template |
|---|---|---|
| String | text field | any text |
| Check | check box | a switch |
| Combo | dropdown | one of five choices |
| Int | spin box | an integer |
| Float | double spin box | a floating point number |
| Data path | file picker | a path selected by the user |

### Returned values

Variable1 to Variable4, random numbers between 0 and 1.

The instruction for writing drivers is `DRIVER_GUIDE.md` in the instrument-drivers repository on GitHub
(https://github.com/SweepMe/instrument-drivers).
