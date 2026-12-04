# Robot Dobot MG400

**Module**: Robot

This driver controls **x, y, z** and **r (rotation)** of a Dobot MG400 tabletop robot over its TCP/IP remote
interface. The driver opens its own TCP connections to the dashboard port 29999 and the motion port 30003 of the
robot.

## Requirements

- Robot firmware **1.5.4 or higher**. The driver has been tested with firmware **1.5.6** and **1.7.0**. Firmware below
  **1.6.0.0** has a known issue where the TCP ports occasionally fail to connect or accept commands; update the
  firmware if connecting fails repeatedly.
- The MG400 has two Ethernet ports. The first one uses the fixed IP address **192.168.1.6**, the second one
  **192.168.2.6** as factory default (changeable). Your computer needs a static IP address in the same subnet, set in
  the Windows network connections:
  1. Right-click on your Ethernet network adapter -> **Properties**
  2. Tab **Network** -> **Internet Protocol Version 4 (TCP/IPv4)** -> **Properties**
  3. Select **Static IP Address** and **255.255.255.0** as subnet mask. Use an address that is different from the
     robot but in the same subnet, e.g. `192.168.1.5` when using the first Ethernet port.
- In DobotStudioPro, set Configuration -> Remote Control -> Current Mode = **TCP/IP Secondary Development**.
  Otherwise, the robot accepts the connection but does not answer commands.
- In DobotStudioPro, set the collision response to **pause** (see Collision level below).

## Usage

- Enter the IP address of the robot in the **Port** field (default `192.168.1.6`).
- Insert numbers into the **Axes fields** `x, y, z, r`. An empty field or `nan` keeps the axis where it is. For more
  complex procedures, use the parameter syntax `{...}` to hand over values from other fields.
- The Robot module works best in combination with add-on modules such as **ReadValues** or **TableValues**, where you
  create a list of `x, y, z, r` values and hand them over to the Robot module using the parameter syntax `{...}`.
- Coordinates:
  - **x**: horizontal direction of the robot arm in the home position
  - **y**: horizontal direction perpendicular to x
  - **z**: vertical direction perpendicular to x and y
  - **r**: rotation angle in deg (0.0 to 720.0)
- The home position is fixed at `x = 350 mm`, `y = 0 mm`, `z = 0 mm`, `r = 0 deg`, independent of a home position
  set in DobotStudioPro. Check whether **Go home at start** and **Go home at end** are safe for your setup.
- At the start of each run the driver clears the alarms, enables the robot with the payload and sets the collision
  level and the collision response.
- The **Go home** button of the Robot module connects to the robot but does not run the initialization. If the
  robot is disabled, the driver enables it temporarily for the homing move and disables it again afterwards. If the
  robot is in an error state or has active alarms, the driver reports the alarms instead of moving: clear the error
  first, e.g. by starting a run.
- After each movement the driver polls the position until the target is reached, because the `Sync()` reply of the
  robot can arrive while it is still moving. While waiting, it checks the alarms, the robot mode and whether the
  robot stands still away from the target.
- If a movement fails during the run (a collision, an alarm, a timeout), the robot pauses where it stopped:
  **Go home at end** and the jump-mode move to the movement height at the end are skipped, and the robot is disabled.
  The next run clears the state.
- The driver reads the robot alarms via `GetErrorID()` after each movement and reports them with their official Dobot
  descriptions, e.g. "Controller alarm 17: Inverse kinematics error with no solution" or "Controller alarm 112:
  Collision detection stop". Command responses are checked for their error code, so an alarm or emergency-stop state
  is reported instead of running into an unexplained timeout.
- DobotStudioPro communicates through its own channel (DobotLink) and does not occupy the ports of this driver. It can
  stay open to monitor the robot, but avoid jogging or changing settings there during a run.

Communication commands, e.g. for Instrument Control or scripts:

- `move_linear(x, y, z, r)` starts a linear movement, `sync(timeout)` waits until it is reached, `go_home()`.
- `get_position()` / `get_pose()` return x, y, z in mm and r in deg; `get_robot_mode()`, `read_alarms()`,
  `has_error()` read the state.
- `enable_robot(payload_weight, payload_x_offset, payload_y_offset, payload_z_offset)` (all optional: none, the
  weight alone, or all four), `disable_robot()`, `clear_error()`, `reset_robot()` (stops the robot).
