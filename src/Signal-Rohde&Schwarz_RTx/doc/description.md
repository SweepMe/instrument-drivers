# Signal-Rohde&Schwarz_RTx

Driver for the function generator of Rohde&Schwarz RTA4000 and RTB2000 oscilloscopes (option R&S RTA-B6 or RTB-B6,
"Signal generation"). It sets waveform, load, amplitude, offset, frequency and duty cycle and switches the generator
output on and off. The commands come from the "Signal generation" chapters of the user manuals 1335.7898.02 version
09 (RTA4000) and 1333.1611.02 version 13 (RTB2000).

## Requirements

- An R&S RTA4000 or RTB2000 oscilloscope with the signal generation option B6.
- A connection through GPIB, TCPIP (VISA) or USB (USBTMC); the SweepMe! port manager opens it. The port timeout is 2 s.

## Usage

1. Add a **Signal** module, select this driver and the port of the oscilloscope.
2. Choose the waveform and the load, then set amplitude, offset, frequency (or period) and duty cycle.

The driver can be used together with the drivers Scope-Rohde&Schwarz_RTx and SpectrumAnalyzer-Rohde&Schwarz_RTx on
the same oscilloscope. It therefore sends no reset: at the start of a run it only clears the status registers and the
error queue (`*CLS`), and it does not lock the front panel.

Sequence of a run:

- initialize: `*CLS`
- configure: `WGEN:OUTP:LOAD`, `WGEN:FUNC`, `WGEN:VOLT`, `WGEN:VOLT:OFFS`, `WGEN:FREQ`, `WGEN:FUNC:PULS:DCYC`, in this
  order
- poweron: `WGEN:OUTP ON`
- poweroff: `WGEN:OUTP OFF`

## Parameters

| Field | Options | Effect |
| --- | --- | --- |
| Waveform | DC, Sinus, Square, Pulse, Triangle, Ramp, Sinc, Arbitrary, Exponential | `WGEN:FUNC` DC, SIN, SQU, PULS, TRI, RAMP, SINC, ARB or EXP. Arbitrary uses the waveform loaded on the instrument; the driver uploads none. |
| Impedance | 50 Ohm, High-Z | `WGEN:OUTP:LOAD` R50 or HIGH, the load the amplitude is calculated for |
| Frequency / period | Frequency in Hz, Period in s | `WGEN:FREQ`; a period is sent as its inverse. The driver accepts 1e-6 Hz to 1 MHz. |
| Amplitude | Amplitude in V | `WGEN:VOLT`, peak to peak, 0.06 V to 6 V |
| Offset | Offset in V | `WGEN:VOLT:OFFS`, -3 V to 3 V |
| Duty cycle | Duty cycle in % | `WGEN:FUNC:PULS:DCYC`, 10 % to 90 %. Sent for every waveform; the instrument uses it for Pulse. |
| Sweep mode | None, Frequency in Hz, Period in s, Amplitude in V, Offset in V, Duty cycle in % | offered, but sweep values are not applied (see "Known limitations") |

A value outside the ranges above stops the run with a message naming the value and the allowed range, and nothing is
sent for it.

## Measurement Output

The driver returns no values.

## Communication commands

The commands are declared with pysweepme's `@command`, so Instrument Control and scripts can use them directly.

- `get_identification()`: the `*IDN?` string.
- `clear_status()`: `*CLS`.
- `get_error_count()`: the number of entries in the error queue (`SYST:ERR:COUN?`).
- `get_error_codes()`: the codes of all entries in the error queue, which clears it (`SYST:ERR:CODE:ALL?`).
- `read_errors()`: reads the error count and, if there are errors, their codes, and writes them to the debug output.
- `set_impedance(impedance)`: `R50` or `HIGH`.
- `set_waveform(waveform)`: `DC`, `SIN`, `SQU`, `PULS`, `TRI`, `RAMP`, `SINC`, `ARB` or `EXP`.
- `set_amplitude(amplitude)`: peak-to-peak amplitude in V, 0.06 to 6.
- `set_offset(offset)`: DC offset in V, -3 to 3.
- `set_frequency(frequency)`: frequency in Hz, 1e-6 to 1e6.
- `set_duty_cycle(duty_cycle)`: duty cycle of the pulse in %, 10 to 90.
- `set_output(output)`: switches the generator output on (`True`) or off (`False`).

Changes for scripts written for the earlier version of this driver: `enable_output(state)` is now
`set_output(output)`, `set_duty_cycle` takes `duty_cycle` instead of `duty_cycle_percent`, and `set_impedance` and
`set_waveform` take the instrument's spelling (`R50`, `SIN`) instead of the GUI option (`50 Ohm`, `Sinus`).

## Known limitations

- **Sweep values are not applied.** The driver offers the sweep modes Frequency, Period, Amplitude, Offset and Duty
  cycle, but has never read the selected sweep mode, so a sweep value changes nothing on the instrument. Use the
  parameter syntax (`{...}`) in the value fields instead: a changed value is written when the module is configured
  again.
- The frequency is limited to 1e-6 Hz to 1 MHz by the driver. The instrument limit depends on the waveform (see the
  data sheet) and may be higher; the manuals give no fixed range.
- Amplitude and offset are always set as amplitude and offset; high and low level are not supported. Phase, delay,
  pulse width, edge time, triangle symmetry, ramp and exponential polarity, noise and burst are not supported.
- The error queue commands `SYST:ERR:COUN?` and `SYST:ERR:CODE:ALL?` are standard SCPI commands that the RTA4000 and
  RTB2000 manuals do not list. The run itself does not read the error queue.
- Numbers are sent in Python notation as floats, e.g. `WGEN:FREQ 1000.0`.
