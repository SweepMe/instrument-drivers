"""Run one driver through the SweepMe! lifecycle against a fake instrument and record what it sends.

Runs in its own process (see runner.py), because a driver, its vendored libraries and the port manager are loaded
once per process: an old and a new version of a driver cannot share one.

    python tracer.py <src folder> <driver> <case file> <output json> [<parameters json>]

The output is a JSON object with the trace events [step, kind, text] and the GUI parameters used. Kinds:
    P  a port property the driver sets (differs from the port type default)
    O  variables and units after the GUI parameters are applied
    W  text written to the port            WB  bytes written to the port
    R  text read from the port             RB  bytes read from the port
    C  a call of a vendor library          S   an attribute set on a vendor library object
    G  a recorded attribute read of a vendor library
    V  the values returned by call()       E   an exception, or a stop requested with self.stopMeasurement
    M  a message to the user (kept for reading, not compared)
"""

from __future__ import annotations

import importlib
import json
import math
import random
import sys
import time
import types
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from case import Case, load_case  # noqa: E402
from fake_library import FakeLibrary, describe  # noqa: E402
from module_parameters import module_parameters  # noqa: E402
from pysweepme import EmptyDevice, Ports  # noqa: E402
from pysweepme.DeviceManager import get_driver_instance  # noqa: E402
from pysweepme.FolderManager import getFoMa  # noqa: E402
from pysweepme.PortManager import PortManager  # noqa: E402
from pysweepme.UserInterface import UIHandler  # noqa: E402
from recorder import TRACE, TraceLimitError  # noqa: E402
from responder import Responder  # noqa: E402
from transports import install_fake_ports, install_transports  # noqa: E402

BEFORE = ["connect", "initialize", "configure", "poweron", "signin"]
PER_POINT = [
    "start",
    "apply",
    "reach",
    "adapt",
    "adapt_ready",
    "trigger_ready",
    "measure",
    "request_result",
    "read_result",
    "process_data",
    "call",
    "finish",
]
AFTER = ["signout", "poweroff", "unconfigure", "deinitialize", "disconnect"]
GUI_PASSES = 10  # passes of apply_gui_parameters/update_gui_parameters until no new GUI key shows up

# --- fake clock: sleeps return at once, but time still passes for timeouts the driver checks --------------------

_clock = {"offset": 0.0}
_real = {"time": time.time, "perf_counter": time.perf_counter, "monotonic": time.monotonic}


def fake_sleep(seconds: float) -> None:
    """Advance the fake clock instead of sleeping."""
    _clock["offset"] += max(float(seconds), 0.0)
    TRACE.tick()


def install_fake_clock() -> None:
    """Replace time.sleep and let time.time, perf_counter and monotonic follow the fake clock."""
    time.sleep = fake_sleep
    time.time = lambda: _real["time"]() + _clock["offset"]
    time.perf_counter = lambda: _real["perf_counter"]() + _clock["offset"]
    time.monotonic = lambda: _real["monotonic"]() + _clock["offset"]


# --- messages ---------------------------------------------------------------------------------------------------


def install_message_hooks() -> None:
    """Record messages to the user instead of showing them; get_input answers empty."""
    UIHandler.register_message_box(lambda msg, blocking=False: TRACE.add("M", f"box: {msg}"))
    UIHandler.register_message_info(lambda msg: TRACE.add("M", f"info: {msg}"))
    UIHandler.register_message_balloon(lambda msg: TRACE.add("M", f"balloon: {msg}"))
    UIHandler.register_get_input(lambda msg: TRACE.add("M", f"input: {msg}") or "")


# --- old drivers import SweepMe!'s top-level modules ------------------------------------------------------------


def alias_sweepme_modules() -> None:
    """Old drivers import EmptyDeviceClass, ErrorMessage, FolderManager, ... as top-level modules of SweepMe!."""
    for name in ("EmptyDeviceClass", "ErrorMessage", "FolderManager", "Ports", "PortManager", "UserInterface"):
        sys.modules.setdefault(name, importlib.import_module(f"pysweepme.{name}"))


