# Logger (Tektronix DPO series)

**Module**: Logger

## Description

Reads the measurement slots of Tektronix DPO series oscilloscopes (developed with a DPO7354C) over USB, GPIB or LAN.
Each slot measures one quantity (amplitude, frequency, rise time, ...) of one channel, and the driver returns its
current value or a statistic over several points. Thanks to Peter Hegarty (TU Dresden) for the initial version of this
driver.

## Usage

- Set up acquisition, vertical scale and trigger on the oscilloscope itself; the driver only configures the
  measurement slots.
- For every slot to use, choose a channel and a measure type. A slot with channel or measure type `None` is switched
  off.
- At every point the driver resets the measurement statistics and, for slots with the statistics `Average`, `Minimum`
  or `Maximum`, waits until the slot has measured `Count` points. Then it reads the value of each active slot.

## Parameters

- **Count** — number of points measured for one result (a whole number of at least 1). With 1, every slot returns its
  current value.
- **Weighting** — number of waveforms that are averaged for one point (a whole number of at least 1).
- **Slot 1 to 8 channel** — the channel 1 to 4 measured by the slot, or `None`. For two-channel measure types (delay,
  phase) the same channel is set as both sources.
- **Slot 1 to 8 measure type** — the measurement of the slot, e.g. `Amplitude`, `Frequency`, `Rise time`.
- **Slot 1 to 8 statistics** — `Current` (the current value), `Average`, `Minimum` or `Maximum` of the statistics.
  `None` returns the average when Count is larger than 1.

## Outputs

One variable per active slot, named `Ch<channel> - <measure type>`, with the unit of the measure type (V, s, Hz, %, °,
Vs, or none for counts).

## Limitations

- The driver sends the statistics count with the same command as the weighting
  (`MEASUrement:STATIstics:WEIghting`), after the weighting. The weighting on the instrument therefore ends up at the
  value of **Count**.
- The wait for `Count` points has no timeout; stop the run if a slot never reaches it (e.g. without a trigger).

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `get_acquisition_number`, `get_measure_type`,
`get_measure_unit`, `get_measure_value`, `get_measure_minimum`, `get_measure_maximum`, `get_measure_mean`,
`get_measure_standard_deviation`, `set_measure_state`, `set_measure_type`, `set_measure_source1`,
`set_measure_source2`, `set_statistics_weighting`, `get_measurement_statistics`, `get_measurement_count`,
`reset_measurement_statistics`, `set_measure_statistics_mode`, `get_measure_statistics_mode`,
`set_measure_statistics_count` and `get_measure_statistics_count`. The slot commands take the slot number 1 to 8.
