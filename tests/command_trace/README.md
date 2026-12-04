# Command trace tests

These tests record what a driver sends to its instrument during a SweepMe! run, without the instrument. Use them
for two things:

- **Regression gate:** `test_command_trace.py` runs every driver that has a case and a baseline. It fails when the
  driver sends something different from its recorded baseline in `baselines/<driver>.trace`.
- **Review of a refactoring:** `compare_versions.py` runs an old version (a git revision, default `origin/main`) and
  the new version (the working tree) of drivers. Both get the same GUI parameters and the same instrument answers.
  It writes a report of every difference per lifecycle step. The report never fails.

## How a run works

`tracer.py` runs one driver in its own Python process:

1. It loads the driver with pysweepme.
2. It applies the GUI parameters the way SweepMe! does: the driver's defaults, plus the keys the SweepMe! module
   itself hands over (`module_parameters.py`), plus the case's own parameters.
3. It opens the port, as SweepMe! does for drivers that use the port manager.
4. It runs the lifecycle: `connect` … `signin`, then for each sweep value `start`, `apply`, `reach`, `adapt` …
   `call`, `finish`, then `signout` … `disconnect`. The end of the lifecycle also runs after an error.

`time.sleep` is replaced by a fake clock, so a run takes about a second. A run that loops without end (for example
polling for a status the fake never gives) is stopped after 5000 events or 200000 polls.

Each event records the lifecycle step it happened in and one of these kinds:

| Kind | Meaning |
|---|---|
| `P` | how the connection is set up: port properties that differ from the default, constructor arguments of `serial.Serial`, socket `connect`, timeouts, attributes set on the connection |
| `O` | variables and units after the GUI parameters are applied |
| `W` / `WB` | text / bytes sent to the instrument |
| `R` / `RB` | text / bytes read |
| `C` / `S` / `G` | calls, attribute sets and reads of a vendor library fake, and other calls on a connection |
| `V` | the values `call()` returns |
| `E` | an exception, or a stop requested through `self.stopMeasurement` |
| `M` | a message to the user (recorded, not compared) |

### Where the commands are caught

Every way a driver talks to an instrument ends in the same recorder and gets its answers from the case's responder:

- **pysweepme ports** (port manager or `Ports.get_port`) are replaced by a fake port. Only its `*_internal` methods
  are replaced, so pysweepme's own `write`/`read`/`read_raw`/`write_raw`/`read_bytes` rules stay in effect.
- **`self.port.port`**, the pyserial or pyvisa object behind a port, is a fake handle. Attributes set on it (for
  example `read_termination`) are recorded as `P`.
- **Connections a driver opens itself:** `serial.Serial`, `socket.socket` / `socket.create_connection`,
  `pyvisa.ResourceManager().open_resource()` and `requests.get/post/…`. `minimalmodbus` uses `serial.Serial`, so it
  is covered too.
- **Vendor libraries** (DLL wrappers, SDK modules) need a fake module per library (`fake_library.py`,
  `library_fakes.py`). They are only covered where a case provides one.

### What is compared

The comparison (`trace_diff.py`) ignores what does not change the behaviour:

- case and whitespace;
- the long or short form of SCPI mnemonics (`VOLTage`, `VOLT`), including short forms an instrument defines itself
  (Tektronix `DATa`);
- the optional SCPI nodes `[SOURce:]`, `[SENSe:]`, `:LEVel`, `:IMMediate`, `:AMPLitude`, `:STATe`, and the default
  numeric suffix 1 (`TRIGger1:MODE` is `TRIGger:MODE`);
- integer enum members passed to a library count as their number;
- `ON`/`OFF` against `1`/`0`;
- how numbers are written (`1`, `1.0`, `1E0`), also with a unit right after them (`1E-6S` is `1E-06S`);
- commands chained with `;` count as separate commands;
- bytes that are plain text count like the same text written to a port;
- reads count only as "a read happened", because the answers follow from what was written;
- messages to the user.

Differences are listed per step as `missing`, `added`, `changed` (same command, other arguments) or `moved` (to
another step or position).

## Setup

Use a virtual environment with Python 3.14 and the requirements of the repository plus pytest:

```
python -m venv <venv>
<venv>\Scripts\python -m pip install -r requirements.txt pytest
```

## Run

From an IDE, run the files without arguments. Their constants at the top select what they do. From a shell, in
`tests/command_trace`:

