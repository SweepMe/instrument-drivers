# Switch (Festo edrive)

**Module**: Switch

## Description

Moves the axis of a Festo edrive motor controller to absolute positions. The driver communicates via
Modbus TCP through the festo-edcon library, which comes with the driver.

## Usage

- Select the IP address of the controller as port (the port manager lists possible TCPIP ports).
- Choose the SweepMode `Absolute position in µm`; each sweep value is a target position in µm.
- At the start of the run the driver acknowledges faults, enables the power stage and runs the referencing if the
  axis is not referenced yet.

## Requirements

- The controller needs a valid parameter set and must be configured for the Modbus protocol with the IP address you
  select.
- If the communication fails, check these settings. If a different interface was used before, restart the
  controller.

## Parameters

- **Velocity** — the velocity of every motion, as configured in the controller's units (default 5000).
- **Reach position** — wait in each step until the target position is reached.
- **Go home after run** — move to position 0 at the end of the run, before the power stage is shut down.

## Returns

- **Position** in µm — the current position.
- **Set position** in µm — the target position of the controller.

## Commands

In Instrument Control the driver offers `acknowledge_faults`, `enable_power_stage`, `shutdown`, `is_referenced`,
`run_referencing`, `set_continuous_update`, `move_to_position`, `stop_motion`, `is_target_position_reached`,
`wait_for_target_position`, `get_set_position` and `get_position`.