def install_libraries(case: Case) -> None:
    """Put the case's fake vendor libraries into sys.modules and let them record into the trace."""
    if case.libraries is None:
        return
    for name, library in case.libraries().items():
        module = library
        if isinstance(library, FakeLibrary):
            library.recorder = TRACE.add
            module = library.module(name)
        sys.modules[name] = module
        # import vendor.sdk.api needs vendor and vendor.sdk too: create the missing ones, keep those given
        child_name = name
        while "." in child_name:
            parent_name, _, child = child_name.rpartition(".")
            parent = sys.modules.get(parent_name)
            if parent is None:
                parent = types.ModuleType(parent_name)
                parent.__path__ = []
                sys.modules[parent_name] = parent
            setattr(parent, child, sys.modules[child_name])
            child_name = parent_name


def get_folder(key: str) -> str:
    """Return a folder of the FolderManager, or '' if it has none."""
    try:
        return str(getFoMa().get_path(key) or "")
    except Exception:
        return ""


# --- the run ----------------------------------------------------------------------------------------------------


def jsonable(value: Any) -> Any:  # noqa: ANN401
    """Return a value that json can write, for the GUI parameters handed to the next run."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    return str(value)


def describe_value(value: Any) -> str:  # noqa: ANN401
    """Return the values of call() as text, with floats to 6 significant digits and NaN kept."""
    if isinstance(value, float) and math.isnan(value):
        return "nan"
    if isinstance(value, (float, np.floating)):
        return f"{float(value):.6g}"
    if isinstance(value, np.ndarray):
        return describe(value.astype(float) if value.dtype.kind in "iuf" else value)
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(describe_value(v) for v in value) + "]"
    return describe(value)


def apply_parameters(driver: Any, module: dict[str, Any], parameters: dict[str, Any]) -> dict[str, Any]:  # noqa: ANN401
    """Apply GUI parameters on top of the driver's defaults, as SweepMe! does, and return the values in effect.

    Module keys fill only keys the driver does not define (SweepMe! fills e.g. Channel from the driver's list).
    Keys a driver shows only for certain values of other keys get their default from a second pass; when such a key
    still holds the module's empty default that is not one of the options the driver offers, the module's combo box
    shows the first option instead.
    """
    defaults = driver.get_gui_parameters_and_default_values()
    # like SweepMe!: None (e.g. a tree widget of the module) falls back to the driver's default if it has one
    values = defaults | {k: v for k, v in module.items() if k not in defaults}
    values |= {k: v for k, v in parameters.items() if v is not None or k not in defaults}
    if driver.uses_update_gui_parameters:
        # apply until no new key shows up, so that the driver has received every value that is returned
        for _ in range(GUI_PASSES):
            driver.apply_gui_parameters(values)
            shown = driver.update_gui_parameters(values)
            new_keys = {k: (v[0] if isinstance(v, list) and v else v) for k, v in shown.items() if k not in values}
            new_keys |= {
                k: v[0]
                for k, v in shown.items()
                if isinstance(v, list) and v and k in module and values.get(k) == module[k] and module[k] not in v
            }
            if not new_keys:
                break
            values.update(new_keys)
        else:
            msg = f"the GUI parameters did not settle after {GUI_PASSES} passes; still new: {sorted(new_keys)}"
            raise RuntimeError(msg)
    else:
        driver.get_GUIparameter(values)
    driver._latest_parameters = dict(values)
    return values


def run_step(driver: Any, step: str) -> None:  # noqa: ANN401
    """Run one lifecycle function and turn a stop request of an old driver into an exception."""
    TRACE.step = step
    function = step.rsplit(".", 1)[-1]
    result = getattr(driver, function)()
    if function == "call":
        # SweepMe! takes a single value like a list of one value
        TRACE.add("V", describe_value(result if isinstance(result, (list, tuple)) else [result]))
    for attribute in ("stopMeasurement", "abort"):
        text = getattr(driver, attribute, "")
        if isinstance(text, str) and text:
            setattr(driver, attribute, "")
            msg = f"{attribute}: {text}"
            raise RuntimeError(msg)


def record_error(exc: BaseException) -> None:
    """Record an exception by type and message, with the exception that caused it."""
    text = f"{type(exc).__name__}: {exc}"
    cause = exc.__cause__ or exc.__context__
    if cause is not None:
        text += f" (from {type(cause).__name__}: {cause})"
    TRACE.add("E", text)


def set_value(driver: EmptyDevice, value: object) -> None:
    """Hand the sweep value of a point to the driver; a dict also as sweepvalues, as WaferProber and Robot do."""
    driver.value = value
    if isinstance(value, dict):
        driver.sweepvalues = value


def run(src: Path, driver_name: str, case: Case, parameters: dict[str, Any] | None) -> dict[str, Any]:  # noqa: C901
    """Load a driver from src, run the lifecycle of the case and return the trace."""
    responder = Responder(
        case.answers,
        idn=case.idn,
        default=case.default,
        store=case.store,
        terminator=case.terminator,
        queue=case.answer_queue,
        status_byte=case.status_byte,
    )

    alias_sweepme_modules()
    install_fake_clock()
    random.seed(0)  # drivers that simulate values (e.g. the template) give the same values every run
    np.random.seed(0)  # noqa: NPY002
    install_fake_ports(responder)
    install_transports(responder, case.port)
    install_message_hooks()
    install_libraries(case)
    if case.prepare is not None:
        case.prepare(src / driver_name)

    TRACE.paths = {str(src / driver_name): "<DRIVER>", str(src): "<SRC>", str(Path.cwd()): "<CWD>"}
    TRACE.paths |= {str(Path(folder)): f"<{key}>" for key in ("TEMP", "PUBLIC") if (folder := get_folder(key))}
    PortManager()._ports.clear()
    result: dict[str, Any] = {"driver": driver_name, "parameters": {}, "events": TRACE.events, "paths": TRACE.paths}
    try:
        driver = get_driver_instance(str(src), driver_name)
        TRACE.step = "parameters"
        wanted = case.parameters | (parameters or {}) | {"Port": case.port, "Device": driver_name}
        used = apply_parameters(driver, module_parameters(driver_name), wanted)
        result["parameters"] = jsonable(used)
        TRACE.add("O", f"variables={describe(list(driver.variables))}")
        TRACE.add("O", f"units={describe(list(driver.units))}")
        # SweepMe! opens the port of a port manager driver at the start of the run, after the parameters
        TRACE.step = "port"
        if case.port and driver.port_manager:
            port = PortManager().get_port(case.port, driver.port_properties)
            driver.set_port(port if isinstance(port, Ports.Port) else None)
    except (Exception, TraceLimitError) as exc:
        record_error(exc)
        return result

    steps = list(BEFORE)
    values = list(case.values) or [None]
    for index, value in enumerate(values, start=1):
        steps += [f"p{index}.{name}" for name in PER_POINT if not (name in ("apply", "reach") and value is None)]
    try:
        for step in steps:
            if step.startswith("p") and step.endswith(".start"):
                set_value(driver, values[int(step[1:].split(".", 1)[0]) - 1])
            run_step(driver, step)
    except TraceLimitError as exc:
        record_error(exc)
        return result
    except Exception as exc:
        record_error(exc)
    # SweepMe! runs the end of the lifecycle also after an error
    for step in AFTER:
        try:
            run_step(driver, step)
        except TraceLimitError as exc:
            record_error(exc)
            break
        except Exception as exc:
            record_error(exc)
    return result


def main(src: str, driver: str, case_file: str, output: str, parameters_json: str = "") -> None:
    """Trace one driver with a case file and write the result as JSON."""
    parameters = json.loads(Path(parameters_json).read_text(encoding="utf-8")) if parameters_json else None
    result = run(Path(src), driver, load_case(Path(case_file)), parameters)
    Path(output).write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(*sys.argv[1:])
