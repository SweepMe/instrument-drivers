# Switch (Coherent Chameleon)

**Module**: Switch

## Description

Controls the wavelength, the external shutter and the alignment mode of a Coherent Chameleon Ti:sapphire laser
over RS-232. The driver was developed for the Chameleon Ultra II and uses the command set that the Chameleon Ultra
and Chameleon Vision share.

**Safety warning**: the user is responsible for the safe operation of the laser and for checking that the laser is in
a safe state after each SweepMe! run.

## Requirements

- The RS-232 port of the laser power supply connected to a COM port of the PC (straight serial cable, no
  handshaking). The driver uses 19200 baud, the factory setting of the laser; set the baud rate of the laser or the
  port properties of SweepMe! so that both match.
- The key switch of the laser in the ON position and the laser switched on. Otherwise the run stops in `initialize`.

## Usage

1. Add the Switch module, select this driver and the COM port of the laser.
2. The **SweepMode** is `Wavelength in nm`. Sweep the wavelength in whole nanometers; a value with decimals stops the
   run with an error.
3. At the start of the run the driver switches off the echo and the prompt of the RS-232 interface, reads the active
   faults into the debug log and checks the key switch and the laser state. When the module is entered, it sets the
   alignment mode, opens the shutter if selected and switches the laser on.
4. After each new wavelength the driver waits up to 30 s until the laser has finished tuning; a laser that does not
   finish stops the run with an error. Then it waits for the modelock up to **Modelock search timeout in s**. A laser
   that does not modelock in time only writes a warning to the debug log, and the variable **Mode locked** is False.
5. At the end of the run the shutter is closed.

The buttons of control widgets and the remote interface can call `close_shutter`, `open_shutter`, `set_laser_on` and
`set_laser_on_standby`.

## Parameters

- **Close shutter while tuning**: close the shutter before a wavelength change and open it again after the tuning and
  the modelock search; opening it checks that the laser is on.
- **Open shutter at start**: open the shutter when the sequencer enters a branch with the laser.
- **Close shutter at end**: close the shutter when the sequencer leaves a branch with the laser.
- **Modelock search timeout in s**: how long to wait for the modelock after the tuning, 0 or more.
- **Alignment mode**: set the laser to the alignment mode. The wavelength cannot be changed in this mode, so the driver
  leaves it for each wavelength change and enters it again afterwards. As leaving the alignment mode increases the
  power, **Close shutter while tuning** is always used with the alignment mode.

## Measurement Output

- **Wavelength** (nm): the last commanded wavelength as reported by the laser.
- **Shutter open**: whether the external shutter is open.
- **Power** (mW): the output power reported by the laser.
- **Mode locked**: whether the laser modelocked after the last wavelength change; None before the first
  change.

## Known limitations

- The laser sets a wavelength beyond its tuning range to the nearest limit without an error.
- If the laser is still in the alignment mode after the driver tried to leave it, the wavelength is not changed and
  no error is raised.
- The run can be stopped while the driver waits for the tuning or the modelock; the shutter then stays closed.
