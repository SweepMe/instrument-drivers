# Switch (Bentham 418F)

**Module**: Switch

## Description

Sets the frequency of a Bentham 418F optical chopper and reads it back, through the Bentham SDK DLL.

## Requirements

- Windows; the Bentham SDK DLLs (`benhw64.dll`, and `IEEE_32M.dll` with `benhw32_stdcall.dll` for 32-bit Python) ship
  in the `libs` folder of the driver.
- The driver comes with a `system.cfg` and a `system.atr` file in the folder `Configuration files`, as needed by the
  Bentham SDK. They define only a Bentham chopper model 418F, so the chopper can be controlled independently of other
  Bentham equipment.

## Usage

1. Add the Switch module and select this driver.
2. The driver connects to the Bentham chopper automatically. The port "Automatic detection" only tells that no port
   needs to be selected; pressing *Find ports* is not needed.
3. There is only one sweep mode, so a frequency must always be set: use the Sweep editor or the Sweep box to set at
   least one frequency.

At the start of a run, the driver builds the SDK system model from the configuration files unless the SDK was already
initialised in an earlier run, and then waits up to 300 s until the chopper reports remote operation.

## Parameters

- **SweepMode**: `Frequency in Hz`, the chopper frequency set at each point.

## Measurement Output

- **Frequency** in Hz: the frequency read from the chopper; -1 if the SDK reports an error.

## Known limitations

- At the start of a run, the optical chopper goes to its default frequency first, before the desired frequency is
  applied.
- Reading the frequency is unreliable. The values can match the current frequency but are also randomly higher.
- It is not possible to control more than one chopper at the same time.
- An SDK error while setting the frequency is only written to the debug log; the run continues.

## Communication commands

- `get_identification()`: version information of the Bentham SDK DLL.
- `build_system_model(configuration_file)`, `load_setup(attribute_file)`, `initialise_hardware()`: the SDK setup steps
  that `connect` runs when the SDK is not initialised yet.
- `set_frequency(frequency)`, `get_frequency()`: set and read the chopper frequency in Hz.
- `get_state()`: chopper state, 0 off, 1 on (local), 2 on (remote), 3 off (remote).
