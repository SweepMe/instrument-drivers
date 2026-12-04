# Switch (NF Corporation CA5351)

**Module**: Switch

## Description

Sets up the NF Corporation CA5351 current amplifier over GPIB or LAN: display backlight, input terminals, zero check,
I/V gain, current suppression and filter. The settings are written once at the start of the run; the driver has no
sweep mode.

## Usage

- Add the driver to a Switch module, select the port and set the parameters below.
- The instrument is reset (`*RST`) at the start of every run.
- When the current suppression range or the filter rise time is set to `auto`, the driver reads the values the
  instrument chose at every measurement point and returns them.

## Requirements

- Connection over GPIB or LAN (TCPIP); the driver sends and expects LF (`\n`) as termination.

## Parameters

- **Backlight** — switches the display backlight on (brightness 3) or off (brightness 0).
- **Terminals** — `front` or `rear` input terminals.
- **Zero check** — switches the zero check of the input on.
- **I/V Gain** — current-to-voltage gain in V/A, from `1E03` to `1E010` (1E10).
- **Use current suppression** — switches the current suppression (CS) on.
- **Auto settings** — lets the instrument determine the suppression current automatically; the driver waits up to
  20 s for it to complete. Range and current are then not sent.
- **Current in A** — the suppression current; it must lie within the selected range.
- **Range** — the CS range; `auto` lets the instrument choose it.

  | CS range | Settable CS value | Resolution |
  |---|---|---|
  | 8 nA | -8 nA to +8 nA | 0.001 nA (1 pA) |
  | 80 nA | -80 nA to +80 nA | 0.01 nA (10 pA) |
  | 800 nA | -800 nA to +800 nA | 0.1 nA (100 pA) |
  | 8 μA | -8 μA to +8 μA | 0.001 μA (1 nA) |
  | 80 μA | -80 μA to +80 μA | 0.01 μA (10 nA) |
  | 800 μA | -800 μA to +800 μA | 0.1 μA (100 nA) |
  | 8 mA | -8 mA to +8 mA | 0.001 mA (1 μA) |

- **Use filter** — switches the filter on. With the filter off there is no noise rejection, but the response is the
  fastest; turn the filter off when the fastest response is required.
- **Rise time** — the filter rise time from 1 μs to 300 ms; `auto` lets the instrument choose it.

## Outputs

- **Current suppression** (A) and **Range** (A) — only with current suppression on and range `auto`.
- **Filter rise time** (s) — only with the filter on and rise time `auto`.

## Limitations

- The run stops with an error if the instrument reports an execution error after the current suppression was set up,
  e.g. a current outside the selected range, or if the auto setting does not complete within 20 s.

## Commands

In Instrument Control the driver offers `get_identification`, `reset`, `clear_status`, `read_esr`,
`is_operation_complete`, `set_backlight`, `set_terminals`, `set_zero_check`, `set_current_suppression_auto_range`,
`set_current_suppression_range`, `get_current_suppression_range`, `set_current_suppression`,
`get_current_suppression`, `start_current_suppression_auto_setting`, `set_current_suppression_active`, `set_gain`,
`set_filter`, `set_filter_auto_rise_time`, `set_filter_rise_time` and `get_filter_rise_time`. Gain, CS range and filter
rise time are given as the instrument's index (gain 1 = 1E3 V/A ... 8 = 1E10 V/A, CS range 1 = 8 nA ... 7 = 8 mA,
rise time 1 = 1 μs ... 12 = 300 ms).
