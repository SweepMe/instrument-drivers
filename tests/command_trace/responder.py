"""Answers the queries a driver sends to the fake port.

The responder is a small stateful SCPI instrument: a write like `VOLT 1.5` stores the value under its header, so a
later `VOLT?` reads it back. The answers of a case (regular expressions) come first, so that drivers with their own
protocols (serial devices, binary frames) get what they expect.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence

import numpy as np

DEFAULT_IDN = "SweepMe!,Command Trace,0,1.0"

Answer = str | bytes | Callable[[str], str | bytes]

GENERIC_ANSWERS: list[tuple[str, str]] = [
    (r"^\*IDN\?$", DEFAULT_IDN),
    (r"^\*OPC\?$", "1"),
    (r"^\*(ESR|STB|TST)\?$", "0"),
    (r"^SYST(EM)?:ERR(OR)?(:NEXT)?\?$", '0,"No error"'),
    (r"^SYST(EM)?:ERR(OR)?:ALL\?$", '0,"No error"'),
]


def short_form(mnemonic: str) -> str:
    """Return the SCPI short form of a long mnemonic (VOLTAGE -> VOLT, CHANNEL2 -> CHAN2, SELECT -> SEL).

    SCPI shortens a mnemonic to its first four letters, or to three if the fourth is a vowel. Mnemonics of four
    letters or fewer and words that are not plain letters (with an optional number suffix) stay as they are.
    """
    match = re.fullmatch(r"([A-Z]+)(\d*)", mnemonic)
    if not match:
        return mnemonic
    letters, number = match.groups()
    if len(letters) <= 4:  # noqa: PLR2004 - SCPI rule
        return mnemonic
    short = letters[:3] if letters[3] in "AEIOU" else letters[:4]
    return short + number


def normalize_header(header: str) -> str:
    """Upper-case a SCPI header, drop a leading colon and use the short form of every mnemonic."""
    header = header.strip().upper().lstrip(":")
    query = "?" if header.endswith("?") else ""
    return ":".join(short_form(part) for part in header.rstrip("?").split(":")) + query


def split_command(command: str) -> tuple[str, str]:
    """Split a SCPI command into its header and its arguments."""
    parts = command.strip().split(None, 1)
    if not parts:
        return "", ""
    return parts[0], parts[1] if len(parts) > 1 else ""


class Responder:
    """Answers queries of one driver run.

    Args:
        answers: (regular expression, answer) pairs tried in order with re.search against the command as sent,
            ignoring case. The answer is a str, bytes, or a function of the command returning one of them.
        idn: The answer to *IDN?.
        default: The answer to any other command that is read back.
        store: Whether written SCPI values are stored and answered to the matching query.
        terminator: Appended to text answers on connections a driver opens itself (serial.Serial, sockets), whose
            reads see the terminator, unlike the reads of a pysweepme port.
        queue: Answers of several unread queries are returned in order instead of only the last one.
        status_byte: The answer to a serial poll (pyvisa's read_stb).
    """

    def __init__(
        self,
        answers: Sequence[tuple[str, Answer]] = (),
        idn: str = DEFAULT_IDN,
        default: str | bytes = "1",
        store: bool = True,
        terminator: str = "",
        queue: bool = False,
        status_byte: int = 1,
    ) -> None:
        self.answers = [(re.compile(pattern, re.IGNORECASE), answer) for pattern, answer in answers]
        self.generic = [(re.compile(pattern), answer) for pattern, answer in GENERIC_ANSWERS]
        self.idn = idn
        self.default = default
        self.store = store
        self.terminator = terminator
        self.queue = queue
        self.status_byte = status_byte
        self.values: dict[str, str] = {}

    def written(self, command: str) -> None:
        """Remember the values of a written SCPI command, e.g. `VOLT 1.5` answers a later `VOLT?` with 1.5."""
        if not self.store:
            return
        for part in command.split(";"):
            header, arguments = split_command(part)
            if header and "?" not in header and arguments:
                self.values[normalize_header(header)] = arguments.strip()

    def answer(self, command: str | bytes | None) -> str | bytes:
        """Return the answer to a command, or the default answer to a read that follows no command."""
        if command is None:
            command = ""
        if isinstance(command, bytes):
            command = command.decode("latin-1")
        for pattern, answer in self.answers:
            if pattern.search(command):
                return answer(command) if callable(answer) else answer
        if "?" not in command:
            return self.default
        parts = [self.answer_query(part) for part in command.split(";") if part.strip()]
        return ";".join(parts)

    def answer_query(self, query: str) -> str:
        """Answer a single SCPI query from the stored values or the generic answers."""
        header, _ = split_command(query)
        normalized = normalize_header(header)
        if normalized == "*IDN?":
            return self.idn
        for pattern, answer in self.generic:
            if pattern.match(normalized):
                return answer
        key = normalized.rstrip("?")
        if key in self.values:
            return self.values[key]
        return self.default if isinstance(self.default, str) else self.default.decode("latin-1")


def ieee_block(values: Sequence[float], dtype: str = "<f8", terminator: bytes = b"\n") -> bytes:
    """Return values as an IEEE 488.2 definite length block, e.g. b'#224' + 24 bytes, as binary answers come."""
    data = np.asarray(values, dtype=dtype).tobytes()
    length = str(len(data)).encode()
    return b"#" + str(len(length)).encode() + length + data + terminator
