# WaferProber (MPI SENTIO)

**Module**: WaferProber

## Description

Steps an MPI wafer prober through the dies and subsites of its SENTIO wafer map. The probe plan (dies of the
stepping route and global subsites) is read from SENTIO with the **Update** button of the WaferProber module. At
every point the driver separates the chuck, steps to the die and subsite, and moves the chuck to contact height.

## Requirements

- MPI SENTIO with remote control enabled.
- One of these connections, selected in the Port field:
  - **TCPIP** (recommended): a VISA resource such as `TCPIP0::127.0.0.1::35555::SOCKET`; needs a VISA runtime.
  - **Socket**: the address of the SENTIO computer as `host` or `host:port`, e.g. `127.0.0.1:35555` (default port
    35555); needs no VISA runtime.
  - **GPIB**: a GPIB resource such as `GPIB0::14::INSTR`. GPIB is slow, and reading the probe plan at the start of a
    measurement can take a long time.
- Commands and answers are terminated with a line feed; the timeout is 20 s.

## Usage

1. Add the WaferProber module, select this driver and the Port.
2. Press **Update** to read the dies and subsites from SENTIO, and select the ones to test, or use "Current die" and
   "Current subsite" to stay at the die and subsite active in SENTIO.
3. Run the sequence. The chuck is in contact while the modules below the WaferProber measure.

## Parameters

- **Light at contact**: `On` keeps the light on when the chuck reaches contact height, `Off` switches it off, `As is`
  leaves the SENTIO setting unchanged.
- **Light at separation**: `On` switches the light on when the chuck reaches separation height, `Off` does not,
  `As is` leaves the SENTIO setting unchanged.
- **SiPh positioners**: `Auto` moves the SiPh positioners `West` and `East` to separation height before every die,
  on stations that have them; `Off` never moves them. In `Auto` the first move of each positioner in a run finds
  out whether the station has it: if SENTIO answers that the command or positioner is unknown, its moves are
  skipped for the rest of the run. Any other error of the first move stops the run; set `Off` then if the station
  has no SiPh positioners.
- **End position**: where the chuck moves after the sequence, after it is separated: `None` (stays), `Home` or
  `Center`.

## Measurement Output

| Variable | Unit | Meaning |
|---|---|---|
| Die index | | index of the die in the stepping route |
| Die x | | column of the die |
| Die y | | row of the die |
| Subsite index | | index of the subsite, NaN if no subsite is selected |

## Known limitations

- Wafers are not handled: the wafer table stays empty and the driver does not load or unload wafers.
- The driver separates the chuck in `apply()` before each step, not in `signout()`.
- The driver offers no `step_to_die`, `step_to_subsite`, `contact` or `separate` for the right-click menu and the
  buttons of the wafer map.
- SENTIO reports errors as numeric codes; the driver stops the run with the code, its name and the SENTIO message.
- The socket connection reads each answer with a single receive call of up to 1024 bytes.

## Communication commands

Usable from Instrument Control and pysweepme scripts without a sequence: `get_identification` (the SENTIO version),
`get_current_die`, `get_current_subsite`, `get_number_of_dies`, `get_die_position`, `get_number_of_subsites`,
`step_to_die_index`, `get_stepped_die`, `move_chuck_separation`, `move_chuck_contact`, `move_chuck_home`,
`move_chuck_center`, `move_siph_separation`, `set_light_off_at_contact` and `set_light_on_at_separation`.
The examples folder holds two pysweepme scripts.
