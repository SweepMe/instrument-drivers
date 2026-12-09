# Advanced Microfluidics: AMF LSPone-Series

## Setup

This driver communicates with AMF LSPone-Series pumps using the `amfTools` library. It might be compatible with other products (RVMFS, RVMLP, SPRM, and LSPone) as well. It requires an installation of ftd2xx64.dll, which can be found here: https://ftdichip.com/drivers/d2xx-drivers/

## Parameters

- **Volume**: Use positive values to pump in, and negative values to dispense.
- **Flow rate**: Flow in µl/min set by the user. 
- **Valve**: Target valve index (integer).
- **Valve mode**: Movement strategy for valve changes: *Shortest Way*, *Clockwise*, or *Counter-Clockwise*.
- **Speed**: The device has 3 speed modes that can be used to set the flow rate.
- **Syringe volume**: Syringe capacity in µl used for flow-rate calculations.
- **Plunger force**: Force profile for the plunger.
- **Microstep resolution**: Motor microstep configuration used for precise positioning.
- **Wait for pump finish**: When enabled, the driver will block further sequencer steps until the pump operation completes. Disable this option if you want to run measurements while pumping.
- **Empty on start**: If enabled, the pump will empty any residual liquid in the selected valve with the selected speed at the start of the sequence.

## Returned Variables

- **Valve position** — current valve index (integer).
- **Flow rate** — measured flow rate in µl/min.
- **Plunger current** — motor/plunger current reported by the device (unit depends on device firmware).

## Behavior & Notes

- The driver normalizes flow rates to `µl/min` internally and converts values for display and configuration according to the selected volume/time units.
- You can use the `ParameterSyntax` (F3) to vary volume and flow rate parameters dynamically during a sequence.
- The start of the pump is currently triggered in `signin` using the configured volume (see `pump_volume`). See the wiki (F1) for details on the sequencer procedure.

## Commands

In Instrument Control and scripts the driver offers `get_identification` (product family, serial number and firmware
version), `is_homed`, `home`, `pump_volume`, `set_plunger_position`, `stop`, `is_pump_busy`, `wait_for_pump`,
`set_flow_rate`, `get_flow_rate`, `set_valve`, `get_valve_position`, `get_plunger_current`,
`set_microstep_resolution`, `set_syringe_volume` and `set_plunger_force`. `set_flow_rate` uses the speed mode and
syringe volume of the GUI, `set_valve` its valve mode.
