# Robot (Simulation Driver)

**Module**: Robot

## Description

A simulated robot with three Cartesian axes x, y and z for developing and testing Robot sequences without hardware.
Moving is instantaneous and there are no travel limits. No instrument connection is required.

## Usage

1. Add the Robot module and select this *Simulation Driver*. The port is `Simulated Port`.
2. Enter the target positions of the axes in mm. An empty field or `nan` keeps the axis where it is.
3. Tick **GoHomeStart** or **GoHomeEnd** to move all axes to the origin at the start or at the end of the run.

## Parameters

- **GoHomeStart** — move all axes to 0 mm at the start of the run (default on).
- **GoHomeEnd** — move all axes to 0 mm at the end of the run (default off).

## Returns

- **x**, **y**, **z** (mm) — the position of each axis.

## Commands

In Instrument Control the driver offers `go_home`, `move_axis`, `move_to`, `get_position` and `get_positions`. They
work without a run, right after connecting.
