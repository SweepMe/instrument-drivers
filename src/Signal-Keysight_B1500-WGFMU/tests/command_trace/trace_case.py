"""Command trace of Signal-Keysight_B1500-WGFMU: the example waveform on slot 1, channel 1, measuring current.

The command trace harness (tests/command_trace in the repository) runs the driver against a fake of the WGFMU
library (pywgfmu, which wraps wgfmu.dll) and compares the library calls with trace_baseline.trace in this folder.
The waveform is the example file shipped with the driver, given relative to the driver folder, which prepare()
makes the working directory of the trace process.
"""

import os
from pathlib import Path
from typing import Any

from case import Case
from fake_library import FakeLibrary

EXAMPLE_FILE = "examples/example_sequence.csv"  # forward slashes work on every platform


def libraries() -> dict[str, Any]:
    """Pywgfmu: channel 101, the sequence completes at once with 12 measured points."""
    library = FakeLibrary("pywgfmu")
    wgfmu = library.root.wgfmu
    library.returns.update(
        {
            "create_channel_id": lambda slot, channel: 100 * slot + channel,
            "get_channel_status": lambda _channel: (wgfmu.ChannelStatus.COMPLETED, 0.01, 0.01),
            "get_measure_value_size": lambda _channel: (12, 12),
            "get_measure_values": lambda _channel, _start, count: (
                [1e-3 + 1e-5 * i for i in range(count)],
                [1e-6 * i for i in range(count)],
            ),
        },
    )
    return {"pywgfmu": library}


def prepare(driver_folder: Path) -> None:
    """Work in the folder of the driver version that is traced, so that the example file path is found there."""
    os.chdir(driver_folder)


CASE = Case(
    port="GPIB0::17::INSTR",
    parameters={
        "Channel": "Slot 1, Channel 1",
        "PeriodFrequency": "Repetitions",
        "PeriodFrequencyValue": 2,
        "AmplitudeHiLevel": "Amplitude in V",
        "AmplitudeHiLevelValue": 2.0,
        "OperationMode": "Measure Current",
        "ArbitraryWaveformFile": EXAMPLE_FILE,
    },
    libraries=libraries,
    prepare=prepare,
)
