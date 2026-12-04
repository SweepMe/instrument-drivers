# SemiProbe PILOT

Driver for SemiProbe probe stations controlled by the PILOT software with the SP Map wafer map. It steps through the
dies of an SP Map navigation file (.smt), optionally runs the PILOT find feature at each die and moves the chuck to
contact.

## Requirements

- The PILOT software with its 'Communications Controller' running and reachable over TCP/IP.
- The line termination of the Communications Controller set to LF (`\n`).
- The driver opens its own TCP connection: port 5050 on 127.0.0.1 for `localhost`, port 4000 for any other IP address.

## Usage

- Port: select `localhost` when SweepMe! runs on the PILOT computer, otherwise replace `xxx.xxx.xxx.xxx` with the IP
  address of the PILOT computer.
- Press 'Update' in the WaferProber module and select the .smt navigation file of SP Map. The dies are listed as
  `<x>,<y>#<index>`; wafers and subsites are not supported.
- Select the dies to measure in the die table.
- At every die the chuck moves to separation height, the map moves to the die, find feature runs if selected, and the
  chuck moves to contact if 'Contact wafer' is checked.
- At the start of the sequence the motors are switched on and the chuck goes to separation height; at the end it goes
  to separation height again.

## Parameters

- Contact wafer: move the chuck to the contact position after the die has been reached.
- Retries (Find feature): how many times the PILOT find feature is called at each die. 0 deactivates find feature.
  With find feature active, the chuck goes to contact only if the last attempt found the feature.

## Measurement Output

- Die index: index of the die in the .smt file.
- Die x, Die y: die coordinates.
- Feature found: only with Retries above 0; True if the last find feature attempt answered 'Executed!'.

## Known limitations

- Find feature is called as often as Retries says, also after a successful attempt; only the last answer counts.
- The find feature score is a value between 20 and 100 according to the manual; `set_score` accepts 21 to 99.
- Commands such as `move_xy_absolute` return nothing; the answer of the prober is available through
  `get_last_answer()`. Answers are not checked for errors.
- `get_xy_position` takes x from the last and y from the second-last word of the answer, as floats;
  `get_zt_position` takes z and theta the same way, as text.
- Wafer handling, subsites and the 'Current die' option of the WaferProber module are not supported.
