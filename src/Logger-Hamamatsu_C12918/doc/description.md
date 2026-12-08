# Logger (Hamamatsu C12918)

**Module**: Logger

## Description

Acquires an array of points from a Hamamatsu C12918 acquisition unit: the A/D converted analog signal, the counts of
the photon counter, or both. The driver controls the unit through the vendor library WRange.dll and returns the arrays
or their averages.

## Usage

- Use 'Find ports' to list the IDs of all detected acquisition units and select the ID of the unit to control. The ID
  is the number set at the acquisition unit.
- At every measurement point the driver starts the acquisition, waits until the data is read and stops the acquisition.
  With the external trigger the acquisition waits for the trigger; stop the run to leave the wait.

## Requirements

- WRange.dll, which is on the CD shipped with the acquisition unit (or ask Hamamatsu). Copy it into the folder of this
  driver or into the folder 'ExternalLibraries' of the public SweepMe! folder.
- The device driver of the acquisition unit from the same CD.

## Parameters

- **Points** — the number of points acquired at each measurement point (at least 1).
- **Trigger** — `Internal` or `External`.
- **Clock** — the sampling clock, `1 MHz` or `100 kHz`; it sets the time axis.
- **Acquisition** — `Both` (analog values and counts), `Analog` or `Counting`.
- **Average array** — return the average of each array instead of the arrays.

## Returns

- **Time** in s — the time of each point from the clock, only when the arrays are not averaged.
- **Analog value** — the A/D converted values (Acquisition `Both` or `Analog`).
- **Counts** — the counter values (Acquisition `Both` or `Counting`).

## Known issues

- The plot becomes unresponsive when many points (more than 100,000) are acquired and not averaged.
- The A/D values are read as signed 16-bit numbers and the counts as signed 8-bit numbers, as in earlier versions of
  this driver.

## Commands

In Instrument Control the driver offers `get_identification`, `get_version`, `get_last_error`, `get_status`,
`get_module_info`, `set_setup_info`, `get_setup_info`, `start_module`, `stop_module` and `read_data`. Each one is a
call of WRange.dll on the acquisition unit selected as port; a failed call raises an error with the error code of the
library.
