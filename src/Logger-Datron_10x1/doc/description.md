# Logger (Datron 10x1)

**Module**: Logger

## Description

Measures voltage, current or resistance with a Datron 1061, 1062 or 1065 digital multimeter over GPIB. The driver
holds the internal trigger and triggers a single measurement at every point of the sequence.

## Usage

- The settings made on the front panel are kept at the start of the run; the driver sets output format, input,
  function, range, high resolution and AC filter and holds the trigger.
- At the end of the run the multimeter returns to internal trigger, so that the display shows self-triggered
  measurements again.
- 2-wire or 4-wire resistance measurement is chosen by the cables (1065/1065A) or the switch on the front panel.
- The ranges `10 Ohm` and `10 MOhm` exist only in the mode `Resistance`; with another mode the run stops with a
  message.
- Long integration times may need a longer port timeout than the default of 10 s.

## Parameters

- **Input Select**: Front or Rear input.
- **Mode**: Voltage DC, Voltage AC, Voltage DC+AC, Current DC, Current AC, Current DC+AC or Resistance.
- **Range**: Auto or a fixed range; the labels name the range of each quantity, e.g. `1 V/mA/kOhm`.
- **High-Resolution**: On or Off. Via GPIB it is switched separately from the filter, unlike on the front panel.
- **Filter**: AC filter On or Off.

## Returns

- One value named after the mode, e.g. **Voltage DC** in V, **Current AC** in A or **Resistance** in Ohm.

## Commands

In Instrument Control the driver offers `set_scientific_output`, `set_rear_input`, `set_measurement_function`,
`set_measurement_range`, `set_high_resolution`, `set_ac_filter`, `set_trigger_hold`, `trigger` and
`get_measurement`.
