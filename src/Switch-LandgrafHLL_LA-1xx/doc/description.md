# Switch (Landgraf HLL LA-1xx)

**Module**: Switch

## Description

Controls syringe pumps of Landgraf HLL over RS-232. At each point of the run, the driver runs a single phase pumping
program with the rate and volume of the GUI, waits until the program has finished and returns rate, volume and the
dispensed volumes.

Models: LA-100, LA-102, LA-110, LA-120, LA-160, LA-180, LA-190.

## Requirements

- COM port (RS-232) with 19200 baud, 8 data bits, 1 stop bit, no parity.
- The pump in Basic mode (no checksum). Safe mode is not supported yet; it can be implemented on demand.

## Usage

- Select the address of the pump. Controlling several pumps by daisy chaining has not been tried but should work
  with one driver instance per address.
- Enter a negative rate to withdraw and a positive rate to infuse. The volume is always taken as absolute value.
- If you do not like to use the pump at a point, set rate or volume to 0.
- To make rate or volume variable, use the parameter syntax `{...}`; a changed value is sent before the next point.

At the start of the run, phase 1 of the pumping program is set to a pumping rate and phase 2 to stop; diameter and
volume unit are sent. At each point, a running program is stopped, the dispensed volumes are cleared and the program
is run. At the end of the run, the program is stopped.

## Parameters

- **Address** — the network address of the pump.
- **Diameter in mm** — the inner diameter of the syringe, 0.1 mm to 50 mm. Syringes up to 14 mm (smaller than 10 ml)
  usually use microliters, larger ones milliliters.
- **RS-232 protocol** — only `Basic mode`.
- **Rate unit** — `μl / hr`, `μl / min`, `ml / hr` or `ml / min`.
- **Rate** — the pumping rate in the rate unit; the sign selects the direction (negative: withdraw, positive: infuse).
  The pump accepts at most 4 significant digits.
- **Volume unit** — `ml` or `µl`.
- **Volume** — the volume to be dispensed in the volume unit.

## Returns

- **Rate** — the rate read back from the pump, in the rate unit.
- **Volume** — the volume to be dispensed read back from the pump, in the volume unit.
- **Volume, infused** and **Volume, withdrawn** — the dispensed volumes since the start of the point.
- **is finished** — whether the pump neither infuses nor withdraws.

## Limitations

- Each point waits until the pumping program has finished; a stop of the run ends the wait.
- An alarm reply of the pump (for example after a power interruption or a stalled motor) stops the run with an
  unknown status message.

## Commands

In Instrument Control the driver offers `get_identification`, `get_status`, `is_program_done`, `wait_for_program`,
`reset`, `get_address`, `set_basic_mode`, `set_safe_mode`, `run_program`, `stop_program`, `set_phase`, `get_phase`,
`set_phase_function`, `get_phase_function`, `set_diameter`, `get_diameter`, `set_rate`, `get_rate`, `set_volume`,
`get_volume`, `set_volume_unit`, `get_dispensed_volumes`, `clear_dispensed_volume`, `set_pumping_direction` and
`get_pumping_direction`. `get_version` stays available for scripts and answers the same as `get_identification`.
The folder `examples` holds a pysweepme script that runs the pump without SweepMe!.
