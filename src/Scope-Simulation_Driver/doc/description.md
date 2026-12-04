# Scope (Simulation Driver)

**Module**: Scope

## Description

A simulated two-channel oscilloscope for developing and testing Scope sequences without hardware. Channel 1 shows a
1 kHz sine and channel 2 a 1 kHz cosine, each with an amplitude of 1 V. No instrument connection is required.

If a *Signal Simulation Driver* runs in the same sequence, channel 1 shows the signal of that generator instead of the
sine. This lets you test a generator and an oscilloscope together.

## Usage

1. Add the Scope module and select this *Simulation Driver*. The port is `Simulation Scope`.
2. Set the time range and the sampling rate; their product is the number of points.
3. Enable the channels, and set the range and the offset of each.

## Parameters

- **Time range in s** — the length of the acquired waveform (default 1 ms).
- **Sampling rate in Hz** — the sampling rate (default 1 MHz, which gives 1000 points).
- **Channel 1, Channel 2** — enable a channel; its name is the name of the returned variable.
- **Range** — the voltage range of a channel in V. The signal is clipped to offset ± range, like an overdriven input of
  a real oscilloscope.
- **Offset** — the center of the voltage window of a channel in V.

## Returns

- **Time** (s) — the sampling times.
- One waveform (V) per enabled channel, named after the channel name (default `Ch1`, `Ch2`).

## Commands

In Instrument Control the driver offers `set_timebase`, `get_timebase`, `set_channel`, `get_channel` and
`acquire_waveform`. A waveform has 2 to 1,000,000 points. The commands work without a run, right after connecting.
