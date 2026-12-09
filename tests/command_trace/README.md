# Command trace tests: the harness

These tests record what a driver sends to its instrument during a SweepMe! run, without the instrument. Use them
for two things:

- **Regression gate:** `test_command_trace.py` runs every driver that has a case and a baseline. It fails when the
  driver sends something different from its recorded baseline in
  `src/<driver>/tests/command_trace/trace_baseline.trace`.
- **Review of a refactoring:** `compare_versions.py` runs an old version (a git revision, default `origin/main`) and
  the new version (the working tree) of drivers. Both get the same GUI parameters and the same instrument answers.
  It writes a report of every difference per lifecycle step. The report never fails.

How to write a case, record a baseline and run the tests: `DRIVER_GUIDE.md` in the repository root, section 13.1.
This file describes the harness itself.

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
| `C` / `S` / `G` | calls, attribute sets and reads of a vendor library fake, and other calls on a connection; a long list or array argument shows its first items and a digest of all items |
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
- reads count only as "a read happened", because the answers follow from what was written; a read that is missing,
  added or moved together with its query is not reported again (per step, as many reads as differing queries);
- messages to the user.

Differences are listed per step as `missing`, `added`, `changed` (same command, other arguments) or `moved` (to
another step or position).

These rules fit SCPI instruments in general. On an instrument where an equivalence does not hold, for example where
`CHAN` and `CHAN1` select different channels, or a short form means another command, the comparison can miss a
change. Read such a driver's differences in `compare_versions.py` with this in mind.

## Which version of a case and a baseline is used

A case and a baseline travel with their driver, so each tool reads them from the same version as the driver code:

- `test_command_trace.py` takes drivers, cases and baselines from the working tree. With the environment variable
  `COMMAND_TRACE_REVISION` (a branch or commit), all three come from that revision: it tests a branch as committed,
  without checking it out.
- `record_baselines.py` traces the driver and case of the working tree and writes the baseline beside the case.
- `compare_versions.py` runs the old and the new version with the case of the new version, because the old version
  usually has no case yet, and it lists the drivers that have a case in the new version. It does not read baselines.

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
- Values a module hands to the driver outside the GUI parameters are not set, except `self.sweepvalues`: a sweep value
  that is a dict is also set as `self.sweepvalues`, as the WaferProber module (`Wafer`, `Die`, `Subsite`) and the
  Robot module (one key per axis) hand them over. A WaferProber case without such values runs one point without
  apply.
