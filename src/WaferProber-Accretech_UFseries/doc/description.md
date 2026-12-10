# Accretech UF series

Driver for the WaferProber module to load wafers, move to dies and subsites and contact them with Accretech
(Tokyo Seimitsu) UF series wafer probers, controlled via GPIB.

## Requirements

- SweepMe! 1.6.1 or newer (64 bit). The driver loads its helper `libs/accretech_uf.py` with `pysweepme.load_source`.
- A GPIB adapter with NI-VISA (or another VISA) that handles Service Requests (SRQ) correctly. The prober reports the
  end of every movement with a status byte via SRQ. Low-cost clones of the NI GPIB-USB-HS can mishandle SRQ.
- The prober's GPIB interface uses CR LF as terminator for commands and answers.

## Usage

- Select the GPIB address of the prober as Port in the WaferProber module.
- Press "Update" to load the probe plan: select a control map `.MDF` file exported with the Device Commander
  software. Its dies in state `PROB` fill the Die table; the wafers found in the cassettes fill the Wafer table. If
  the cassettes have no status yet and no wafer is on the chuck, the wafers are sensed first.
- Wafers are named `C<cassette>W<slot>`, e.g. `C1W3`. Dies are given as `<x>,<y>` index. Subsites are given as
  `A<x>,<y>`, the position relative to the start position of the die in µm (or 0.1 mil, depending on the system
  settings of the prober).
- With several wafers, the next wafer is preloaded onto the subchuck while the current one is probed.
- At the start of the run, a wafer on the chuck is unloaded and the lot process starts with the first selected wafer.
  At the end of the run, the chuck is lowered and the lot process is terminated, bringing all wafers back to the
  cassette (1-2 minutes).
- With "Current wafer", the wafer on the chuck stays and is not unloaded at the end. "Current die" can only be used
  together with "Current wafer".
- The right-click actions "Load wafer" and "Unload wafer" of the Wafer table, "Step to die" of the Die table and the
  wafer map, and "Step to subsite" of the Subsite table are supported. The "Contact" and "Separate" buttons of the
  wafer map raise and lower the chuck. Each step separates the chuck first. "Step to subsite" takes only subsites
  `A<x>,<y>` and steps to the current die first if the driver does not know the start position of the die.
- "Current die" can be combined with subsites `A<x>,<y>`: the chuck steps to the current die first to find its start
  position.
- Temperature-Accretech_UFseries can control the chuck temperature of the same prober on the same port.

## Parameters

The WaferProber module provides all fields. The driver reads:

- Port: the GPIB address of the prober.
- SweepValueWafer: "Wafer table", "Current wafer" or a parameter.
- SweepValueDie: "Die table", "Current die" or a parameter.
- SweepValueSubsite: "Subsite table", "None" or a parameter. "Current subsite" is not supported.

## Measurement Output

| Variable | Unit | Meaning |
|---|---|---|
| Wafer ID | | ID of the wafer on the chuck as reported by the prober |
| Wafer | | the wafer as `C<cassette>W<slot>` |
| Die x | | x index of the current die |
| Die y | | y index of the current die |
| X | | absolute x position of the chuck, in µm or 1e-4 inch depending on the system settings |
| Y | | absolute y position of the chuck, in µm or 1e-4 inch depending on the system settings |

## Known limitations

- The absolute position is read with the `R` command, which was designed for 200 mm wafers and might not work with
  300 mm wafers.
- After a subsite move, the reached position must agree with the requested one within 5 µm, else the run stops.
- A die or subsite move that the prober ends with "Abnormal end of commands" (status byte 99) raises an error.
- If changing a wafer, die or subsite fails, the wafer stays on the chuck at the end of the run.
- If the prober reports an error (status byte 76) that is not a GPIB communication error, a dialog asks whether to
  continue after the problem was handled at the prober.
- Subsites cannot be loaded from the control map file; enter them into the Subsite table.
