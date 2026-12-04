# Inficon IC/5

Reads thickness and deposition rate of one sensor channel of an Inficon IC/5 thin film deposition controller, which
measures thin films in vacuum chambers with quartz crystal microbalances (QCM). The IC/5 is discontinued.

The initial version of this driver was contributed by TU Dresden/Jörn Vahland.

## Requirements

- Connection via RS-232 (COM) at 9600 baud. Configure the serial interface of the controller in 'Program' -> 'I/O' ->
  Remote Communication.
- Manual: https://www.inficon.com/v1/attachment/f23367c6-34f1-446a-814a-8327045d0c59

## Parameters

- **Reset thickness**: reset the thickness at the start of the run. Without the reset, a running deposition can be
  observed without changing its values.
- **Channel**: sensor channel `1` or `2`.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Thickness | nm | thickness of the selected channel |
| Rate | A/s | deposition rate of the selected channel in Å/s |

## Notes

- As it is unclear which layer is active in idle mode, the reset sets the thickness of layers 1 and 2 to zero.
- Known issue: the reset of the thickness may not work.
