# Optem LampLink2ps

Driver for the Optem LampLink2ps lamp controller, used with the Switch module.

## Requirements

- Connection via a COM port, 9600 baud, `CR LF` as termination.

## Parameters

- **SweepMode**: only `None`; the module switches the lamp, it does not sweep.
- **Mode**: `Brightness` uses the value of **Brightness in %**, `Preset` uses the preset index of **Preset**.
- **Brightness in %**: brightness used in mode `Brightness`. It is sent as an integer.
- **Preset**: preset index used in mode `Preset`.

## Behaviour

- The lamp is switched on when the module becomes part of the active branch and switched off (brightness 0 %) when
  it is no longer part of it.

## Measurement Output

| Variable | Unit |
|---|---|
| Brightness | % |

The output is the sweep value of the module; with **SweepMode** `None` it is empty.

## Commands

The driver offers the commands `set_brightness`, `get_brightness`, `set_preset`, `query_zoom`, `switch_on` and
`switch_off`, e.g. for a CustomFunction script or pysweepme.
