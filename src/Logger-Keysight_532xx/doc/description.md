# Keysight 532xxA Frequency Counter

Counts the events of one input channel of a Keysight 53220A or 53230A universal frequency counter during a given
integration time (totalize, timed). The initial version of this driver was contributed by Peter Andrew Hegarty.

## Requirements

- Connection via USB, GPIB or TCPIP (VISA). A VISA runtime, e.g. Keysight IO Libraries, must be installed.

## Parameters

- **Channel**: input channel `1` or `2`.
- **Integration time in s**: time during which the events are counted. Must be larger than 0.
- **Voltage threshhold in V**: absolute threshold level of the input at which an event is counted. It is set at the
  start of each run with `:INPut:LEV<channel>:ABS`.

## Measurement Output

| Variable | Unit | Description |
|---|---|---|
| Counts | # | number of events counted during the integration time |
| Integration time | s | the integration time used |

## Notes

- Each measurement point sends `:MEASure:TOTalize:TIMed?` and waits for the result, so a point takes at least the
  integration time. For integration times longer than the VISA timeout, increase the timeout in the port settings.