```
<venv>\Scripts\python -m pytest test_command_trace.py                 # the regression gate
<venv>\Scripts\python compare_versions.py SMU-Keysight_E3631A          # old (origin/main) vs working tree
<venv>\Scripts\python compare_versions.py --new my-branch              # all cases, against a branch
<venv>\Scripts\python record_baselines.py SMU-Keysight_E3631A          # write the baseline
```

`compare_versions.py` writes its report to `.cache/compare_report.md` and both traces of each driver to
`.cache/traces/`. Driver versions from git are unpacked into `.cache` (gitignored), so a run never writes into the
checkout.

## Writing a case

A case is `cases/<driver folder>.py` and defines `CASE`:

```python
"""Command trace of SMU-Keysight_E3631A: one point at 1 V."""

from case import Case

CASE = Case(
    port="GPIB0::5::INSTR",                    # any resource of a port type the driver offers
    parameters={"Channel": "P6V"},             # GUI parameters on top of the defaults
    values=[1.0],                              # sweep values: one measurement point each, with apply()
    answers=[                                  # (regular expression, answer), tried first, in order
        (r"MEAS\w*:VOLT\w*\?", "1.000"),
        (r"MEAS\w*:CURR\w*\?", "0.001"),
    ],
    idn="Agilent Technologies,E3631A,0,1.0",   # the answer to *IDN?, when the driver checks it
)
```

How the fake instrument answers:

- The `answers` come first. Each regular expression is searched in the last command sent (case is ignored). The
  answer is a `str`, `bytes`, or a function of the command that returns one of them. `responder.ieee_block(values)`
  builds a binary IEEE 488.2 block.
- Then the stateful SCPI store: after `VOLT 1.5`, the query `VOLT?` answers `1.5`.
- Then the generic answers: `*IDN?`, `*OPC?` gives `1`, `*ESR?`/`*STB?` give `0`, `SYST:ERR?` gives `0,"No error"`.
- Anything else gets `default` (`"1"`). Use for example `default="OK"` for an instrument that acknowledges every
  command, or bytes for a binary protocol.

A good case lets both the old and the new version run to `disconnect` without errors that come from missing
answers. Add answers until the trace shows no `E` events, except errors the driver really raises. Further fields:

| Field | Use |
|---|---|
| `store=False` | switch off the SCPI store, e.g. when queries must get the case's answers only |
| `terminator` | appended to text answers on a connection the driver opens itself (`serial.Serial`, sockets), e.g. `"\n"` for a driver that reads until a line break; pysweepme ports strip it, so it is not used there |
| `answer_queue=True` | the instrument keeps the answers of several queries and returns them in order (write five queries, then read five answers); by default a new command drops an unread answer, as SCPI instruments do |
| `status_byte` | the answer to a serial poll (`port.port.read_stb()`); default 1, 'command complete' on many instruments |
| `libraries` | a function returning fake modules for `sys.modules`, for vendor libraries (see `library_fakes.py`) |
| `prepare` | a function called with the driver folder before loading, e.g. to create a file the driver expects |
| `not_covered` | a reason why the driver is not traced; the test skips it |

## Baselines

A baseline is the trace of the current driver as text, one event per line (step, kind, text, tab-separated), with
the GUI parameters in the header. Record it with `record_baselines.py` when a case is new, or when a change to what
the driver sends is intended. Commit it with the driver change, so the difference shows up in the review.

## Limits

- Interaction between modules is not covered, for example two channels of one instrument in two modules.
- Timing, threads, `find_ports` and GUI behaviour beyond what the parameters produce are not covered.
- State machines that need a sequence of different answers (homing, trigger polling) need answer functions with
  state in the case.
- ctypes output buffers and .NET libraries need fakes per library.
- `port.read(digits)` returns the whole answer: the fake port ignores `digits`, while pysweepme's COM port reads
  exactly `digits` bytes and its SOCKET port stops after `digits` bytes or the terminator. Drivers that read framed
  answers byte by byte (`port.read(1)` until a sync character) cannot be traced yet; their cases are `not_covered`.
  Byte reads through `port.read_bytes(n)` and the raw handle work.
- Values a module hands to the driver outside the GUI parameters are not set. WaferProber drivers read
  `self.sweepvalues` (`Wafer`, `Die`, `Subsite`) in `apply()`, so their cases run without sweep values (no apply).
