# Switch (Zaber Motion)

**Module**: Switch

## Description

Moves motorized Zaber stages to absolute positions using the Zaber Motion Library. Modern Zaber devices communicate
in the ASCII protocol, which this driver uses. Linear and rotary stages are supported.

## Requirements

- The Zaber Motion Library (`zaber-motion`) is included with the driver.
- COM port: the baud rate is fixed to 115200.
- Each daisy-chained device needs a unique device address, which can be set with Zaber Console or Zaber Launcher.

## Usage

- **Port**: the COM port of the device chain. Alternatively, enter the Cloud ID of a Zaber Virtual Device
  (<https://software.zaber.com/virtual-device/home>); all communication then runs via the web service of the
  Virtual Device.
- At first use, the driver contacts the Zaber server to download information about the device, e.g. for the unit
  conversion.
- The only SweepMode is `Absolute position`; the sweep value is the target position in the selected unit.
- At the start of the run the axis is unparked. If no reference position is known (warning flag `WR`), the axis is
  homed first, and the driver waits for the homing before the sweep starts.
- At the end of the run the driver waits for the last movement, stops and parks the axis, and goes home if selected.
- The velocity can be changed externally with Zaber Console or Zaber Launcher.
- Stopping the run ends the waiting for a movement; the axis is then stopped.

## Parameters

- **Channel**: the device address in the daisy chain (1 to 255).
- **Axis**: the axis number of the device (1 to 4). Linear stages have one axis.
- **Unit**: `steps` (native), `m`, `cm`, `mm`, `µm`, `nm`, `inch`, `deg`, `°` or `rad`. `deg` and `°` are the same.
- **Reach position**: if checked (default), the driver waits until the stage has reached the new position before the
  measurement continues. If unchecked, the set position can be changed quickly, e.g. when the stage is controlled
  with sliders or external values.
- **Go home after run**: moves the axis to its home position at the end of the run.

## Outputs

- **Position**: the current position of the axis in the selected unit.

## Limitations

- Several instances of the driver can share one port (one per device address and axis); the connection is opened once.

## Privacy policy

When a run starts, the driver contacts the Zaber server to download device-specific properties from a database, as
needed for the unit conversion. The data is stored locally in the public SweepMe! folder `DataDevices`, and the online
database is contacted again only for a new device. With a Virtual Device, the driver also communicates with the
Zaber server. Before using the driver, please read Zaber's privacy policy (<https://www.zaber.com/privacy-policy> and
<https://software.zaber.com/privacy-policy>).

## Programming manual

<https://www.zaber.com/software/docs/motion-library/ascii/>

## Commands

In Instrument Control the driver offers `get_identification`, `get_device_addresses`, `unpark`, `park`, `home`,
`stop`, `get_warning_flags`, `set_position`, `get_position`, `is_busy` and `reach_position`. The position commands
take the unit as one of the labels of the **Unit** parameter.
