# Switch OWIS PS10-32

This driver moves the axis of an OWIS PS10-32 positioning controller to the sweep value. The sweep value is a position
in motor steps; after each move the driver reads the position counter and returns it. Several PS10-32 connected over
their CAN bus can be used through the one controller at the PC.

---

### Requirements:

- The controller at the PC is connected via its USB interface, which appears as a **COM** port (9600 baud).
- No further libraries are needed. Communication is handled by the SweepMe! port manager.

---

### Usage:

- Add one Switch module per axis, i.e. per PS10-32, and select **SweepMode** `Position`. The sweep values are
  positions in steps.
- At the start of the run the driver sets the answer format (`TERM=1`) and the command end (`COMEND=0`, carriage
  return), asks the controller at the PC for its CAN-bus address (`?SLAVEID`), and puts that address in front of every
  further command. It then sets the motor type, uses the MINSTOP switch as reference switch, activates all limit
  switches, selects absolute positions, initializes the axis (`INIT1`), frees a limit switch the axis may still be in
  (`EFREE1`) and switches the motor off.
- When the module is configured, the position limits (**Limit, min**, **Limit, max**) are written to the controller
  and their monitoring is switched on.
- With **Home @ start**, the axis moves to its reference switch once per run (reference mode 2: reference switch,
  then the next index impulse), and the position counter is set to 0 there.
- For each sweep value the driver switches the motor on, moves to the sweep value minus **offset**, waits until the
  axis is at rest and switches the motor off again.
- A target position outside the limits moves the axis to the nearest limit instead, as in earlier versions; the driver
  writes a debug message naming the position and the limits.
- The wait for the axis ends when the axis reports `O` (motor off), `R` (ready) or `L` (stopped at a hardware limit
  switch). After 200 s, or when the run is stopped, the axis is stopped with `STOP1`.
- After each command the driver reads the message buffer of the controller (`?MSG`) and writes every answer other than
  `00` to the debug log.
- At the end of the run the motor is switched off.

---

### CAN bus:

- The controller at the PC is the master and uses CAN-OUT. A slave uses CAN-IN to connect to the master and CAN-OUT
  to the next slave.
- Switch on the slaves first and the master last.
- Put an unconnected COM port adapter at CAN-IN of the master.

---

### Parameters:

- **SweepMode**: `Position`, in steps.
- **Mode**: `Translation` or `Rotation`. Informative only; the driver works in steps in both cases.
- **Motor type**: `1 - Step motor`, sent as `MOTYPE1=1`.
- **Controller**: `Master` for the PS10-32 at the PC, or `Slave00` to `Slave99` for a PS10-32 on the CAN bus with
  that address. All modules of one CAN bus use the COM port of the master.
- **Home @ start**: move to the reference switch once per run and set the position to 0 there.
- **Limit, min**, **Limit, max**: the position limits in steps, default 0 and 1950000.
- **offset**: in steps; the axis moves to the sweep value minus the offset.

---

### Measurement Output:

- **Position**: the position counter of the axis after the move, in steps. The offset is not added back.

---

### Communication commands:

- `get_identification()`: the firmware version (`?VERSION`); `get_slave_id()`: the CAN-bus address (`?SLAVEID`).
- `set_terminal_mode(terminal_mode)`, `set_command_end(command_end)`: answer format and command end.
- `set_motor_type(motor_type)`, `set_reference_switch_mask(...)`, `set_reference_switch_polarity(...)`,
  `set_limit_switch_mask(...)`, `set_limit_switch_polarity(...)`: setup of the axis; the masks are bit strings
  `<MAXSTOP, MAXDEC, MINDEC, MINSTOP>` such as `"1111"`.
- `set_absolute_mode()`, `initialize_axis()`, `release_limit_switch()`: `ABSOL1`, `INIT1`, `EFREE1`.
- `set_motor(motor)`: motor power on (`MON1`) or off (`MOFF1`).
- `set_position_limit_mask(position_limit_mask)`, `set_position_limit_min(...)`, `set_position_limit_max(...)`:
  position limit monitoring, bits `<MAXDEC, MINDEC>`, and the limits in steps.
- `start_reference_run(reference_mode)`: reference modes 0 to 7 of the user manual.
- `set_position_counter(position)`, `set_target_position(target_position)`, `start_motion()`, `stop()`.
- `get_axis_status()`: the state letter of the axis (`?ASTAT1`); `get_position()`: the position counter in steps.

The former helper methods `write(msg)` and `query(query, slave)` are replaced by these commands.

---

### Known limitations:

- Only axis 1 and step motors are offered.
- The driver works in motor steps; a calibration to mm or degrees is not applied.
- If the axis reports another state, e.g. `E` after a motion error, the driver waits until the 200 s timeout.
- The parameters are sent at every run and not saved to the EEPROM of the controller.