- `set_speed_global(global_speed_factor)`, `set_speed_linear(speed_factor)`,
  `set_acceleration_linear(acceleration_factor)` (1 to 100), `set_collision_level(collision_level)` (0 to 5),
  `set_collision_response_pause()`, `set_payload(payload_weight, payload_inertia)`.

## Parameters

- **Port**: IP address of the robot.
- **Unit**: length unit of x, y and z, mm.
- **Collision level**: sensitivity of the collision detection, 1 (least) to 5 (most sensitive); 0 switches it off.
  The driver also asks the robot to **pause** after a collision. Firmware that does not support this command (it
  answers -10000) keeps the response set in DobotStudioPro, and a note appears in the debug log: set the response to
  "pause" there. Other responses ("stop", "continue after 5 s") can make the robot resume or retract by itself. When
  a collision pauses a movement, the driver reports it within about two seconds and the robot stays at its current
  position.
- **Acceleration factor**: acceleration of linear movements, 1 to 100.
- **Global speed factor**: scales all movements, 1 to 100.
- **Speed factor**: speed of linear movements, 1 to 100. It can be changed at each step using the parameter syntax.
- **Payload weight in kg**, **Payload x offset**, **Payload y offset**: mass of a heavy object attached to the robot
  and its eccentric distance in mm, handed over when the robot is enabled.
- **Use jump mode**: all lateral and rotational movements are made at the movement height: the robot moves up to the
  movement height, then laterally, then down to the target. A change of z alone moves directly.
- **Movement height**: z in mm used for lateral movements in jump mode.
- **Go home at start** / **Go home at end**: move the robot to the home position at the start or the end of a run.

## Measurement Output

| Variable | Unit | Meaning |
|---|---|---|
| x | mm | measured x position |
| y | mm | measured y position |
| z | mm | measured z position |
| r | ° | measured rotation |

## Known limitations

- `get_angles()` does not parse the reply of the robot and fails; use `get_position()` for the position.
- `set_payload()` did not work as expected; the payload is handed over with `enable_robot()` instead.
- Only the **Speed factor** is applied again when a `{...}` parameter changes during a run; other changed fields take
  effect at the next run or branch.
- The firmware version cannot be read remotely.

### Troubleshooting connection problems

If the driver cannot connect at the start of a run, check the following:

1. **Robot still booting**: after power-on, the controller needs about one minute before it accepts TCP
   connections. Wait and start the run again.
2. **Remote control mode**: the robot accepts the TCP connection but does not answer commands if
   Configuration -> Remote Control -> Current Mode is not set to **TCP/IP Secondary Development** in DobotStudioPro.
3. **Network configuration**: the PC needs a static IP address in the robot's subnet (e.g. `192.168.1.5`, subnet mask
   `255.255.255.0`, when using the first Ethernet port with the fixed address `192.168.1.6`).
4. **Another client is connected**: the MG400 only serves the **first** client that connects to each TCP port
   (29999/30003). Further connections are accepted on TCP level but closed again without answering any command; the
   driver reports this as "The robot closed the connection". Make sure no other PC, SweepMe! instance or Python
   script is connected. With a direct PC-to-robot connection the controller freed the port immediately when the
   client process ended (even after a crash) and when its Ethernet link went down (unplugged cable). Behind a
   switch the link stays up when a PC vanishes, and a stale connection may keep blocking the port. Restarting the
   robot frees it reliably.
5. **Old firmware**: see Requirements.

If a movement does not finish and the driver reports a blocked motion queue, the queue can be reopened by sending
`ClearError()` and `Continue()` on port 29999, or by restarting the robot.

If DobotStudioPro cannot connect to the robot and displays "9090 port is occupied by other processes, DobotLink failed
to open":

1. Close DobotStudioPro.
2. Open the Windows Command Prompt as Administrator.
3. Run `netstat -ano | findstr :9090` to check which process uses port 9090.
4. The output should be empty. If not, note the PID (last column) of the process using port 9090, e.g. 12345.
5. Run `taskkill /PID 12345 /F` (replace 12345 with the PID you noted).
6. Verify that port 9090 is free by running the command from step 3 again.
7. Restart DobotStudioPro and connect to the robot again.
